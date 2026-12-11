import { execFile } from 'node:child_process';
import { createHash, randomUUID } from 'node:crypto';
import { mkdir, readFile, readdir, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { basename, resolve, join } from 'node:path';
import { createInterface } from 'node:readline';
import { inspect, promisify } from 'node:util';
import { rules } from './review-rules.mjs';

const run = promisify(execFile);
const root = fileURLToPath(new URL('..', import.meta.url));
const feedbackDir = join(root, 'data', 'review-feedback');
const levels = ['low', 'medium', 'high'];
const priority = ['required', 'review', 'note'];
const outcomes = new Set(['confirmed', 'corrected', 'unresolved']);
const json = async path => JSON.parse(await readFile(path, 'utf8'));
const digest = value => createHash('sha256').update(JSON.stringify(value)).digest('hex');

async function feedback() {
  let files;
  try {
    files = await readdir(feedbackDir);
  } catch (error) {
    if (error.code === 'ENOENT') return [];
    throw error;
  }
  const records = await Promise.all(files.filter(file => file.endsWith('.json'))
    .map(file => json(join(feedbackDir, file))));
  return records.sort((a, b) => a.recordedAt.localeCompare(b.recordedAt));
}

function describeEvidence(code, extraction, detail) {
  if (code === 'extraction_failed') return { detail };
  if (code === 'verify_pdf_table_continuation') {
    return extraction?.tables?.filter(table => table.continues)
      .map(({ page, table, continues, header_source, column_edges }) =>
        ({ page, table, continues, header_source, column_edges }));
  }
  if (code === 'pdf_table_outlying_cells_review') {
    return extraction?.tables?.filter(table => table.outlying_cells?.length)
      .map(({ page, table, outlying_cells }) => ({ page, table, cells: outlying_cells }));
  }
  if (code === 'unresolved_word_link') {
    return extraction?.blocks?.flatMap(block => (block.links ?? [])
      .filter(link => link.url === null)
      .map(({ label }) => ({ part: block.part, paragraph: block.paragraph, label })));
  }
  if (code.startsWith('page_')) {
    return extraction?.blocks?.filter(block => {
      const words = block.text.trim().split(/\s+/).filter(Boolean).length;
      return code === 'page_without_text_check_for_ocr' ? words === 0 : words > 0 && words < 20;
    }).map(block => ({ page: block.page }));
  }
}

function disposition(rule, evidence) {
  if (rule.required) return 'required';
  if (evidence?.some(item => item.cells?.some(cell => cell.text.trim()))) return 'review';
  if (rule.confidence && levels.indexOf(rule.confidence) < levels.indexOf(rule.reviewBelow)) return 'review';
  return 'note';
}

async function observations(manifestPath) {
  const manifest = await json(resolve(manifestPath));
  const documents = [];
  for (const result of manifest.results) {
    const source = { path: result.path, archive: result.archive };
    const extraction = result.output ? (await json(resolve(root, result.output))).extraction : undefined;
    const codes = result.status === 'failed' ? ['extraction_failed'] :
      [...new Set(result.reviewFlags ?? extraction?.review_flags ?? [])];
    const items = codes.map(code => {
      const rule = rules[code] ?? { version: 1, question: 'Inspect this extraction flag.', required: true };
      const evidence = describeEvidence(code, extraction, result.detail);
      const id = digest([source, result.sha256 ?? null, code, rule.version, evidence]);
      return { id, code, ruleVersion: rule.version, question: rule.question,
        confidence: rule.confidence, threshold: rule.reviewBelow, evidence,
        disposition: disposition(rule, evidence) };
    });
    const sourceFile = extraction?.source?.archive ?? extraction?.source?.path ?? result.archive ?? result.path;
    documents.push({ ...source, sourceFile, extraction: result.output, items });
  }
  return documents;
}

function summarize(history) {
  const counts = {};
  for (const row of new Map(history.map(item => [item.id, item])).values()) {
    const key = row.code + '@' + row.ruleVersion + ':' + (row.confidence ?? 'unrated');
    counts[key] ??= { confirmed: 0, corrected: 0, unresolved: 0 };
    counts[key][row.outcome]++;
  }
  return counts;
}

async function saveOutcome(document, item, outcome, note) {
  const record = { ...item, path: document.path, archive: document.archive,
    outcome, note, recordedAt: new Date().toISOString() };
  await mkdir(feedbackDir, { recursive: true });
  await writeFile(join(feedbackDir, randomUUID() + '.json'),
    JSON.stringify(record, null, 2) + '\n', { flag: 'wx' });
  return record;
}

function evidencePages(item) {
  if (!Array.isArray(item.evidence)) return [];
  return [...new Set(item.evidence.flatMap(entry => [entry.page, entry.header_source?.page])
    .filter(page => Number.isInteger(page) && page > 0))].sort((a, b) => a - b);
}

function excerpt(value, limit = 110) {
  const clean = String(value).replace(/[\u0000-\u001f\u007f-\u009f\s]+/gu, ' ').trim();
  return clean.length <= limit ? clean : clean.slice(0, limit - 1) + '…';
}

function evidencePreview(item) {
  if (!Array.isArray(item.evidence)) {
    return item.evidence?.detail ? [excerpt(item.evidence.detail)] : [];
  }
  if (item.code === 'pdf_table_outlying_cells_review') {
    const cells = item.evidence.flatMap(entry => entry.cells.map(cell => ({ ...cell, page: entry.page })));
    const nonempty = cells.filter(cell => cell.text.trim());
    return [`${cells.length} outlying cells (${nonempty.length} with text).`,
      ...nonempty.slice(0, 3).map(cell => `p. ${cell.page}: ${excerpt(cell.text)}`)];
  }
  if (item.code === 'verify_pdf_table_continuation') {
    return item.evidence.slice(0, 3).map(entry =>
      `p. ${entry.page}, table ${entry.table}, uses headers from p. ${entry.header_source?.page ?? entry.continues.page}.`);
  }
  if (item.code === 'unresolved_word_link') {
    return item.evidence.slice(0, 3).map(entry =>
      `In Word, search for ${inspect(excerpt(entry.label))} (paragraph ${entry.paragraph}).`);
  }
  return [];
}

async function openSource(document, pages) {
  const source = resolve(root, document.sourceFile);
  const args = [join(root, 'bin', 'review-source.py'), source];
  if (document.archive) args.push('--member', document.path);
  if (pages.length) args.push('--pages', ...pages.map(String));
  const { stdout } = await run('python3', args);
  const preview = JSON.parse(stdout);
  await run('/usr/bin/open', [preview.path]);
  if (preview.notice) console.log(preview.notice);
  console.log(preview.pages.length
    ? `Opened PDF excerpt from original page${preview.pages.length === 1 ? '' : 's'} ${preview.pages.join(', ')}.`
    : 'Opened the source document.');
}

async function showEvidence(evidence, ask) {
  if (!evidence?.length && !evidence?.detail) {
    console.log('No additional evidence for this item.');
    return;
  }
  const columns = Math.max(20, Math.min(process.stdout.columns ?? 80, 100) - 1);
  const lines = JSON.stringify(evidence, null, 2).split('\n')
    .flatMap(line => line.match(new RegExp(`.{1,${columns}}`, 'gu')) ?? ['']);
  const pageSize = Math.max(5, Math.min(12, (process.stdout.rows ?? 24) - 5));
  for (let offset = 0; offset < lines.length; offset += pageSize) {
    console.log(lines.slice(offset, offset + pageSize).join('\n'));
    if (offset + pageSize < lines.length && await ask('Enter for more, or type b to go back > ') !== '') return;
  }
}

async function reviewInteractively(queue) {
  const total = queue.reduce((sum, document) => sum + document.items.length, 0);
  if (!total) {
    console.log('No open review items.');
    return;
  }
  const terminal = createInterface({ input: process.stdin, output: process.stdout });
  terminal.on('SIGINT', () => terminal.close());
  const lines = terminal[Symbol.asyncIterator]();
  async function ask(prompt) {
    process.stdout.write(prompt);
    const line = await lines.next();
    return line.done ? undefined : line.value.trim();
  }

  let index = 0;
  let saved = 0;
  const choices = { a: 'confirmed', x: 'corrected', u: 'unresolved' };
  try {
    for (const document of queue) {
      for (const item of document.items) {
        const source = document.archive ? document.archive + ' → ' + document.path : document.path;
        const pages = evidencePages(item);
        const pageLabel = pages.length ? ` · source p${pages.length > 1 ? 'p' : ''}. ${pages.join(', ')}` : '';
        console.log(`\n[${++index}/${total}] ${item.disposition.toUpperCase()}  ${inspect(basename(document.path))}${pageLabel}`);
        console.log(item.question);
        if (item.confidence) console.log(`Confidence: ${item.confidence}`);
        for (const line of evidencePreview(item)) console.log(line);
        if (item.previousOutcome) console.log(`Previous outcome: ${item.previousOutcome}`);

        while (true) {
          console.log(`Source: ${inspect(source)}${pageLabel}`);
          const answer = await ask('[a] Accept as extracted  [x] Record correction  [u] Unresolved\n[o] Open source  [e] Evidence  [s] Skip  [q] Quit > ');
          if (answer === undefined || answer.toLowerCase() === 'q') return;
          const choice = answer.toLowerCase();
          if (choice === 's') break;
          if (choice === 'o') {
            try {
              await openSource(document, pages);
            } catch (error) {
              console.log(`Could not open source: ${excerpt(error.stderr?.trim() || error.message, 220)}`);
            }
            continue;
          }
          if (choice === 'e') {
            await showEvidence(item.evidence, ask);
            continue;
          }
          if (!Object.hasOwn(choices, choice)) {
            console.log('Enter a, x, u, o, e, s, or q.');
            continue;
          }
          const note = choice === 'a' ? '' : await ask(choice === 'x'
            ? 'Describe the correction (Enter to go back): '
            : 'Optional note (Enter to save as unresolved): ');
          if (note === undefined) return;
          if (choice === 'x' && !note) continue;
          await saveOutcome(document, item, choices[choice], note);
          saved++;
          console.log(`Saved as ${choices[choice]}.`);
          break;
        }
      }
    }
  } finally {
    terminal.close();
    console.log(`\nSaved ${saved} outcome(s). Run the command again to resume open items.`);
  }
}

async function main() {
  const [command, manifest, id, outcome, ...note] = process.argv.slice(2);
  const history = await feedback();
  if (command === 'stats' && !manifest) {
    console.log(JSON.stringify(summarize(history), null, 2));
    return;
  }
  if (!['list', 'run', 'record'].includes(command) || !manifest ||
      (command !== 'record' && id) ||
      (command === 'record' && (!id || !outcomes.has(outcome) || (outcome === 'corrected' && !note.length)))) {
    throw new Error('Usage: review.mjs run MANIFEST | list MANIFEST | record MANIFEST ID confirmed|corrected|unresolved [NOTE] | stats');
  }
  const documents = await observations(manifest);
  if (command === 'record') {
    const document = documents.find(doc => doc.items.some(item => item.id === id));
    const item = document?.items.find(item => item.id === id);
    if (!item) throw new Error('Review ID was not found in the manifest.');
    console.log(JSON.stringify(await saveOutcome(document, item, outcome, note.join(' ')), null, 2));
    return;
  }
  const latest = new Map(history.map(item => [item.id, item]));
  const counts = { required: 0, review: 0, note: 0, closed: 0 };
  const queue = [];
  for (const document of documents) {
    const items = [];
    for (const item of document.items) {
      const previous = latest.get(item.id);
      if (previous && previous.outcome !== 'unresolved') {
        counts.closed++;
        continue;
      }
      counts[item.disposition]++;
      if (item.disposition !== 'note') items.push({ ...item, previousOutcome: previous?.outcome });
    }
    items.sort((a, b) => priority.indexOf(a.disposition) - priority.indexOf(b.disposition));
    if (items.length) queue.push({ ...document, items });
  }
  queue.sort((a, b) => priority.indexOf(a.items[0].disposition) - priority.indexOf(b.items[0].disposition));
  if (command === 'run') await reviewInteractively(queue);
  else console.log(JSON.stringify({ manifest, counts, queue }, null, 2));
}

main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});

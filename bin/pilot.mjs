import { existsSync } from 'node:fs';
import { createHash, randomUUID } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { mkdir, readFile, rename, stat, writeFile } from 'node:fs/promises';
import { dirname, join, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const [input, ...extra] = process.argv.slice(2);
if (!input || extra.length) {
  console.error('Usage: node bin/pilot.mjs <intake-folder-or-file>');
  process.exit(2);
}

const root = fileURLToPath(new URL('..', import.meta.url));
function run(command, args) {
  return execFileSync(command, args, { cwd: root, encoding: 'utf8', maxBuffer: 32 * 1024 * 1024 });
}
function hash(value) {
  return createHash('sha256').update(value).digest('hex');
}
async function saveJson(path, value) {
  const temporary = path + '.' + randomUUID() + '.tmp';
  await mkdir(dirname(path), { recursive: true });
  await writeFile(temporary, JSON.stringify(value, null, 2) + '\n');
  await rename(temporary, path);
  return JSON.parse(await readFile(path, 'utf8'));
}

const inventory = JSON.parse(run(process.execPath, ['bin/inventory.mjs', input]));
const candidates = inventory.entries.filter(entry => entry.status === 'candidate');
const groups = new Map();
for (const entry of candidates) {
  const key = JSON.stringify([entry.archive ?? null, entry.extension]);
  if (!groups.has(key)) groups.set(key, []);
  groups.get(key).push(entry);
}

const selection = [...groups.values()].flatMap(group => group.slice(0, 2));
const localPython = join(root, '.venv', 'bin', 'python');
const python = existsSync(localPython) ? localPython : 'python3';
const extractorVersion = hash(JSON.stringify([python, ...await Promise.all(
  ['bin/extract.py', 'bin/pdf_tables.py', 'requirements.txt'].map(path => readFile(join(root, path), 'utf8')),
)]));
const results = [];
for (const entry of selection) {
  try {
    const label = entry.archive ?? entry.path;
    const absoluteInput = resolve(root, input);
    const sourcePath = join(absoluteInput, ...label.split(sep).slice(1));
    const info = await stat(sourcePath, { bigint: true });
    const key = hash(JSON.stringify([extractorVersion, entry.archive, entry.path,
      String(info.size), String(info.ctimeNs), String(info.mtimeNs)]));
    const output = join('data', 'extracted', key + '.json');
    let report;
    try {
      report = JSON.parse(await readFile(join(root, output), 'utf8'));
    } catch (error) {
      if (error.code !== 'ENOENT' && !(error instanceof SyntaxError)) throw error;
    }
    const reused = report?.key === key &&
      report.extraction?.blocks?.some(block => block.text.trim()) &&
      !report.extraction.review_flags.some(flag =>
        ['legacy_word_converter_unavailable', 'pdf_table_detector_unavailable'].includes(flag));
    if (!reused) {
      const args = entry.archive ? [entry.archive, '--member', entry.path] : [entry.path];
      const extraction = JSON.parse(run(python, ['bin/extract.py', ...args]));
      report = await saveJson(join(root, output), { key, extraction });
      if (report.key !== key || !report.extraction.blocks.some(block => block.text.trim())) {
        throw new Error('Saved extraction failed verification.');
      }
    }
    results.push({ ...entry, output, status: reused ? 'reused' : 'saved',
      sha256: report.extraction.sha256, reviewFlags: report.extraction.review_flags });
  } catch (error) {
    results.push({ ...entry, status: 'failed', detail: error.stderr?.trim() || error.message });
  }
}
const manifest = join('reports', 'pilot-' + randomUUID() + '.json');
await saveJson(join(root, manifest), { input: inventory.input, results });
const count = status => results.filter(result => result.status === status).length;
console.log(JSON.stringify({ manifest, selected: results.length,
  saved: count('saved'), reused: count('reused'), failed: count('failed') }, null, 2));
if (!results.length || count('failed')) process.exitCode = 1;

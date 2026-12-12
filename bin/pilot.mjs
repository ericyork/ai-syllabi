import { existsSync } from 'node:fs';
import { createHash, randomUUID } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { mkdir, readFile, readdir, rename, rmdir, stat, writeFile } from 'node:fs/promises';
import { dirname, join, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const [input, ...options] = process.argv.slice(2);
const all = options.includes('--all');
const jsonOutput = options.includes('--json');
if (!input || options.length !== new Set(options).size ||
    options.some(option => !['--all', '--json'].includes(option))) {
  console.error('Usage: node bin/pilot.mjs <intake-folder-or-file> [--all] [--json]');
  process.exit(2);
}

const root = fileURLToPath(new URL('..', import.meta.url));
const absoluteInput = resolve(root, input);
const reportTimeZone = 'Etc/GMT+6';
function run(command, args, stdin) {
  return execFileSync(command, args, { cwd: root, input: stdin, encoding: 'utf8', maxBuffer: 32 * 1024 * 1024 });
}
function hash(value) {
  return createHash('sha256').update(value).digest('hex');
}
async function saveFile(path, contents) {
  const temporary = path + '.' + randomUUID() + '.tmp';
  await mkdir(dirname(path), { recursive: true });
  await writeFile(temporary, contents);
  await rename(temporary, path);
}
async function saveJson(path, value) {
  await saveFile(path, JSON.stringify(value, null, 2) + '\n');
  return JSON.parse(await readFile(path, 'utf8'));
}

async function reserveReportName(type, date) {
  const directory = join(root, 'reports');
  await mkdir(directory, { recursive: true });
  const base = type + '-' + date.toLocaleDateString('en-US', {
    month: '2-digit', day: '2-digit', year: '2-digit', timeZone: reportTimeZone,
  }).replaceAll('/', '-');
  for (let number = 1; ; number++) {
    const id = number === 1 ? base : base + '-' + String(number).padStart(2, '0');
    const lock = join(directory, '.' + id + '.lock');
    try {
      await mkdir(lock);
    } catch (error) {
      if (error.code === 'EEXIST') continue;
      throw error;
    }
    if (!['.md', '.json'].some(extension => existsSync(join(directory, id + extension)))) {
      return { id, lock };
    }
    await rmdir(lock);
  }
}

function inspectIntake() {
  try {
    return JSON.parse(run(process.execPath, ['bin/inventory.mjs', input]));
  } catch (error) {
    // Inventory exits 1 after producing JSON when part of the input was unreadable.
    if (error.status === 1 && error.stdout) return JSON.parse(error.stdout);
    throw error;
  }
}

async function findRoster() {
  try {
    const info = await stat(absoluteInput);
    if (!info.isDirectory()) return { status: 'unavailable', reason: 'Coverage requires a semester intake folder.' };
    const candidates = (await readdir(absoluteInput, { withFileTypes: true }))
      .filter(entry => entry.isFile() && !/^(?:\.|~\$)/.test(entry.name) &&
        /course[\s_.-]*offern?ings.*\.xlsx$/i.test(entry.name));
    if (candidates.length !== 1) {
      return { status: 'unavailable', reason: candidates.length
        ? 'More than one top-level course offerings workbook was found.'
        : 'No top-level course offerings workbook was found.' };
    }
    return { path: relative(root, join(absoluteInput, candidates[0].name)) };
  } catch (error) {
    return { status: 'unavailable', reason: error.message };
  }
}

function compareRoster(roster, python, results) {
  if (!roster.path) return roster;
  try {
    return JSON.parse(run(python, ['bin/course-coverage.py', roster.path], JSON.stringify(results)));
  } catch (error) {
    return { status: 'unavailable', roster: roster.path, reason: error.stderr?.trim() || error.message };
  }
}

async function findTemplateComparison(syllabusLevels) {
  const directory = join(root, 'reports');
  if (!existsSync(directory)) return null;
  const undergraduate = new Set(Object.keys(syllabusLevels)
    .filter(digest => syllabusLevels[digest] === 'undergraduate'));
  if (!undergraduate.size) return null;
  const files = (await readdir(directory, { withFileTypes: true }))
    .filter(file => file.isFile() && /^template-comparison-.*-verified\.json$/.test(file.name));
  const datedFiles = await Promise.all(files.map(async file => ({
    name: file.name, modified: (await stat(join(directory, file.name))).mtimeMs,
  })));
  datedFiles.sort((a, b) => b.modified - a.modified);
  for (const { name } of datedFiles) {
    try {
      const comparison = JSON.parse(await readFile(join(directory, name), 'utf8'));
      if (comparison.status !== 'verified_against_user_supplied_template') continue;
      const review = JSON.parse(await readFile(join(root, comparison.reviewReport), 'utf8'));
      const reviewed = new Set(review.results.filter(row => row.academicLevel === 'undergraduate')
        .map(row => row.sha256));
      if (reviewed.size !== undergraduate.size || [...reviewed].some(digest => !undergraduate.has(digest))) continue;
      const counts = { exact: 0, embedded: 0, possible_edit: 0, no_close_match: 0 };
      for (const row of comparison.results) {
        if (!Object.hasOwn(counts, row.match)) throw new Error(`Unknown match category: ${row.match}`);
        counts[row.match]++;
      }
      return {
        report: name.replace(/\.json$/, '.md'),
        templateVersion: comparison.templateSource.version,
        comparedSyllabi: comparison.results.length,
        counts,
      };
    } catch (error) {
      console.warn(`Unable to include template comparison ${name}: ${error.message}`);
    }
  }
  return null;
}

const startedAt = new Date().toISOString();
const inventory = inspectIntake();
const roster = await findRoster();
const candidates = inventory.entries.filter(entry => entry.status === 'candidate');
const groups = new Map();
for (const entry of candidates) {
  const key = JSON.stringify([entry.archive ?? null, entry.extension]);
  if (!groups.has(key)) groups.set(key, []);
  groups.get(key).push(entry);
}

const selection = all ? candidates : [...groups.values()].flatMap(group => group.slice(0, 2));
const localPython = join(root, '.venv', 'bin', 'python');
const python = existsSync(localPython) ? localPython : 'python3';
const extractorVersion = hash(JSON.stringify([python, ...await Promise.all(
  ['bin/extract.py', 'bin/pdf_tables.py', 'requirements.txt'].map(path => readFile(join(root, path), 'utf8')),
)]));
const results = [];
if (all) console.error(`Processing ${selection.length} syllabus candidates from ${inventory.input}.`);
for (const entry of selection) {
  try {
    const label = entry.archive ?? entry.path;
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
      const after = await stat(sourcePath, { bigint: true });
      if (after.size !== info.size || after.mtimeNs !== info.mtimeNs || after.ctimeNs !== info.ctimeNs) {
        throw new Error('Input changed during extraction. Rerun to process the latest file.');
      }
      report = await saveJson(join(root, output), { key, extraction });
      if (report.key !== key || !report.extraction.blocks.some(block => block.text.trim())) {
        throw new Error('Saved extraction failed verification.');
      }
    }
    results.push({ ...entry, output, status: reused ? 'reused' : 'saved',
      sha256: report.extraction.sha256, reviewFlags: report.extraction.review_flags });
  } catch (error) {
    let detail = error.stderr?.trim();
    if (!detail && error.stdout) {
      try {
        const flags = JSON.parse(error.stdout).review_flags;
        if (flags?.length) detail = flags.join(', ');
      } catch (parseError) {
        if (!(parseError instanceof SyntaxError)) throw parseError;
      }
    }
    results.push({ ...entry, status: 'failed', detail: detail || error.message });
  }
  if (all && results.length % 50 === 0) console.error(`Processed ${results.length}/${selection.length}.`);
}
const inventoryIssues = inventory.entries.filter(entry =>
  !['candidate', 'unsupported'].includes(entry.status));
const completed = results.filter(result => result.status !== 'failed');
const uniqueSyllabi = new Set(completed.map(result => result.sha256)).size;
const coverage = compareRoster(roster, python, completed);
const hasCoverage = coverage.status === 'available';
const templateComparison = all && hasCoverage
  ? await findTemplateComparison(coverage.syllabusLevels)
  : null;
const finished = new Date();
const finishedAt = finished.toISOString();
const { id: runId, lock } = await reserveReportName(all ? 'batch' : 'pilot', finished);
const manifest = join('reports', runId + '.json');
const report = join('reports', runId + '.md');
const summary = {
  candidates: candidates.length,
  selected: results.length,
  saved: results.filter(result => result.status === 'saved').length,
  reused: results.filter(result => result.status === 'reused').length,
  failed: results.length - completed.length,
  distinctSyllabi: uniqueSyllabi,
  duplicateInputs: completed.length - uniqueSyllabi,
  unsupportedFiles: inventory.summary.unsupported ?? 0,
  inventoryIssues: inventoryIssues.length,
  courses: hasCoverage ? coverage.coveredCourses : null,
  departments: {
    count: hasCoverage ? coverage.coveredDepartments.length : null,
    names: hasCoverage ? coverage.coveredDepartments : null,
  },
  coveragePercent: hasCoverage ? coverage.percent : null,
  byLevel: hasCoverage ? coverage.byLevel : null,
  templateComparison,
  policiesExtracted: null,
};
const date = finished.toLocaleDateString('en-US', { dateStyle: 'long', timeZone: reportTimeZone });
const time = finished.toLocaleTimeString('en-US', { timeStyle: 'medium', timeZone: reportTimeZone });
function unitCoverageSection(heading, level) {
  const { coveredCourseCodes, rosterCourseCodes } = coverage.byLevel[level];
  const units = coverage.departmentCoverage.filter(unit => unit.byLevel[level].totalCourses);
  return [
    `## ${heading}`, '',
    ...units.map(unit => {
      const { coveredCourses, totalCourses } = unit.byLevel[level];
      return `- ${unit.abbreviation ?? 'UNMAPPED'} (${coveredCourses} of ${totalCourses} captured)`;
    }),
    ...(units.length ? [''] : ['No roster courses at this level.', '']),
    `**Total: ${coveredCourseCodes} of ${rosterCourseCodes} captured**`, '',
  ];
}
const reportLines = [
  '# Syllabus intake report', '',
  `${date} · ${time} CST`, '',
  hasCoverage
    ? `Course coverage — ${coverage.percent.toFixed(1)}% (${coverage.coveredCourses} of ${coverage.totalCourses} distinct roster courses)`
    : `Course coverage unavailable — ${coverage.reason}`,
  '',
  `- Intake folder — ${inventory.input}`,
  `- Scope — ${all ? 'all inputs available at the start of this run' : 'pilot sample'}`,
  ...(hasCoverage ? [
    `- Roster — ${coverage.roster}`,
    `- Academic period — ${coverage.term}`,
    `- Syllabus files without a confirmed roster match — ${coverage.unmatchedFiles}`,
    `- Departments represented — ${summary.departments.count} of ${coverage.totalDepartments}`,
  ] : []),
  '',
  '## Extraction totals', '',
  `- Candidates found — ${summary.candidates}`,
  `- Candidates selected — ${summary.selected}`,
  `- New extractions saved — ${summary.saved}`,
  `- Existing extractions reused — ${summary.reused}`,
  `- Distinct syllabus files successfully read — ${summary.distinctSyllabi}`,
  `- Additional identical inputs — ${summary.duplicateInputs}`,
  `- Extraction failures — ${summary.failed}`,
  `- Unsupported files — ${summary.unsupportedFiles}`,
  `- Inventory issues — ${summary.inventoryIssues}`,
  '- AI policies extracted — pending policy identification', '',
  ...(templateComparison ? [
    '## Verified AI-policy template comparison', '',
    `${templateComparison.comparedSyllabi} undergraduate syllabi with explicit AI-use rules compared with the Iowa State University template.`,
    templateComparison.templateVersion.replace(/^Format updated: /, 'Template version — '), '',
    '| Closest match | Syllabi |',
    '| --- | ---: |',
    `| Standalone exact match | ${templateComparison.counts.exact} |`,
    `| Full example within a longer passage | ${templateComparison.counts.embedded} |`,
    `| Possible edit | ${templateComparison.counts.possible_edit} |`,
    `| No close match | ${templateComparison.counts.no_close_match} |`,
    '',
    `[Full comparison and examples](${templateComparison.report})`, '',
  ] : []),
  ...(hasCoverage ? [
    '## Coverage by academic level', '',
    '| Level | Distinct syllabi | Roster course codes captured |',
    '| --- | ---: | ---: |',
    ...['undergraduate', 'graduate', 'unclassified'].filter(level =>
      level !== 'unclassified' || coverage.byLevel[level].distinctSyllabi
    ).map(level => {
      const { distinctSyllabi, coveredCourseCodes, rosterCourseCodes } = coverage.byLevel[level];
      const label = level[0].toUpperCase() + level.slice(1);
      return `| ${label} | ${distinctSyllabi} | ${rosterCourseCodes ? `${coveredCourseCodes} of ${rosterCourseCodes}` : '—'} |`;
    }),
    '',
    'A syllabus with a 5000-level or higher course number counts as graduate. The roster column groups each course code by its own number.',
    '',
  ] : []),
  `Report saved at ${report}`,
  `Run manifest at ${manifest}`, '',
  ...(hasCoverage ? [
    ...unitCoverageSection('Coverage by unit', 'undergraduate'),
    ...unitCoverageSection('Graduate coverage by unit', 'graduate'),
  ] : ['## Coverage by unit', '', 'Unavailable without a semester roster.']),
  ...(hasCoverage && coverage.departmentCoverage.some(unit => !unit.abbreviation)
    ? ['', 'UNMAPPED units need entries in bin/owning-unit-abbreviations.json. Their roster names are in the manifest.']
    : []),
  '',
];
try {
  await saveFile(join(root, report), reportLines.join('\n'));
  await saveJson(join(root, manifest), {
    input: inventory.input, mode: all ? 'all-current-intake' : 'pilot-sample',
    startedAt, finishedAt, report, summary, coverage, inventoryIssues, results,
  });
} finally {
  await rmdir(lock);
}
if (jsonOutput) console.log(JSON.stringify({ manifest, report, ...summary }, null, 2));
else console.log(reportLines.map(line => line.replace(/^#{1,2} /, '')).join('\n'));
if (!results.length || summary.failed || inventory.partial) process.exitCode = 1;

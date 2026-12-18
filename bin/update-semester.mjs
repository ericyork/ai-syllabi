#!/usr/bin/env node
import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';

const root = fileURLToPath(new URL('../', import.meta.url));
const reports = join(root, 'reports');

function run(script, args, capture = false) {
  const start = performance.now();
  const result = spawnSync(join(root, '.venv/bin/python'), ['-B', join(root, 'bin', script), ...args], {
    cwd: root, encoding: 'utf8', stdio: capture ? ['ignore', 'pipe', 'inherit'] : 'inherit',
  });
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error(script + ' exited with ' + (result.status ?? result.signal));
  if (!capture) process.stdout.write(script + ' finished in ' + ((performance.now() - start) / 1000).toFixed(2) + ' s\n');
  return result.stdout;
}

function timestamp(date) {
  const month = date.toLocaleString('en-US', { month: 'short' }).toLowerCase();
  const hour = date.getHours();
  const minute = String(date.getMinutes()).padStart(2, '0');
  return [month, String(date.getDate()).padStart(2, '0'), String(date.getFullYear()).slice(-2)].join('-') +
    '_' + (hour % 12 || 12) + '-' + minute + (hour < 12 ? 'am' : 'pm');
}

function priorRuns(term, intake) {
  if (!existsSync(reports)) return [];
  const stem = 'syllabus-extraction-' + term;
  return readdirSync(reports)
    .filter(name => name === stem + '.json' || (name.startsWith(stem + '_') && name.endsWith('.json')))
    .map(name => {
      const path = join(reports, name);
      return { path, manifest: JSON.parse(readFileSync(path, 'utf8')),
        reconciliation: join(reports, name.replace('syllabus-extraction-', 'reconciliation-')) };
    })
    .filter(({ manifest }) => manifest.intake === intake)
    .sort((a, b) => b.manifest.timestamp.localeCompare(a.manifest.timestamp));
}

function update() {
  const { positionals, values } = parseArgs({
    allowPositionals: true,
    options: { version: { type: 'string' }, jobs: { type: 'string' }, refresh: { type: 'boolean' },
      'refresh-directory': { type: 'boolean' } },
  });
  if (positionals.length !== 1) {
    throw new Error('Usage: node bin/update-semester.mjs INTAKE [--version mmm-dd-yy_h-mm(am|pm)] [--jobs N] [--refresh] [--refresh-directory]');
  }
  const version = values.version ?? timestamp(new Date());
  if (!/^[a-z]{3}-\d{2}-\d{2}_(?:[1-9]|1[0-2])-[0-5]\d[ap]m$/.test(version)) {
    throw new Error('Use a version such as dec-14-26_3-30pm.');
  }
  const intake = resolve(positionals[0]);
  const roster = JSON.parse(run('semester-course-directory.py', [intake, '--snapshot-info'], true));
  const runs = priorRuns(roster.term, dirname(roster.source));
  const latest = runs[0];
  const latestReview = runs.find(candidate => existsSync(candidate.reconciliation));
  const sameRoster = runs.find(candidate => candidate.manifest.course_offerings_sha256 === roster.sha256 &&
    existsSync(candidate.manifest.course_directory));
  const manifest = join(reports, 'syllabus-extraction-' + roster.term + '_' + version + '.json');
  if (existsSync(manifest) || existsSync(join(reports, 'archive', roster.term, 'runs', basename(manifest)))) throw new Error('Version already exists: ' + manifest);
  let directory = sameRoster?.manifest.course_directory;
  if (!directory || values['refresh-directory']) {
    const previousDirectory = directory;
    directory = roster.directory.replace(/\.xlsx$/, '_' + version + '.xlsx');
    const directoryArgs = [intake, '--output', directory, '--defer-archive'];
    if (previousDirectory) directoryArgs.push('--preserve-titles-from', previousDirectory);
    run('semester-course-directory.py', directoryArgs);
  }
  const extractArgs = [intake, '--version', version, '--course-directory', directory, '--semester', roster.term];
  if (latest) extractArgs.push('--previous-manifest', latest.path);
  if (values.jobs) extractArgs.push('--jobs', values.jobs);
  if (values.refresh) extractArgs.push('--refresh');
  run('syllabus-extraction.py', extractArgs);

  const reconcileArgs = [manifest, '--version', version];
  if (latestReview) reconcileArgs.push('--previous-reconciliation', latestReview.reconciliation);
  run('reconcile.py', reconcileArgs);
}

try {
  update();
} catch (error) {
  process.stderr.write(error.message + '\n');
  process.exitCode = 1;
}

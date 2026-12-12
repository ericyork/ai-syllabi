import { lstat, readdir } from 'node:fs/promises';
import { basename, extname, join, relative, resolve } from 'node:path';
import { promisify } from 'node:util';
import { execFile } from 'node:child_process';

const run = promisify(execFile);
const supported = new Set(['.doc', '.docx', '.dotx', '.pdf']);
const entries = [];
const ignoredWorkbooks = new Set(['.xlsx', '.xls', '.xlsb', '.xlsm', '.xltx', '.xltm', '.xlt', '.ods', '.ots', '.numbers']);
const ignored = name => name.startsWith('.') || name.startsWith('~$') ||
  name === '__MACOSX' || ignoredWorkbooks.has(extname(name).toLowerCase());

function record(path, status, extra = {}) {
  entries.push({ path, status, ...extra });
}

function classify(path, archive) {
  const extension = extname(path).toLowerCase();
  const status = supported.has(extension)
    ? 'candidate'
    : extension === '.zip' ? 'nested_archive' : 'unsupported';
  record(path, status, { extension, ...(archive && { archive }) });
}

async function listArchive(path, label) {
  try {
    const { stdout } = await run('/usr/bin/unzip', ['-Z1', path], {
      maxBuffer: 16 * 1024 * 1024,
    });
    for (const member of stdout.split('\n').filter(Boolean)) {
      const parts = member.split(/[\\/]/);
      if (!parts[0] || parts.includes('..') || /^[a-z]:/i.test(member) || member.includes('\\')) {
        record(member, 'unsafe_archive_path', { archive: label });
      } else if (!member.endsWith('/') && !parts.some(ignored)) {
        classify(member, label);
      }
    }
  } catch {
    record(label, 'archive_listing_failed');
  }
}

async function visit(path, label) {
  if (ignoredWorkbooks.has(extname(path).toLowerCase())) return;
  try {
    const info = await lstat(path);
    if (info.isDirectory()) {
      const children = await readdir(path);
      for (const child of children.sort()) {
        if (!ignored(child)) await visit(join(path, child), join(label, child));
      }
    } else if (info.isFile() && extname(path).toLowerCase() === '.zip') {
      await listArchive(path, label);
    } else if (info.isFile()) {
      classify(label);
    } else {
      record(label, 'unsupported_filesystem_entry');
    }
  } catch (error) {
    record(label, 'unreadable', { code: error.code ?? 'UNKNOWN' });
  }
}

const [input, ...extra] = process.argv.slice(2);
if (!input || extra.length) {
  console.error('Usage: node bin/inventory.mjs <folder-or-file>');
  process.exitCode = 2;
} else {
  const root = resolve(input);
  await visit(root, basename(root));
  const summary = Object.create(null);
  for (const { status } of entries) summary[status] = (summary[status] ?? 0) + 1;
  const partial = entries.some(({ status }) =>
    ['unreadable', 'archive_listing_failed', 'unsafe_archive_path', 'nested_archive',
      'unsupported_filesystem_entry'].includes(status));
  console.log(JSON.stringify({ input: relative(process.cwd(), root) || '.', partial, summary, entries }, null, 2));
  if (partial) process.exitCode = 1;
}

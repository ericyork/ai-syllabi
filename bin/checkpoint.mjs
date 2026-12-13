import { glob, mkdir, mkdtemp, readFile, rename, rm, writeFile } from 'node:fs/promises';
import { homedir } from 'node:os';
import { basename, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const project = fileURLToPath(new URL('../', import.meta.url));

async function currentSession() {
  const threadId = process.env.CODEX_THREAD_ID;
  if (!threadId || !/^[\da-f-]{36}$/i.test(threadId)) {
    throw new Error('Pass the path to a Codex session JSONL file.');
  }

  const codexHome = process.env.CODEX_HOME || join(homedir(), '.codex');
  const matches = await Array.fromAsync(glob('sessions/**/*-' + threadId + '.jsonl', { cwd: codexHome }));
  if (matches.length !== 1) {
    throw new Error('Could not locate a unique session log. Pass its JSONL path.');
  }
  return join(codexHome, matches[0]);
}

async function saveCheckpoint() {
  if (process.argv.length > 3) {
    throw new Error('Usage: node bin/checkpoint.mjs [session.jsonl]');
  }

  const session = process.argv[2] ? resolve(process.argv[2]) : await currentSession();
  const [log, context, handoff] = await Promise.all([
    readFile(session, 'utf8'),
    readFile(join(project, 'CONTEXT.md'), 'utf8'),
    readFile(join(project, 'HANDOFF.md'), 'utf8'),
  ]);

  const messages = [];
  for (const line of log.split('\n')) {
    if (!line.trim()) continue;
    const { type, timestamp, payload } = JSON.parse(line);
    if (type === 'response_item' && payload.type === 'message' &&
      ['user', 'assistant'].includes(payload.role)) {
      messages.push(JSON.stringify({
        timestamp,
        role: payload.role,
        phase: payload.phase,
        content: payload.content,
      }));
    }
  }
  if (messages.length === 0) {
    throw new Error('The session log contains no chat messages.');
  }

  const savedAt = new Date().toISOString();
  const directory = join(project, 'work', 'context');
  await mkdir(directory, { recursive: true, mode: 0o700 });
  const staging = await mkdtemp(join(directory, '.checkpoint-'));
  const suffix = basename(staging).slice('.checkpoint-'.length);
  const destination = join(directory, savedAt.replaceAll(':', '-') + '-' + suffix);
  try {
    const summary = '# Checkpoint saved ' + savedAt + '\n\n' +
      context.trimEnd() + '\n\n' + handoff.trimEnd() + '\n';
    await writeFile(join(staging, 'summary.md'), summary, { mode: 0o600 });
    await writeFile(join(staging, 'transcript.jsonl'), messages.join('\n') + '\n', { mode: 0o600 });
    await rename(staging, destination);
  } finally {
    await rm(staging, { recursive: true, force: true });
  }
  console.log(destination);
}

try {
  await saveCheckpoint();
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}

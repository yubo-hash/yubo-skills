import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { apiUrl, root, run, withServers } from './runtime.mjs';

function findExploreScript() {
  const candidates = [];
  if (process.env.EXPLORE_SCRIPT) candidates.push(process.env.EXPLORE_SCRIPT);
  candidates.push(join(root, '..', '..', '..', 'app-doctor', 'scripts', 'explore.py'));
  for (const dir of ['.codex', '.claude', '.minimax', '.qwenworkcn']) {
    candidates.push(join(homedir(), dir, 'skills', 'app-doctor', 'scripts', 'explore.py'));
  }
  for (const path of candidates) {
    if (path && existsSync(path)) return path;
  }
  return null;
}

const exploreScript = findExploreScript();
if (!exploreScript) {
  console.log('找不到 app-doctor 技能的 explore.py。');
  console.log('用环境变量指一下：EXPLORE_SCRIPT=/完整路径/explore.py node scripts/explore.mjs');
  process.exit(2);
}

await run(() => withServers({}, async () => {
  const args = ['--base', apiUrl, '--api-doc', join(root, 'docs', 'api.md'),
                '--user', 'demo', '--pass', 'demo1234'];
  const result = spawnSync(process.env.PYTHON || 'python', [exploreScript, ...args], { stdio: 'inherit' });
  if (result.error) throw result.error;
  process.exitCode = result.status ?? 1;
}));

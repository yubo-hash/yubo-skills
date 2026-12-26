import { spawn, spawnSync } from 'node:child_process';
import { once } from 'node:events';
import { existsSync, mkdtempSync, rmSync, rmdirSync } from 'node:fs';
import { createServer } from 'node:net';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';

export const root = fileURLToPath(new URL('../', import.meta.url));
export const backend = join(root, 'backend');
export const frontend = join(root, 'frontend');
export const apiUrl = 'http://127.0.0.1:3000';
export const appUrl = 'http://127.0.0.1:5173';

export function npm(cwd, command, env = process.env) {
  const result = spawnSync('npm ' + command, { cwd, shell: true, stdio: 'inherit', env });
  if (result.status !== 0) throw new Error('npm ' + command + ' 失败，工作目录为 ' + cwd);
}

export async function checkLocal() {
  if (!existsSync(join(backend, '.env'))) throw new Error('请先运行 node scripts/local.mjs setup');
  await import('../backend/scripts/env.js');
  if (process.env.DATABASE_URL !== 'file:./dev.db' || process.env.PORT !== '3000' ||
      process.env.DEMO_MODE !== '1' || process.env.NODE_ENV === 'production') {
    throw new Error('当前配置与本机演示不符，请核对数据库、端口和演示模式。已停止，未操作数据库。');
  }
  if (!process.env.SECRET_KEY || process.env.SECRET_KEY.startsWith('change-me')) {
    throw new Error('请在 backend/.env 设置随机 SECRET_KEY，已有配置不会自动改写。');
  }
}

async function checkPort(port) {
  const server = createServer();
  try {
    server.listen(port, '127.0.0.1');
    await once(server, 'listening');
  } catch (error) {
    if (error.code !== 'EADDRINUSE') throw error;
    throw new Error('端口 ' + port + ' 已占用，请先在原启动窗口按 Ctrl+C 停止，再重试。');
  } finally {
    if (server.listening) server.close();
  }
}

async function waitFor(url, children) {
  for (let attempt = 0; attempt < 100; attempt++) {
    if (children.some(child => child.exitCode !== null || child.signalCode)) {
      throw new Error('服务提前退出，请查看上方报错。');
    }
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(1500) });
      if (response.ok && (url === appUrl ? (await response.text()).includes('id="app"') :
          (await response.json()).status === 'ok')) return;
    } catch {
      await sleep(150);
      continue;
    }
    await sleep(150);
  }
  throw new Error('启动超时，请检查 ' + url);
}

export async function withServers({ web = false, temporary = true } = {}, task) {
  await checkLocal();
  await checkPort(3000);
  if (web) await checkPort(5173);
  npm(backend, 'run build');
  const children = [];
  const env = { ...process.env };
  const directory = temporary ? mkdtempSync(join(tmpdir(), 'ticket-check-')) : null;
  const stop = () => {
    for (const child of children) {
      if (child.exitCode === null && !child.signalCode) child.kill();
    }
  };
  const start = (cwd, file) => {
    const child = spawn(process.execPath, [file], { cwd, env, stdio: 'inherit', windowsHide: true });
    children.push(child);
  };
  process.on('exit', stop);
  process.on('SIGINT', stop);
  process.on('SIGTERM', stop);
  try {
    if (directory) {
      env.DATABASE_URL = 'file:' + join(directory, 'check.db').replaceAll('\\', '/');
      npm(backend, 'run db:setup', env);
    }
    start(backend, 'dist/main.js');
    await waitFor(apiUrl + '/health', children);
    if (web) {
      start(frontend, 'node_modules/vite/bin/vite.js');
      await waitFor(appUrl, children);
    }
    await task(children);
  } finally {
    const closed = children.filter(child => child.exitCode === null && !child.signalCode)
      .map(child => once(child, 'exit'));
    stop();
    await Promise.all(closed);
    process.off('exit', stop);
    process.off('SIGINT', stop);
    process.off('SIGTERM', stop);
    if (directory) {
      for (const suffix of ['', '-journal', '-wal', '-shm']) {
        rmSync(join(directory, 'check.db' + suffix), { force: true });
      }
      rmdirSync(directory);
    }
  }
}

export async function run(action) {
  try {
    await action();
  } catch (error) {
    console.error('[失败]', error.message);
    process.exitCode = 1;
  }
}

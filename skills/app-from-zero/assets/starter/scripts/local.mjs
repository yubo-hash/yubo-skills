import { spawn } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { once } from 'node:events';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { appUrl, backend, checkLocal, frontend, npm, run, withServers } from './runtime.mjs';

async function setup() {
  const target = join(backend, '.env');
  if (!existsSync(target)) {
    const template = readFileSync(join(backend, '.env.example'), 'utf8');
    const content = template.replace('change-me-to-a-random-string', randomBytes(32).toString('hex'));
    writeFileSync(target, content, { flag: 'wx', mode: 0o600 });
  }
  await checkLocal();
  npm(backend, 'ci --no-audit --no-fund');
  npm(frontend, 'ci --no-audit --no-fund');
  npm(backend, 'run prisma:generate');
  npm(backend, 'run build');
  npm(backend, 'run db:setup');
  console.log('准备完成。接下来运行 node scripts/local.mjs acceptance');
}

async function verify() {
  await withServers({}, async () => {
    npm(backend, 'run typecheck');
    npm(backend, 'test');
    npm(frontend, 'run typecheck');
    npm(frontend, 'run build');
    console.log('类型检查、单元测试、构建与后端启动检查通过。');
  });
}

function openBrowser() {
  const [command, ...args] = process.platform === 'win32'
    ? ['rundll32.exe', 'url.dll,FileProtocolHandler', appUrl]
    : [process.platform === 'darwin' ? 'open' : 'xdg-open', appUrl];
  const browser = spawn(command, args, { stdio: 'ignore', detached: true, windowsHide: true });
  browser.on('error', () => console.log('请手动打开 ' + appUrl));
  browser.unref();
}

async function start(acceptance) {
  await withServers({ web: true, temporary: false }, async children => {
    console.log('已启动 ' + appUrl + '  演示账号 demo，密码 demo1234。按 Ctrl+C 停止。');
    if (acceptance) {
      console.log('请先试 ACCEPTANCE.md 开头的 5 项。只填虚构数据，卡住时记下点了哪里。');
      if (!process.argv.includes('--no-open')) openBrowser();
    }
    const [code, signal] = await Promise.race(children.map(child => once(child, 'exit')));
    if (code && !signal) throw new Error('服务意外退出，请查看上方报错。');
  });
}

await run(async () => {
  switch (process.argv[2]) {
    case 'setup': return setup();
    case 'verify': return verify();
    case 'start': return start(false);
    case 'acceptance': return start(true);
    default: throw new Error('请选择 setup、verify、start 或 acceptance');
  }
});

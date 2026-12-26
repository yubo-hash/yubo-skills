import { apiUrl, appUrl, run, withServers } from './runtime.mjs';

let passed = 0;
let failed = 0;

function check(name, ok, extra = '') {
  if (ok) { passed++; console.log('  [通过] ' + name); }
  else { failed++; console.log('  [失败] ' + name + (extra ? ' -> ' + extra : '')); }
}

await run(() => withServers({ web: true }, async () => {
  const health = await fetch(apiUrl + '/health');
  check('后端已就绪', health.ok && (await health.json()).status === 'ok');
  const front = await fetch(appUrl);
  check('前端页面能打开', front.ok, '状态码 ' + front.status);
  const html = await front.text();
  check('首页包含应用入口', html.includes('<div id="app">'));
  const login = await fetch(appUrl + '/api/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username: 'demo', password: 'demo1234' }),
  });
  const data = await login.json().catch(() => null);
  check('通过前端代理能登录（说明前后端串起来了）', login.status === 201 && !!data?.accessToken, '状态码 ' + login.status);

  console.log('  通过 ' + passed + ' 项，失败 ' + failed + ' 项');
  if (failed > 0) process.exitCode = 1;
}));

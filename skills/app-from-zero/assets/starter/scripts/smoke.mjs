import { apiUrl, run, withServers } from './runtime.mjs';

let passed = 0;
let failed = 0;

function check(name, condition, extra = '') {
  if (condition) {
    passed++;
    console.log('  [通过] ' + name);
  } else {
    failed++;
    console.log('  [失败] ' + name + (extra ? ' -> ' + extra : ''));
  }
}

async function request(path, options = {}) {
  const response = await fetch(apiUrl + path, options);
  let body = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }
  return { status: response.status, body };
}

await run(() => withServers({}, async () => {
  const health = await request('/health');
  check('健康检查返回 ok', health.status === 200 && health.body?.status === 'ok', JSON.stringify(health.body));

  const noAuth = await request('/api/tickets');
  check('没登录访问受保护接口被拦住（期望 401）', noAuth.status === 401, '实际 ' + noAuth.status);

  const badLogin = await request('/api/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username: 'demo', password: 'wrong-password' }),
  });
  check('密码错误被拦住（期望 401）', badLogin.status === 401, '实际 ' + badLogin.status);

  const login = await request('/api/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username: 'demo', password: 'demo1234' }),
  });
  check('登录成功拿到令牌', login.status === 201 && !!login.body?.accessToken, '实际 ' + login.status);
  const token = login.body?.accessToken ?? '';
  const auth = { Authorization: 'Bearer ' + token };

  const list = await request('/api/tickets', { headers: auth });
  check('带令牌能查列表', list.status === 200 && Array.isArray(list.body), '实际 ' + list.status);

  const created = await request('/api/tickets', {
    method: 'POST',
    headers: { ...auth, 'Content-Type': 'application/json' },
    body: JSON.stringify({ title: '冒烟测试产生的单子', location: '测试位置' }),
  });
  check('能新增一条', created.status === 201 && created.body?.id > 0, '实际 ' + created.status);
  const id = created.body?.id;

  const invalid = await request('/api/tickets', {
    method: 'POST',
    headers: { ...auth, 'Content-Type': 'application/json' },
    body: JSON.stringify({ title: 'x' }),
  });
  check('参数不合法被拦（期望 400）', invalid.status === 400, '实际 ' + invalid.status);

  const missing = await request('/api/tickets/999999', { headers: auth });
  check('查不存在的记录被拦（期望 404）', missing.status === 404, '实际 ' + missing.status);

  const updated = await request('/api/tickets/' + id + '/status', {
    method: 'PATCH',
    headers: { ...auth, 'Content-Type': 'application/json' },
    body: JSON.stringify({ status: 'done' }),
  });
  check('能改状态', updated.status === 200 && updated.body?.status === 'done', '实际 ' + updated.status);

  console.log('');
  console.log('  通过 ' + passed + ' 项，失败 ' + failed + ' 项');
  if (failed > 0) process.exitCode = 1;
}));

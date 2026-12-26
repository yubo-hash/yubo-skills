const test = require('node:test');
const assert = require('node:assert/strict');
const { hashPassword, verifyPassword } = require('../dist/auth/password.util');

test('同一密码每次生成不同的存储值', () => {
  assert.notEqual(hashPassword('示例密码'), hashPassword('示例密码'));
});

test('能用原来的密码登录，不存明文', () => {
  const stored = hashPassword('示例密码');
  assert.equal(stored.includes('示例密码'), false);
  assert.equal(verifyPassword('示例密码', stored), true);
});

test('密码填错时不能登录', () => {
  assert.equal(verifyPassword('错的密码', hashPassword('示例密码')), false);
});

test('缺少记录时登录失败', () => {
  assert.equal(verifyPassword('示例密码', ''), false);
});

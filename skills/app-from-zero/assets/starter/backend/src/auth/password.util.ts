import { randomBytes, scryptSync, timingSafeEqual } from 'node:crypto';

/**
 * 密码用 Node 自带的 scrypt 加盐哈希，不额外装依赖，也不留明文。
 * 存的是 scrypt$<盐>$<哈希>，校验时用定长比较防时序攻击。
 */
export function hashPassword(plain: string): string {
  const salt = randomBytes(16).toString('hex');
  const hash = scryptSync(plain, salt, 64).toString('hex');
  return 'scrypt$' + salt + '$' + hash;
}

export function verifyPassword(plain: string, stored: string): boolean {
  const parts = stored.split('$');
  if (parts.length !== 3 || parts[0] !== 'scrypt') return false;
  const salt = parts[1];
  const expected = Buffer.from(parts[2], 'hex');
  const actual = scryptSync(plain, salt, 64);
  if (actual.length !== expected.length) return false;
  return timingSafeEqual(actual, expected);
}

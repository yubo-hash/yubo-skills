#!/usr/bin/env node
/**
 * 先把 SQLite 的空库文件建出来，再让 Prisma 去建表。
 *
 * 为什么要多这一步：Prisma 的迁移引擎在部分 Windows 环境、杀毒软件拦截、
 * 或者沙箱里没法新建 SQLite 文件，会报一句没有细节的 "Schema engine error"。
 * 先建好空文件，迁移就稳定了。空文件本身就是一个合法的空 SQLite 库。
 */
const fs = require('node:fs');
const path = require('node:path');

require('./env');

const root = path.join(__dirname, '..');
const url = process.env.DATABASE_URL || 'file:./dev.db';

if (!url.startsWith('file:')) {
  console.log('[建库] 不是 SQLite（' + url.split(':')[0] + '），跳过');
  process.exit(0);
}

const raw = url.slice('file:'.length);
const target = path.isAbsolute(raw) ? raw : path.join(root, 'prisma', raw);
fs.mkdirSync(path.dirname(target), { recursive: true });

if (fs.existsSync(target)) {
  console.log('[建库] 数据库文件已存在：' + target);
} else {
  fs.closeSync(fs.openSync(target, 'a'));
  console.log('[建库] 已创建空数据库文件：' + target);
}

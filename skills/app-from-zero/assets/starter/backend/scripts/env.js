const fs = require('node:fs');
const path = require('node:path');

const file = path.join(__dirname, '..', '.env');
if (fs.existsSync(file)) {
  const keys = ['DATABASE_URL', 'PORT', 'SECRET_KEY', 'TOKEN_EXPIRES_IN', 'DEMO_MODE'];
  for (const raw of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    const match = raw.trim().match(/^(\w+)\s*=\s*(.*)$/);
    if (!match || !keys.includes(match[1])) continue;
    process.env[match[1]] ??= match[2].trim().replace(/^(['"])(.*)\1$/, '$2');
  }
}

#!/usr/bin/env node
import { chromium } from 'playwright';
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';

// ====================== 改这里 ======================
const CONFIG = {
  baseUrl: 'http://127.0.0.1:5173',
  user: 'demo',
  password: 'demo1234',
  loginPath: '/#/login',
  loginUser: 'input[placeholder*="账号"], input[autocomplete="username"]',
  loginPass: 'input[type="password"]',
  loginButton: 'button:has-text("登录")',
  // 要走一遍的页面。
  // openButton：打开这个页面上新增表单的按钮（没有表单就留空）
  // form：这个表单里的输入框，至少给一个
  // submit：这个表单的保存按钮
  pages: [
    {
      path: '/#/tickets',
      name: '报修单列表',
      openButton: 'button:has-text("新增报修单")',
      submit: 'button:has-text("保存")',
      form: { title: 'input[placeholder*="电梯"]' },
    },
  ],
  // 列表页每行是什么（用来数「连点之后多了几条」）。没有列表就留空。
  rowSelector: 'tbody tr',

  // 手机宽度
  mobileWidth: 375,
  screenshotDir: 'explore-output',

  // 本机已经装了 Chrome/Chromium 时可以填这个，省掉 400MB 下载。
  // 填了它就不用跑 npx playwright install chromium。
  // 也可以用环境变量 PLAYWRIGHT_CHROMIUM_PATH 指定，效果一样。
  // Windows 示例：C:/Users/<你的用户名>/AppData/Local/ms-playwright/chromium-1228/chrome-win64/chrome.exe
  executablePath: '',
};
// ====================================================

const targetUrl = new URL(CONFIG.baseUrl);
if (!['localhost', '127.0.0.1', '[::1]'].includes(targetUrl.hostname)) {
  throw new Error('只在本机测试副本中运行，已停止。');
}
const argv = process.argv.slice(2);
const headed = argv.includes('--headed');
const slow = argv.includes('--slow');

const problems = [];
const notes = [];
const seen = new Map();

function problem(level, title, detail) {
  // 同一个问题反复出现只记一条，次数附在后面
  const key = level + '|' + title + '|' + (detail || '');
  const found = seen.get(key);
  if (found) {
    found.count += 1;
    return;
  }
  const item = { level, title, detail, count: 1 };
  seen.set(key, item);
  problems.push(item);
  console.log(`  [${level}] ${title}${detail ? ' — ' + detail : ''}`);
}

mkdirSync(CONFIG.screenshotDir, { recursive: true });

// 也可以用环境变量 PLAYWRIGHT_CHROMIUM_PATH 指向本机已有的浏览器
const browserPath = CONFIG.executablePath || process.env.PLAYWRIGHT_CHROMIUM_PATH || '';
const browser = await chromium.launch({
  headless: !headed,
  ...(browserPath ? { executablePath: browserPath } : {}),
});
const context = await browser.newContext({
  viewport: { width: 1280, height: 800 },
  locale: 'zh-CN',
});
const page = await context.newPage();
page.setDefaultTimeout(5000);

// 控制台报错和失败请求一律抓下来
page.on('console', (msg) => {
  if (msg.type() === 'error') {
    problem('P1', '浏览器控制台报错', msg.text().slice(0, 300));
  }
});
page.on('pageerror', (err) => {
  problem('P1', '页面脚本直接崩了', String(err).slice(0, 300));
});
page.on('requestfailed', (req) => {
  problem('P1', '请求失败', `${req.method()} ${req.url()} — ${req.failure()?.errorText}`);
});
page.on('response', (res) => {
  const status = res.status();
  if (status >= 500) {
    problem('P1', '接口返回服务端错误', `${status} ${res.url()}`);
  } else if (status === 401 || status === 403) {
    problem('P1', '接口拒绝了这次请求', `${status} ${res.url()}`);
  } else if (status === 404) {
    // favicon 这类静态资源 404 基本是噪音，别跟真正的接口 404 混在一起
    const level = res.url().includes('favicon') ? 'P2' : 'P1';
    problem(level, '资源没找到（404）', res.url());
  } else if (status >= 400) {
    // 400 一般是校验拦住了，属于预期行为，记一笔就行
    problem('P2', `接口返回了 ${status}`, res.url());
  }
});

async function shot(name) {
  const file = join(CONFIG.screenshotDir, `${name}.png`);
  await page.screenshot({ path: file, fullPage: true });
  return file;
}

async function countRows() {
  if (!CONFIG.rowSelector) return null;
  try {
    return await page.locator(CONFIG.rowSelector).count();
  } catch {
    return null;
  }
}

async function pause(ms = 800) {
  await page.waitForTimeout(slow ? ms * 3 : ms);
}

let tested = 0;

try {
  // 1. 登录
  console.log('1. 登录 ' + CONFIG.baseUrl + CONFIG.loginPath);
  await page.goto(CONFIG.baseUrl + CONFIG.loginPath, { waitUntil: 'domcontentloaded' });
  await page.locator(CONFIG.loginUser).first().waitFor({ state: 'visible', timeout: 15000 });
  await page.fill(CONFIG.loginUser, CONFIG.user);
  await page.fill(CONFIG.loginPass, CONFIG.password);
  await page.click(CONFIG.loginButton);
  await pause(1500);
  if (page.url().includes('login')) {
    problem('P0', '登录后还停在登录页', '账号密码可能不对，或者登录逻辑有问题');
  } else {
    notes.push('登录正常');
  }

  // 2. 每个页面走一遍
  for (const target of CONFIG.pages) {
    console.log('2. 走页面 ' + target.path);
    await page.goto(CONFIG.baseUrl + target.path, { waitUntil: 'domcontentloaded' });
    await pause(1200);

    notes.push(`${target.name} 截图：${await shot(target.name + '-初始')}`);

    // 手机宽度
    await page.setViewportSize({ width: CONFIG.mobileWidth, height: 800 });
    await pause(400);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2);
    if (overflow) {
      problem('P2', '手机宽度下内容横向溢出', target.path);
      await shot(target.name + '-手机宽度');
    }
    await page.setViewportSize({ width: 1280, height: 800 });

    // 没有表单的页面只走到这里
    if (!target.form || !target.submit) continue;

    const first = target.form[Object.keys(target.form)[0]];

    // 表单可能因为上一次保存成功而关掉了，每一轮开始前先确保它开着
    async function ensureFormOpen() {

      const input = page.locator(first);
      if ((await input.count()) > 0 && await input.first().isVisible().catch(() => false)) {
        return true;
      }
      if (!target.openButton) return false;
      await page.click(target.openButton, { timeout: 5000 }).catch(() => {});
      // 等弹窗里的输入框真的能点，别急着填
      await input.first().waitFor({ state: 'visible', timeout: 8000 }).catch(() => {});
      return (await input.count()) > 0 && await input.first().isVisible().catch(() => false);
    }

    if (!(await ensureFormOpen())) {
      problem('P1', '选择器没选到输入框', `${first} 在 ${target.path} 上找不到，这页没测到`);
      continue;
    }
    tested++;

    // 每个场景单独兜底，某一步失败不影响后面的步骤
    const scenarios = [
      {
        name: '空表单',
        run: async () => {
          await page.click(target.submit);
          await pause(900);
          if (!(await page.locator(first).first().isVisible())) {
            problem('P1', '空表单提交后输入框消失', target.path + '，请核对是否新增了记录');
          }
        },
      },
      {
        name: '超长输入',
        run: async () => {
          await ensureFormOpen();
          await page.locator(first).first().fill('啊'.repeat(3000), { timeout: 8000 });
          await page.click(target.submit);
          await pause(900);
        },
      },
      {
        name: '奇怪字符',
        run: async () => {
          await ensureFormOpen();
          await page.locator(first).first().fill('试用「三号楼」🔧 & 灯泡', { timeout: 8000 });
          await page.click(target.submit);
          await pause(900);
        },
      },
      {
        name: '重复点击',
        run: async () => {
          await ensureFormOpen();
          const rowsBefore = await countRows();
          await page.locator(first).first().fill('重复点击测试', { timeout: 8000 });
          const submit = page.locator(target.submit).first();
          await submit.click();
          for (let index = 1; index < 8; index++) {
            if (!(await submit.isVisible())) break;
            if (await submit.isEnabled()) await submit.click({ timeout: 350 }).catch(() => {});
            await pause(60);
          }
          await pause(1000);
          const rowsAfter = await countRows();
          if (rowsBefore !== null && rowsAfter !== null && rowsAfter - rowsBefore > 1) {
            problem('P1', '重复点击后新增了多条记录', `操作前 ${rowsBefore} 行，操作后 ${rowsAfter} 行`);
          }
        },
      },
    ];

    for (const scenario of scenarios) {
      try {
        await scenario.run();
        notes.push(`${target.name} 截图：${await shot(target.name + '-' + scenario.name)}`);
      } catch (err) {
        problem('P1', `「${scenario.name}」这一步自己出错了`, String(err).split('\n')[0].slice(0, 200));
        await shot(target.name + '-' + scenario.name + '-失败').catch(() => {});
      }
    }
  }

} catch (err) {
  problem('P1', '探索过程中自己出错了', String(err).slice(0, 400));
} finally {
  await browser.close();
}

console.log('');
console.log('===== 探索结果 =====');
const order = { P0: 0, P1: 1, P2: 2 };
problems.sort((a, b) => order[a.level] - order[b.level]);
for (const item of problems) {
  const times = item.count > 1 ? `（出现 ${item.count} 次）` : '';
  console.log(`[${item.level}] ${item.title}${item.detail ? ' — ' + item.detail : ''}${times}`);
}
console.log('');
console.log(`实测了 ${tested} 个表单，截图在 ${CONFIG.screenshotDir}/`);
for (const note of notes) console.log('  · ' + note);
if (tested === 0) {
  process.exitCode = 2;
  console.log('⚠️ 一个表单都没测到。多半是选择器填错了，这不代表没问题。');
} else if (problems.length === 0) {
  console.log('已测试的表单未发现明显问题。');
} else if (problems.some(item => item.level !== 'P2')) {
  process.exitCode = 1;
}

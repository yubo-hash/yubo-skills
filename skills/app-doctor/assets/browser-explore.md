# 在浏览器里检查表单

给助手使用。模板会登录、提交表单并截图，只能在有权限的本机测试副本上运行。先确认副本里没有真实数据，且不会发通知、扣费或同步到正式系统。用户只允许只读检查时，跳过会写数据的操作。

## 准备

把本目录中的 `explore.mjs` 复制到测试项目的 `scripts/explore-browser.mjs`。默认配置对应「零基础做软件」的报修模板。在测试项目中安装 Playwright，已有可用浏览器时可以用环境变量 `PLAYWRIGHT_CHROMIUM_PATH` 指定可执行文件，省去第二条命令。

```bash
npm install --save-dev playwright
npx playwright install chromium
```

核对副本里的 `CONFIG`。按实际界面的文字和输入框属性选择元素，先试一个页面。

| 配置 | 用途 |
| --- | --- |
| `baseUrl` | 默认 `http://127.0.0.1:5173`，仅允许本机地址 |
| `loginPath`、`loginUser`、`loginPass`、`loginButton` | 登录页面、输入框和按钮，账号只用虚构演示资料 |
| `pages` | 要检查的页面。弹窗表单要有 `openButton`、`form` 和 `submit`，首个字段应是必填项 |
| `rowSelector` | 列表的数据行，默认 `tbody tr`。没有列表时留空，重复保存需要另外核对 |
| `mobileWidth` | 窄屏宽度，默认 375 像素 |

## 运行

先在测试项目启动服务并确认页面可以打开。在另一个终端进入同一项目，选择其中一条。

```bash
node scripts/explore-browser.mjs
node scripts/explore-browser.mjs --headed --slow
```

它会尝试登录、打开表单、空着提交、填写长文本和表情、重复点保存、缩窄窗口。报告包含实测表单数量、页面错误和请求失败线索。截图在项目下的 `explore-output/`，请勿直接公开。

## 怎么看结果

- 返回码 2 表示没有测到任何表单，先核对服务和选择器。
- 返回码 1 表示有需要复核的问题或执行异常。先看第一条失败和对应截图。
- 返回码 0 表示已运行的场景没有 P0 或 P1，仍可能有 P2 提示或未覆盖流程。没有业务断言的场景需查看截图确认。
- 空表单关闭不一定保存成功。重复点击后行数不变也可能是分页或筛选造成。用唯一的测试标题和刷新后的记录数复核。

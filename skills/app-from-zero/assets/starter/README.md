# 报修示例

本项目在你的电脑上运行。可以登录、查看报修单、新增记录和标记完成。演示账号只有一个，试用时请填写虚构内容。

## 第一次打开

请助手在**包含本文件的项目目录**执行下面两条命令，或自己打开终端执行。Windows、macOS 和 Linux 用法相同。需要 Node.js 18+ 和 npm，推荐使用受支持的长期维护版。首次准备需要联网。

```bash
node scripts/local.mjs setup
node scripts/local.mjs acceptance
```

看到「已启动」后，打开 `http://127.0.0.1:5173`。账号 `demo`，密码 `demo1234`。点「新增报修单」，标题填「三号楼灯不亮」，保存，再刷新。列表里应能找到这条记录。点「标记完成」后，状态变成「已完成」。

打开项目里的 `ACCEPTANCE.md` 试前五项。看不到页面时请保留第一条报错，请助手检查本机服务。只想显示地址、不自动打开浏览器时，在 `acceptance` 后加 `--no-open`。

## 关闭、继续和备份

- 结束时在启动窗口按 `Ctrl+C`。仅关闭浏览器不会停止服务。
- 下次回到这个项目文件夹，运行 `node scripts/local.mjs start`，无需重新建项目。
- 数据保存在 `backend/prisma/dev.db`。停服务后再备份，在单独的副本上验证恢复。不要公开发数据库、`backend/.env`、完整日志或带私人信息的截图。
- 如果提示端口 3000 或 5173 被占用，先检查上次的启动窗口是否还在。不要结束不认识的程序。
- `setup` 根据锁文件重新安装前后端依赖并建立本机数据库，已有 `backend/.env` 不会被覆盖。配置不符合本机样例时会停止，请先核对，别删库重来。

## 给助手和接手开发的人

检查前先停止示例。三条命令分别启动临时服务，使用独立的临时数据库，按顺序运行。

| 命令 | 能验证什么 |
| --- | --- |
| `node scripts/local.mjs verify` | 后端启动、类型检查、单元测试和前端构建 |
| `node scripts/smoke.mjs` | 登录、列表、新增、输入校验和状态更新 |
| `node scripts/e2e.mjs` | 首页能返回，前端转发的登录请求有结果。页面交互仍需实际打开验证 |

Windows 的 `.\scripts\setup.ps1`、`.\scripts\verify.ps1`、`.\scripts\acceptance.ps1`、`.\scripts\start.ps1` 和 Bash 的同名 `.sh` 都调用 `scripts/local.mjs`。

- 前端位于 `frontend/src/views`，使用 Vue 3、Vite 和 Element Plus。后端位于 `backend/src`，使用 NestJS 和 Prisma。服务检查地址为 `http://127.0.0.1:3000/health`。
- 数据模型在 `backend/prisma/schema.prisma`。在开发副本里改模型后，从 `backend` 运行 `npm run prisma:migrate`，核对迁移记录和已有数据，更新 `docs/api.md`、示例测试和验收步骤。
- 选装 `app-doctor` 后可在本机测试副本中继续检查表单。按它的 `assets/browser-explore.md` 准备浏览器和测试脚本。浏览器检查会新增记录，只用假数据。
- 发布前请单独设计正式账号和访问方式，关闭演示模式，去除登录页提示，不得带出演示账号、演示库和本机密钥。先验证备份和回退方案。换数据库需要重新核对迁移和导入结果。

项目需求见 `PROJECT.md`，技术选择见 `TECH.md`，进度见 `TODO.md`，缺陷记录见 `BUGS.md`，依赖来源见 `THIRD_PARTY.md`。

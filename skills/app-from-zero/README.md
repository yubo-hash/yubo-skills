# 零基础做软件 · app-from-zero

把你每天遇到的麻烦说出来就行。比如「群里的报修一多，我就不知道哪条还没处理」。助手会给你几种看得懂的做法，帮你查现成方案，再把选中的做法一步步变成可以试用的软件。

<img src="assets/preview.png" alt="报修单示意图，新增报修并查看待处理和已完成的记录" width="620">

## 第一次怎么用

解压做软件套件，把包含 `SKILL.md` 的 `app-from-zero` 文件夹放进助手的技能目录。如果下载了整个仓库，这个文件夹在 `skills/` 下。新建会话，想试示例时选一个空的工作文件夹，再复制下面一段。

**先看方案，暂时不改电脑里的文件**

```text
用 app-from-zero。我在物业前台，每天都有人报修，一忙就漏记。
先给三种不同的办法，说清谁来用、怎么操作，推荐一个最省事的。等我选。
```

**想马上看到页面**

```text
用 app-from-zero，在新目录里准备自带的报修示例。
请你自己检查、安装项目依赖、跑完测试，再打开本机页面让我试。
缺工具就告诉我具体缺哪一个、去哪下载。不要上线，不要导入真实数据。
```

**想继续做自己的项目**

```text
用 app-from-zero 接着这个项目做。先读已有记录，告诉我现在能用到哪一步。
接下来我想按「还没处理」筛选报修单。做完请你自己试，告诉我点哪里能看到变化。
```

说不清楚时只写「这个地方不对」也行。可以补一张打过码的截图，或让助手给你几个选项。想找现成项目可加装 `oss-reuse`，想单独做巡检可加装 `app-doctor`。只装主技能也能跑示例。

## 怎么知道它真的做完了

| 你做什么 | 应该看到什么 |
| --- | --- |
| 打开助手给的本机地址 | 登录页。默认是 `http://127.0.0.1:5173` |
| 输入 `demo` 和 `demo1234` | 出现「报修单」 |
| 点「新增报修单」，标题写「三号楼灯不亮」，保存 | 列表里出现这条记录 |
| 刷新页面，点这条记录的「标记完成」 | 记录还在，状态变为「已完成」 |
| 点「退出」，再后退 | 需要重新登录 |

试完说「请停掉示例，保留我填的记录」。下次打开同一个项目文件夹，请助手继续。验收记录在 `ACCEPTANCE.md`，项目想法、进度和问题分别在 `PROJECT.md`、`TODO.md`、`BUGS.md`。

**边界**　这是浏览器里的本机示例。换到另一台电脑不能直接用这个地址。自己的业务、多账号派单、桌面安装包、公开部署等都需要另做和验收。付费、公开、删除或正式导入前要明确确认。

## 卡住了怎么办

- 找不到技能时，检查技能目录下能否直接打开 `app-from-zero/SKILL.md`。如果中间还有一层 `app-builder-suite/`，把里面的技能文件夹移出来，再新建会话。
- 能生成文件但打不开时，告诉助手「检查是不是只生成了档案，示例和服务有没有启动」。不要反复初始化。
- 想反馈给作者时，可以在 [GitHub Issues](https://github.com/yubo-hash/yubo-skills/issues) 写「我发了什么话、点了哪里、以为会怎样、实际怎样」。别发账号、密钥、数据库或完整日志。

## 给需要自己运行的人

纯讨论不要求开发工具。生成项目需要 [Python](https://www.python.org/downloads/) 3.9+，运行模板需要 [Node.js](https://nodejs.org/) 18+ 和随附的 npm，建议选受支持的长期维护版。首次安装项目依赖要联网。本机示例使用 SQLite，无需另外装数据库或 Docker。

在解压后的技能目录可离线检查脚本。部分测试会调用本机 Node.js 和 npm。系统使用 `python3` 时替换命令中的 `python`。

```bash
python scripts/project_init.py --help
python -m unittest discover -s tests
```

在**项目工作区**运行下面的命令。把 `<SKILL_DIR>` 换成包含本技能 `SKILL.md` 的实际目录，`myapp` 换成新的文件夹名。

```bash
python "<SKILL_DIR>/scripts/project_init.py" --name "报修台账" --dir ./myapp --starter
cd myapp
node scripts/local.mjs setup
node scripts/local.mjs verify
node scripts/smoke.mjs
node scripts/e2e.mjs
node scripts/local.mjs acceptance
```

保留最后一个窗口，按 `Ctrl+C` 停止。下次在项目里运行 `node scripts/local.mjs start`。检查项和数据位置见生成项目的 `README.md`。默认保留已有文件和试用记录。需要第二轮清单可在项目目录运行以下命令。

```bash
python "<SKILL_DIR>/scripts/verify.py" --dir . --fast
python "<SKILL_DIR>/scripts/gen_acceptance.py" --dir . --out ACCEPTANCE-round2.md
```

不加 `--starter` 只生成项目档案和目录，没有运行中的软件。

## 许可

MIT

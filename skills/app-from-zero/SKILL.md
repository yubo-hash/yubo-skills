---
name: app-from-zero
version: 1.0.1
display_name: 零基础做软件
display_name_en: AppFromZero
description: "用户想从一个想法做出能试用的网站、后台或桌面软件，或者接着完善已有原型时使用。帮新手描述需求，查找可复用的开源方案，分步实现、主动检查并交给人试用。只咨询时不写文件，单独查错用 app-doctor，单独找开源用 oss-reuse。"
description_zh: "把你每天遇到的麻烦说出来，助手先给几种做法，帮你找现成方案，再一步步做出能点、能试的版本。"
description_en: "Turn an everyday problem into a working prototype. Compare open-source options, build one complete task at a time and verify it with the user."
examples_zh:
- "用 app-from-zero 帮我把「小区物业报修登记」做成一个能用的软件，先给我三个不同的做法让我挑。"
- "用 app-from-zero 帮我把这个想法做成一个能上线的网站，每做完一步给我能看见的结果。"
- "用 app-from-zero 看看我现在的项目还能不能继续做。"
examples_en:
- "Use app-from-zero to build me a small property-maintenance request app. Give me three different approaches to choose from first."
- "Use app-from-zero to turn this idea into a website I can put online, and show me something runnable at every step."
- "Use app-from-zero to review the project I already have and tell me how to continue."
author: "Yubo"
license: MIT
metadata:
  version: "1.0.1"
  display_name: "零基础做软件"
  display_description: "从一句话想法开始，帮你找现成方案、做出可运行的版本并带你验收。"
---

# 零基础做软件

先听用户要办什么事。技术选择由你负责，把选择对使用、维护和费用的影响讲清楚。每次告诉用户能看到什么、怎么试、还有什么没完成。术语换成[日常说法](references/glossary.md)。

## 先判断这次要做什么

| 用户的话 | 先做哪一步 |
| --- | --- |
| 「我说不清楚，帮我想想」「等我选」 | 给具体场景，等用户选择。只看方案时不写文件、不安装 |
| 「让我先试自带示例」 | 直接进入第 2 步，在空目录跑报修样例。不需要重新选型或搜索 |
| 「接着上次做」「已有代码」 | 先读项目说明、进度、未提交改动和已有档案，沿用原技术栈，别用模板覆盖 |
| 「出了问题」「这个按钮没反应」 | 先复现。已装 `app-doctor` 时按它排查，否则用下方的检查流程 |
| 「只找有没有现成的」 | 做第 1 步，只返回核实过的结果 |

能从项目里读到的事自己查。对真正影响结果的问题，一次给两三个容易选的答案，并说明推荐哪个。普通细节用可撤销的默认值。用户明确要求等待时停住。沉默不代表同意付费、删数据、发消息、公开部署、关联域名、提交、推送或发送真实资料。相关操作先核实已有授权，参见[安全与数据规则](references/safety.md)。

## 0. 把一句话变成能确认的场景

从用户原话或打码截图里找出使用者、动作和结果。例如「微信群里的报修会漏」可以做成前台记账、住户自己填单、师傅接单三个版本。按[场景卡](references/requirements.md)说明每天怎么用、看到什么、要留哪些资料。用户已经选定做法时直接沿用。

用户说「怪怪的」时给可指认的选项，例如「按了没反应、弹了提示，还是保存后找不到？」。不要求用户提供技术原因。确认后用一页写清第一版做什么、先不做什么，以及哪些细节是暂定的。

## 1. 先找可以直接用的方案

动手前先看用户提供的项目，再看开源成品。做新功能时，先看已有依赖能否解决，再按需查可复用的组件。已安装 `oss-reuse` 时按它评估。

单独安装本技能时，用不含个人资料的中英文关键词搜索，实际打开仓库、使用说明和许可证。最多列三个匹配项，说明能省掉什么、还缺什么、安装和日常维护由谁做。不够三个就按实际数量给。不能联网或打不开时标明未核实，别编候选。许可不明不复制代码。替换整个方案、下载运行陌生项目或接入外部服务前，说明影响并等确认。

新浏览器项目默认 Vue 3、TypeScript、NestJS、Prisma 和 SQLite。选择安装到电脑的软件时，另评估 Electron、离线需求、目标系统和安装包验收。现成模板只包含浏览器版本。用户有明确技术要求时优先遵循，详见[选型表](references/stack.md)。

## 2. 跑出第一个能点的版本

以下命令由助手执行。先解析本技能安装目录，替换 `<SKILL_DIR>`。检查 Python 3.9+、Node.js 18+ 和 npm，优先使用可用的受支持长期维护版。首次装项目依赖要联网。缺工具时先说明用途、官方获取方式和验证方法，不要求用户改系统安全策略。不能执行时说明卡点，别宣称已启动。

只在用户选定的工作区中新建项目。以下以新文件夹 `myapp` 为例，已有同名项目就换一个空目录。源码内是 `assets/starter/`，单包内是 `assets/starter.zip`，初始化脚本会自动识别。

```bash
python "<SKILL_DIR>/scripts/project_init.py" --name "报修台账" --dir ./myapp --starter
cd myapp
node scripts/local.mjs setup
node scripts/local.mjs verify
node scripts/smoke.mjs
node scripts/e2e.mjs
python "<SKILL_DIR>/scripts/verify.py" --dir . --fast
node scripts/local.mjs acceptance
```

- 按顺序执行，任一步失败先处理，不能跳过去报成功。`verify`、`smoke` 和 `e2e` 分别验证构建与测试、报修操作和前后端登录。它们各自启动临时服务，不要与已运行的示例抢端口。
- 最后一条要保留运行窗口。无桌面时加 `--no-open`。确认页面能打开才给本机地址 `http://127.0.0.1:5173`、账号 `demo`、密码 `demo1234`。带用户试「新增报修单 → 填标题 → 保存 → 刷新 → 退出」。停用时在启动窗口按 `Ctrl+C`，下次用 `node scripts/local.mjs start`。
- 生成器不带 `--starter` 只准备档案和目录。默认不覆盖同名文件。不要在用户已有项目上用 `--force`。若业务与报修无关，先把业务名词、字段和流程改成用户需要的内容，自检也要同步调整，别把样例当成交付的软件。

## 3. 每做完一个功能就主动找问题

1. 选一个用户能从头做到尾的动作。把界面、保存、出错提示一起完成。
2. 检查本机可信项目的类型、测试和构建。已装 `app-doctor` 时按其主动巡检流程做。未装时运行项目自己的命令，并在测试副本上走一遍正常操作、空输入、重复点击、刷新和重新打开。改动涉及页面时实际打开它，不能打开就标为未测。
3. 发现问题先复现，记下预期、实际现象和最短步骤。属于本次授权范围的缺陷，修完用同一步骤再试，补回归检查。只要求检查时先列证据，别改文件。无法复现时给最少的现象选项，不靠猜测改代码。
4. 报告本次做到了什么、用户怎么点、实测结果和未测范围。更新项目进度。自动化检查不能替代真人验收。

## 4. 接真实资料

用虚构数据试通。导入前解释一条记录代表什么，在脱敏副本上预演，列出新增、冲突和跳过数量。确认备份能在独立位置恢复，并取得正式写入授权。不要把密码、真实资料或完整日志放进提示词、反馈和项目档案。

## 5. 交给别人试，再决定是否上线

初始化已经生成 `ACCEPTANCE.md`。先用开头五项，随后按业务修改或补充验收场景。已有反馈要保留，如需新清单，改用新的文件名。

```bash
python "<SKILL_DIR>/scripts/gen_acceptance.py" --dir . --out ACCEPTANCE-round2.md
```

按[真人验收](references/acceptance-test.md)记下卡点，把「点了哪里、原以为会怎样、实际看到什么」转成可复现的问题。用户没有授权时不代发反馈。

区分「在这台电脑上能用」「交给别人试过」「已经对外开放」。需要对外使用时按[部署说明](references/deploy.md)解释费用、备份、更新和回退。先移除演示账号、登录提示和本机配置，换独立密钥和正式数据环境。部署只能在用户明确授权的范围内进行。

## 6. 留下下次能接着做的记录

按[阶段验收标准](references/milestones.md)和[交接清单](references/handoff.md)核对。维护 `PROJECT.md` 的需求和假设、`TECH.md` 的技术理由、`TODO.md` 的下一步、`BUGS.md` 的问题与复测、`THIRD_PARTY.md` 的来源与许可证。新会话先读已有记录，别让用户从头复述。

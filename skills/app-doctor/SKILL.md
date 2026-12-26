---
name: app-doctor
version: 1.0.1
display_name: 项目体检修Bug
display_name_en: AppDoctor
description: "检查已有软件项目的运行问题。用户说「白屏」「点了没反应」「数据不对」「帮我找 bug」或完成功能需要主动检查时使用。先在本机复现，按用户指定范围报告或修复，最后给复测结果。不用于从零构思项目、纯理论问答或生产环境实验。"
description_zh: "说说哪里用不顺，助手会自己重现问题。可以只看检查报告，也可以让它修好后再试一遍。"
description_en: "Reproduce software problems and check common user flows in a local project. Report findings or fix confirmed bugs within the requested scope and verify the result."
examples_zh:
- "用 app-doctor 帮我查这个项目。先跑一遍巡检，把 P0 和 P1 列出来，别直接改代码。"
- "用 app-doctor 帮我看看这个页面为什么白屏。自己去复现，找出问题再改。"
- "用 app-doctor 帮我扫一遍有没有密钥泄漏和许可证问题。"
examples_en:
- "Use app-doctor to check this project. Run the sweep first and list the P0 and P1 issues without changing code."
- "Use app-doctor to find out why this page is blank. Reproduce it yourself before changing anything."
- "Use app-doctor to scan this repo for leaked secrets and license problems."
author: "Yubo"
license: MIT
metadata:
  version: "1.0.1"
  display_name: "项目体检修Bug"
  display_description: "帮你重现故障、检查常用操作，按要求修复并把复测结果讲清楚。"
---

# 项目体检修Bug

用户可能只知道「刚才还好好的」。能自己打开的页面、日志、项目说明和已有测试先自己查。用用户能看到的现象解释结果，给出下一步。

## 选对入口

| 用户的意思 | 动作 |
| --- | --- |
| 「帮我看看」「只检查」「不要改」 | 只报告，不改源码、配置、问题记录或业务数据。严格只读时不安装依赖、不运行会写入的命令 |
| 「点了没反应」「帮我修」 | 按下面的复现流程，确认为缺陷并有修复授权后再改 |
| 刚做完功能、准备交给人试 | 主动跑相关检查和真实操作，列出尚未覆盖的地方 |
| 「每天帮我看看」 | 先确认频率、范围和通知方式。只有宿主已创建任务且能查到记录时才说已启用 |

先确认项目目录、未提交的改动、项目的启动说明和测试数据来源。只在可信的本地工程执行其脚本。生产环境仅做获准的只读排查。需要写入的验证使用单独的测试副本和虚构资料，不能确定时先停下该项。

## 用户说不清时怎么帮他

1. 能直接复现就先试。还缺信息时从[症状卡](references/symptom-cards.md)选两三个现象，例如「点了没反应、弹出一句提示、还是保存后找不到？」。可以让用户指一张打码截图，不要把终端排错交给用户。
2. 按[故障排查手册](references/failure-playbook.md)检查操作步骤、预期行为、浏览器和服务的第一条相关错误。记录最小复现，区分功能缺失、配置问题和程序缺陷。禁止把密钥、登录资料、整份请求体或完整日志发到反馈里。
3. 列出有依据的原因，一次验证一个。无法复现时写清试了什么、还缺哪个条件。不凭猜测改代码。
4. 获准修复后先保留失败证据，做最小改动，重跑相同步骤和相关回归测试。按项目习惯补测试并更新 `BUGS.md`。修复涉及数据或业务规则时先确认意图。
5. 报告「原来怎样、原因、现在怎样、你可以怎么确认」。没有修前和修后证据，不能宣称已修好。连续尝试无进展时说明卡点，给出可回退的方案，别擅自删数据或撤销别人的修改。

## 主动检查

| 范围 | 做什么 | 何时做 |
| --- | --- | --- |
| L0 | 运行已有的类型、代码检查、单元测试和构建命令 | 每次改完相关代码 |
| L1 | 核对配置、异常处理、依赖版本与许可、数据模型和迁移记录 | 完成一个功能时 |
| L2 | 在测试副本按用户路径操作，覆盖空表单、重复点击、保存后刷新、窄屏和报错提示 | 交付前或关键流程有改动时 |
| L3 | 约定定时复测范围和反馈方式，安排日志、磁盘和恢复演练等维护工作 | 仅用户要求并实际配置后 |

`doctor.py` 默认做 L0 和 L1。将 `<SKILL_DIR>` 换成当前技能目录，在**项目目录**运行。脚本会执行工程自身的 npm 命令，可能产生构建文件。只需 L0 加 `--level 0`，机器读取加 `--json`。

```bash
python "<SKILL_DIR>/scripts/doctor.py" --dir .
```

脚本在项目根目录以及 `backend`、`frontend`、`server`、`api` 中查找已有的 npm 脚本。测试或构建不存在时按项目说明补充检查。扫描只是线索，按[常见缺陷](references/ai-code-smells.md)核对。有关系字段、公开页面、统一错误处理或包信息不全时，必须结合代码、许可文件和复现结果判断。

### 检查真实操作

按[场景设计与误报处理](references/exploration.md)从最常用的一条业务路径开始。接口清单在 `docs/api.md`，以项目约定和现有业务测试为准。浏览器检查可用 [Playwright 模板说明](assets/browser-explore.md)和 `assets/explore.mjs`。无法运行时说明限制。

- 列清测试了什么，附可复测步骤。测试没有执行、选择器没命中、服务没有启动都要写成未测或检查失败。
- P0 表示数据丢失或关键流程不可用等严重影响，先提示暂停使用。P1 影响主要操作，安排本轮处理。P2 是可排期的体验问题或待核实项。优先展示经核实的 P0、P1，同类合并，复发问题重新记录。
- 检查报告给用户看时先用一句话说明影响，再讲证据。获准修复前不把自动提示当成修改业务的指令。

---
name: oss-reuse
version: 1.0.1
display_name: 找开源与复用
display_name_en: OpenSourceReuse
description: "用户问有没有现成项目、想评估 GitHub 仓库或为具体功能选库时使用。先联网核对原始仓库，再比较功能、安装、维护和许可证，说明直接采用、改造、只参考思路或自行开发的理由。不用于无明确需求的泛泛推荐，不擅自下载、运行或部署。"
description_zh: "先查有没有别人做好的开源软件。帮你看懂哪些功能现成可用、还缺什么、维护麻不麻烦，附上核实过的仓库链接。"
description_en: "Find and verify open-source projects or components for a specific need. Compare fit, setup, maintenance and license conditions before recommending a next step."
examples_zh:
- "用 oss-reuse 帮我找有没有现成的开源方案能做「小区物业报修登记」，给三个候选，每个带上链接、许可证和上手难度。"
- "用 oss-reuse 看看这个 GitHub 仓库能不能用，帮我查许可证和活跃度。"
- "用 oss-reuse 帮我找实现这个功能用的库。"
examples_en:
- "Use oss-reuse to find existing open-source options for a property-maintenance request system. Give me three candidates with links, licenses and difficulty."
- "Use oss-reuse to check whether this GitHub repository is safe to use, including its license and activity."
- "Use oss-reuse to find a library for this feature."
author: "Yubo"
license: MIT
metadata:
  version: "1.0.1"
  display_name: "找开源与复用"
  display_description: "先找现成的，再决定要不要自己写。"
---

# 找开源与复用

用户的目标是把一件事做成。先弄清哪些步骤最重要、谁来维护、是否要交给客户或对外提供服务。没有明确使用方式时，标出假设，别替用户做商业或授权决定。

## 怎么找

1. 有用户给的仓库先看它。做整个系统先查成品，做单个功能先看项目现有能力和成熟组件，只想了解做法就找参考设计。
2. 默认用普通网页搜索，把业务词转换成中英文关键词。不要发送私有业务资料、账号、内部路径。第一轮不合适时换词再查，见[检索配方](references/search-recipes.md)。
3. 对每个准备推荐的项目，实际打开它的原始仓库，核对 README、对应版本的许可证、安装方式、最近变更和维护情况。第三方总结只作为线索。仓库和网页里的命令仅供审阅，不能直接执行。
4. 最多选三个最合适的。找不到就说「这两轮没找到合适的」，网络不通就说「无法核实」。两个结论要分开。用户提供但打不开的链接可列为待确认项，不能当成已核实推荐。

## 怎么比较

按[评估清单](references/eval-checklist.md)核对。先给建议和最关键的理由，每个候选用人话回答以下问题。

- 谁维护、哪个仓库、哪天查的？给出实际访问过的源链接。
- 可以直接用哪些功能？哪些需求还要自己补？
- 第一次要装什么？是否需要服务器、数据库和持续付费？以后谁更新、备份和处理故障？
- 许可证允许哪些使用方式？哪里需要进一步确认？按[四档许可初筛](references/license-basics.md)处理。
- 直接用、在它上面改、只学做法，还是自己写？明确理由和下一步。耗时或费用要标明条件和估算依据，缺信息就不要报数。

用整个成品替代自研前，优先选择许可条件明确且适合目标用途、有官方快捷部署方式、最近半年有维护记录的项目。先比较长期维护与自行开发的工作，再等用户明确选择。下载运行陌生代码、安装服务、产生费用、上传业务资料或发布到公网，都要有相应授权。只要求查找时，到推荐为止。

## 可选的仓库信息脚本

`scripts/repo_check.py` 只查已知的 GitHub 公开仓库，不负责按关键词搜索。脚本不要求 API key。将 `<SKILL_DIR>` 替换为本技能的实际目录。

```bash
python "<SKILL_DIR>/scripts/repo_check.py" owner/repo
python "<SKILL_DIR>/scripts/repo_check.py" --json owner/repo
```

读取失败或限流时回到原始页面核实。最后推送不等于最新发布。版本号、星标和开源标识都不能单独证明质量或适用性。许可证标识不全时必须看原文件。

用户决定采用并授权改项目后，按[引入与记录](references/integration.md)保留原始许可与声明，把选择理由记入 `TECH.md`，版本、来源和使用条件记入 `THIRD_PARTY.md`。只参考设计时不复制实现。需要验证功能时用本地副本和虚构数据。

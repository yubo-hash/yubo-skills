# yubo-skills

我自己写的 Agent Skills 合集。每个技能是一个独立目录，入口是 `SKILL.md`，按 Agent Skills 规范编写，**Codex CLI、Claude Code、MiniMax Code 都能直接装、直接用**。

> 现在只有 1 个技能，后面会持续往里加。每个技能都是自己实际用过、跑通之后才放进来；没实测过的不会贴上来。

之前的 `video-downloader-skills` 单仓库已经并入这里，视频下载技能现在的位置是 `skills/video-downloader/`。

---

## 技能列表

| 技能 | 目录 | 一句话说明 | 状态 |
| --- | --- | --- | --- |
| 视频下载 | [`skills/video-downloader`](skills/video-downloader) | 粘贴抖音 / 快手的分享链接，自动存成带音轨的 MP4 | ✅ 已实测（抖音、快手端到端跑通） |

---

## 安装

### 方式一：整个仓库克隆（推荐）

```bash
git clone https://github.com/yubo-hash/yubo-skills.git
cd yubo-skills
```

然后把需要的技能目录拷进本机的 skills 目录：

| Agent | skills 目录（Windows） |
| --- | --- |
| Codex CLI | `C:\Users\<你的用户名>\.codex\skills\` |
| MiniMax Code | `C:\Users\<你的用户名>\.minimax\skills\` |
| Claude Code | `C:\Users\<你的用户名>\.claude\skills\` |

拷完在 Agent 里重启 / 刷新即可被识别。

### 方式二：用安装脚本

仓库自带安装脚本，支持一次装多个：

```powershell
# 装全部技能到 Codex 的 skills 目录
.\install\install.ps1

# 只装一个，并指定目标目录
.\install\install.ps1 -Skill video-downloader -Target "$env:USERPROFILE\.minimax\skills"
```

macOS / Linux：

```bash
./install/install.sh                      # 全部
./install/install.sh video-downloader     # 指定技能
```

脚本不会覆盖已存在的同名目录，除非加 `-Force`（Windows）或 `--force`（macOS / Linux）。

### 方式三：直接用命令行

部分技能自带脚本，不装成 Skill 也能直接跑。以视频下载为例：

```bash
python skills/video-downloader/scripts/download.py "<分享链接或整段分享文案>" --out ./downloads
```

---

## 目录结构

```
yubo-skills/
├── README.md                   # 本文件：技能总览与安装说明
├── LICENSE                     # MIT
├── CONTRIBUTING.md             # 怎么往里加一个新技能
├── install/
│   ├── install.ps1             # Windows 安装脚本
│   └── install.sh              # macOS / Linux 安装脚本
└── skills/
    └── video-downloader/       # 一个技能 = 一个目录
        ├── SKILL.md            # 入口：说明这个技能什么时候用、怎么用
        ├── README.md           # 详细文档：安装、参数、实现要点、故障排查
        ├── settings.example.json
        ├── agents/openai.yaml  # Agent 界面里的显示名
        ├── scripts/            # 可执行脚本
        ├── references/         # 补充资料：环境准备、实测笔记、故障对照表
        └── tests/              # 离线单元测试
```

约定：

- 技能目录名 = `SKILL.md` 里的 `name`，用小写连字符。
- 每个技能自带 `SKILL.md`（给 Agent 看）+ `README.md`（给人看）。
- `settings.local.json` 是本机配置，**不进版本库**；能公开的默认值写在 `settings.example.json`。
- 有网络依赖的技能在 `README.md` 里写清依赖和自检命令。

---

## 许可

本仓库自有内容采用 [MIT 协议](LICENSE)。

部分技能可能引用或改编了第三方开源项目，这类文件在各自目录内保留原始 LICENSE / NOTICE；详情见 [CONTRIBUTING.md](CONTRIBUTING.md) 的「第三方内容」一节。

---

## 反馈

哪个技能用着别扭、或者哪个平台解析失效了，欢迎开 issue。视频下载这类依赖平台结构的技能，平台一改版就可能失灵，欢迎把报错贴上来一起修。
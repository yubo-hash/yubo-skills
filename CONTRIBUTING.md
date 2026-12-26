# 往这个仓库加一个技能

这个仓库是「我自己在用、并且跑通了的技能」的合集。所以收录标准很简单：**自己实际用过，链路跑通，有据可查**。

---

## 目录约定

一个新技能就是一个目录，放在 `skills/` 下：

```
skills/<技能名>/
├── SKILL.md              # 入口：Agent 读的就是这个
├── README.md             # 给人看的详细文档
├── settings.example.json # 可选：本机配置的公开默认值样例
├── agents/openai.yaml    # 可选：Agent 界面里的显示名
├── scripts/              # 可选：可执行脚本
├── references/           # 可选：环境准备、实测笔记、故障对照表
└── tests/                # 可选：离线单元测试
```

要求：

- 目录名 = `SKILL.md` 里的 `name`，小写连字符，和别的技能不重名。
- `SKILL.md` 必须有 YAML frontmatter，至少包含 `name` 和 `description`。
- `description` 要写清**什么时候该用这个技能**（触发条件）、**能做什么**，以及**明确不做什么**。Agent 靠这句话决定要不要用，所以别写成一堆形容词。
- 本机配置、账号、密钥一律走 `settings.local.json`（已被 `.gitignore` 排除），公开默认值写进 `settings.example.json`。
- 有网络依赖的技能，`README.md` 里必须写清依赖清单、安装命令和一条**自检命令**（离线能跑的那种）。

## SKILL.md 推荐的写法

```markdown
---
name: <技能名>
description: "<一句话：做什么 + 什么时候用 + 不支持什么>"
---

# <中文标题>

<支持范围表格>

## 执行
1. ...
2. ...

## 默认口径
## 边界
## 维护
```

一份好的 SKILL.md 有三个特征：

1. **支持范围用表格写死**，包括「明确不支持」的那几行，别让 Agent 去猜。
2. **默认口径写死**，比如默认清晰度、默认输出目录，别留给模型即兴发挥。
3. **边界写死**，哪些事不该做、失败时不要瞎改代码。

## 提交前自查清单

- [ ] `SKILL.md` 的 `name` 和目录名一致
- [ ] `description` 写了触发条件和不支持的范围
- [ ] `settings.local.json` 没进版本库（`git status` 里确认）
- [ ] 没有真实账号、密钥、内网地址、个人隐私数据
- [ ] 依赖有明确的安装说明和自检命令
- [ ] 有脚本的技能至少有一条离线测试（`python -m unittest discover -s tests`）
- [ ] 根目录 `README.md` 有技能说明、独立下载入口和能直接复制的提示词
- [ ] 更新技能后重新生成并检查对应的 ZIP
- [ ] 提交信息按 Conventional Commits，例如 `feat(skills): 新增 xxx 技能`

## 生成技能包

在仓库根目录运行下方命令。打包脚本需要 Python 3.9 或更高版本，不依赖额外的包。

```bash
python install/pack.py video-downloader
```

打开 `packages/video-downloader.zip`，检查 `SKILL.md` 在第一层，并在解压后的目录执行自检。脚本按 [公开文件清单](install/pack.py) 打包，跳过本机配置、缓存和下载结果。新增资源类型时先核对清单，避免缺少依赖或打包私人文件。

## 第三方内容

如果技能里引用、改编或依赖了别人的开源项目：

- 把原项目的 LICENSE / NOTICE 原样放进技能目录（例如 `skills/<技能名>/LICENSE`、`NOTICE`）。
- 在技能 README 里写清来源项目和它自己的协议。
- 不要把别人的作品当自己的原创发布；本仓库的 MIT 只覆盖我自己的部分。

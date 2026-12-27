# 贡献指南

这里收录实际用过、别人能按说明复现的技能。提交时请写清谁会用、解决什么问题、怎么验证。没有测过的环境或平台，请直接标出来。

## 技能目录

一个可单独安装的技能占一个目录。做软件套件由 `app-from-zero`、`app-doctor` 和 `oss-reuse` 组成。视频下载和桌面行情挂件各自单独放在 `video-downloader` 和 `market-ticker`。

```text
skills/<技能名>/
├── SKILL.md               # 助手读取的入口
├── README.md              # 给用户看的安装步骤、示例和常见问题
├── agents/openai.yaml     # 可选的界面信息
├── settings.example.json  # 可公开的配置样例
├── scripts/               # 技能调用的脚本（安装脚本、自检脚本也在这里）
├── references/            # 按需查看的说明
├── assets/                # 技能配图、模板和运行资源
└── tests/                 # 离线测试
```

- 目录名和 `SKILL.md` 的 `name` 保持一致，使用小写英文和连字符。改名时同步核对提示词、安装命令和打包清单。
- Markdown、Python 和 Bash 使用 UTF-8 无 BOM 和 LF 换行。Windows PowerShell 脚本使用 UTF-8 带 BOM 和 CRLF 换行。
- `SKILL.md` 开头的 YAML 包含 `name`、`version`、`display_name`、`display_name_en`、`description`、`description_zh`、`description_en` 和 `author`。中英文示例各不超过 3 条。可参考 [视频下载的入口文件](skills/video-downloader/SKILL.md)。
- 说明助手什么时候应使用技能、要执行哪些步骤、怎么判断成功，以及哪些操作需要先取得用户确认。
- 在技能 README 里给出可以直接复制的提示词、预期结果和一条离线自检命令。涉及网络或外部工具时，写清需要哪些依赖、怎么安装和怎么排错。
- 新增脚本时补上能重现问题的测试。第三方内容请注明来源，按原许可保留相应的 LICENSE、NOTICE 等文件。

## 为技能配图

每个技能的预览图保存在 `skills/<技能名>/assets/preview.png`。仓库首页和技能 README 引用同一张图，解压安装包后也能查看。建议使用 1080 × 592 的横图，用替代文字写清图中展示的操作或结果。

优先使用示例数据和自行绘制的图。不要把桌面、聊天、账号或真实业务记录一起截进来。涉及价格的示意图要标明“示例”。

## 运行测试

在仓库根目录运行。打包和校验需要 Python 3.9 或更新版本，只使用标准库。各技能的运行依赖见各自的 README。视频合并测试需要能找到 FFmpeg。

```bash
python -m pytest skills -q -rs
```

也可以在单个技能目录运行 `python -m unittest discover -s tests`。更改了报修示例时，再按照[模板说明](skills/app-from-zero/assets/starter/README.md)在新生成的项目里验证启动、保存和刷新。

## 更新公开下载包

改过技能里的代码、模板或文档后，在仓库根目录重新生成对应的包，再做校验。

```bash
python install/pack.py --bundle app-from-zero app-doctor oss-reuse
python install/pack.py video-downloader
python install/pack.py market-ticker
python install/validate_skill.py
```

| 公开文件 | 解压后应当看到 |
| --- | --- |
| [app-builder-suite.zip](packages/app-builder-suite.zip?raw=true) | 三个独立的技能文件夹和 LICENSE。每个文件夹里都有 `SKILL.md`。报修模板 `assets/starter.zip` 由初始化脚本自动展开。 |
| [video-downloader.zip](packages/video-downloader.zip?raw=true) | 根目录下的 `SKILL.md`、`scripts/`、`references/` 和配套文件。 |
| [market-ticker.zip](packages/market-ticker.zip?raw=true) | 根目录下的 `SKILL.md`、`scripts/`、`references/`；程序源码在 `assets/market-ticker.zip` 里，安装脚本会展开。 |

校验脚本默认核对所有技能入口和以上三个下载包。想单独试一个技能时，可以按下面的例子生成、检查本地单包。

```bash
python install/pack.py app-doctor
python install/validate_skill.py app-doctor
```

## 提交前检查

- [ ] 首页的下载入口、使用示例和目录名一致，解压后能按说明运行。
- [ ] 用 [打包脚本](install/pack.py) 生成公开 ZIP。新增资源类型时检查打包清单，确认模板内没有个人资料或开发环境文件。
- [ ] `packages/` 只提交上表的公开包。其他本地打包结果、上架资料和头像留在本机。
- [ ] 带完整程序的技能（目前是 `market-ticker`）需要验证 `assets/` 里的程序目录在打包后会压成同名 `.zip`，安装脚本两种形态都能用。
- [ ] 用 `git diff --cached --stat` 核对待提交文件。不要提交 `.env`、`settings.local.json`、密钥、数据库、下载结果或测试截图。
- [ ] 提交标题采用 Conventional Commits，例如 `fix(skills): 修复报修单保存后刷新丢失的问题`。正文写明原因和验证结果。

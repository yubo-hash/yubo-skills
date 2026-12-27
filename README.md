# ![Yubo Skills](assets/yubo-skills.svg)

这里有三套可以交给 AI 助手用的技能。选好你想做的事，下载对应的 ZIP，再把下面的示例发给助手。

| 你想做什么 | 下载 | 先看用法 |
| --- | --- | --- |
| 从一句话开始做软件，找现成方案，查问题、修 Bug | **[零基础做软件套件](packages/app-builder-suite.zip?raw=true)** | [试试报修登记](#零基础做软件) |
| 保存抖音、快手、B 站的公开视频，或只查画质和时长 | **[视频下载](packages/video-downloader.zip?raw=true)** | [先查一条视频](#视频下载) |
| 在桌面看 ETH、A 股、黄金、基金行情，还能自己挑要显示哪些 | **[桌面行情挂件](packages/market-ticker.zip?raw=true)** | [先查一个价格](#桌面行情挂件) |

## 怎么安装

选择能读取本地文件、运行命令的 AI 助手。如果只是讨论软件需求，可以先跳过运行环境的准备。

1. 下载并解压上表中需要的 ZIP。下载了整个仓库的读者可以直接在 `skills/` 里选文件夹。
2. **做软件**可以只装 `app-from-zero`。需要单独体检或查开源项目时，再装 `app-doctor` 和 `oss-reuse`。**视频下载**请把压缩包解压到名为 `video-downloader` 的文件夹。**桌面行情挂件**请把压缩包解压到名为 `market-ticker` 的文件夹，然后跑它自己的安装脚本（见下）。
3. 在助手里导入对应文件夹，或把它复制到助手的技能目录。打开每个技能文件夹，应当能直接看到 `SKILL.md` 和 `scripts/`。保留里面的所有文件，包括 `assets/` 里的压缩模板。
4. 打开新会话，复制下面任意一段话。助手如果找不到技能，先检查有没有多套一层文件夹。

不确定怎么装，可以让助手打开解压后的文件夹，再发这段话。

```text
请找出这个文件夹里有哪些 SKILL.md，用中文告诉我每个技能能做什么。
帮我把选中的技能装到当前助手的个人技能目录。遇到同名技能先跳过。
装完告诉我如何确认它能用，缺什么工具也请说清楚。
```

## 零基础做软件

用自己的话描述每天遇到的麻烦就行。助手会帮你补齐没说清的地方，查有没有现成工具，再按你选的办法一步步做。

**只有一个想法，先听方案**

```text
用 app-from-zero。我在物业前台，业主把报修发到群里，一忙就漏记。
先看看有没有现成方案，给我三种做法，推荐最省事的一种。
我说不清的地方，请举例让我选。等我选好再动手。
```

**想马上看到一个能点的页面**

新建一个空文件夹，让助手在里面工作，再发这段话。

```text
用 app-from-zero 在新目录里启动自带的报修示例，只在本机试用。
请先检查依赖，跑完测试，确认网页能打开后给我地址和演示账号。
带我新增一条报修，刷新后再看记录还在不在。不要上线。
```

运行示例需要 Python 3.9+、Node.js 18+ 和 npm。首次安装依赖需要联网，数据保存在本机。示例支持登录、新增报修单和标记完成。多人协作、桌面安装包和公网部署需要另做。

| 想继续做什么 | 可以直接发给助手 |
| --- | --- |
| [把示例改成自己的项目](skills/app-from-zero/README.md) | 用 `app-from-zero` 继续。我要按“还没处理”筛选报修，做完自己试一下，告诉我在哪里点。 |
| [查问题、修 Bug](skills/app-doctor/README.md) | 用 `app-doctor` 检查这个项目。我点了保存，刷新后记录却没了。先在测试副本里重现，修好后照原来的步骤再试一次。 |
| [找现成软件](skills/oss-reuse/README.md) | 用 `oss-reuse` 找能登记和跟进报修的开源项目。请实际打开仓库，最多给三个，说明还缺什么、谁来维护。先别安装。 |

## 视频下载

从抖音、快手或 B 站复制分享链接，带着文案一起发也可以。B 站支持 BV 号、av 号和指定分 P。只保存你自己发布或已获授权的公开作品。

**第一次用，先检查环境和视频信息**

```text
用 video-downloader 检查本机依赖。只看 B 站需要的部分。
如果环境可用，查一下 BV1Ut4y1y7iW 第 23 P 的标题、时长和可用画质。
先别下载视频。
```

**想保存视频，发完这段再贴分享链接**

```text
用 video-downloader 下载我接下来发的视频，选最高可用画质，保存为 MP4。
放在当前工作目录的「视频素材」文件夹，遇到重名就保留两份。
完成后告诉我文件位置、实际画质和大小。
```

平台提供的画质可能不同。下载 B 站视频需要合并音视频，抖音需要浏览器组件。缺依赖时请看[环境准备](skills/video-downloader/references/setup.md)。

[只下载某一集和命令行用法](skills/video-downloader/README.md) · [常见问题](skills/video-downloader/references/troubleshooting.md) · [实测记录](skills/video-downloader/references/notes.md)

## 桌面行情挂件

在桌面上放一个小挂件，显示 ETH/USDT 等加密货币、A 股指数与个股、黄金白银、基金 ETF 的实时行情。
能自己勾选要显示哪些标的；某一类资产的网络取不到时，会直接写「当前网络不支持」并说明是哪个数据源不通，不会编一个数字。
数据全部在本机抓取，不上传任何东西。

这个技能带一个完整的本地程序（后台服务 + MCP 服务 + 桌面挂件），所以要多一步安装。解压后跑一次安装脚本：

```powershell
powershell -ExecutionPolicy Bypass -File market-ticker\scripts\install.ps1
```

```bash
bash market-ticker/scripts/install.sh
```

脚本会把程序复制到 `~/.market-ticker/app`、在 Codex 里注册插件、给别的 Agent 生成 MCP 配置片段，并拉起后台服务和挂件。
只想检查不改动，用 `-Check`（PowerShell）或 `--check`（Bash）。

装完自检：

```powershell
python market-ticker\scripts\selfcheck.py
```

**第一次用，先查一个价格**

```text
用 market-ticker 查一下 ETH/USDT 现在多少钱，涨了还是跌了。
```

预期：给出价格、涨跌幅和实际用的数据源。网络不通时会说明是哪个源不通。

**换成我要的标的**

```text
用 market-ticker 把自选改成 ETH/USDT 和伦敦金，其他的都去掉。
```

预期：自选只剩这两项，桌面挂件随之变成两行。

**问这台机器能看什么**

```text
用 market-ticker 检查一下这台电脑的网络现在能不能看加密货币、A 股和黄金。
```

预期：逐类给出「可用 / 被拦截 / 不支持」和原因。

桌面小挂件只在 Windows 上有原生实现（真透明、圆角、投影、点击穿透）；macOS 和 Linux 走 Tk 版本。
[安装细节和命令行用法](skills/market-ticker/README.md) · [常见问题](skills/market-ticker/references/troubleshooting.md) · [实测记录](skills/market-ticker/references/notes.md)

## 用仓库脚本安装

下载并解压整个仓库后，在含有 `install/` 和 `skills/` 的目录里运行。下面两行分别安装做软件套件和视频下载，按需选一行。

**Windows PowerShell**

```powershell
.\install\install.ps1 -Skill app-from-zero,app-doctor,oss-reuse
.\install\install.ps1 -Skill video-downloader
.\install\install.ps1 -Skill market-ticker
```

**macOS / Linux**

```bash
bash install/install.sh app-from-zero app-doctor oss-reuse
bash install/install.sh video-downloader
bash install/install.sh market-ticker
```

脚本默认复制到 `~/.codex/skills/`。Bash 设置了 `CODEX_HOME` 时会使用该目录下的 `skills/`。指定其他目录可用 PowerShell 的 `-Target` 或 Bash 的 `--target`。同名技能默认跳过。确认要覆盖同名脚本和文档后，再加 `-Force` 或 `--force`。安装脚本只复制文件，依赖需要另外准备。

`market-ticker` 复制完还要跑一次它自己的安装脚本，才能装上后台服务和桌面挂件：

```powershell
.\install\install.ps1 -Skill market-ticker
powershell -ExecutionPolicy Bypass -File ~\.codex\skills\market-ticker\scripts\install.ps1
```

## 遇到问题

可以把下面这段填好，发到 [GitHub Issues](https://github.com/yubo-hash/yubo-skills/issues)。记不清细节时，写下最后一步和看到的现象就行。发出前请遮住个人信息，不要附上密码、密钥、数据库或完整日志。

```text
我用的技能和 AI 助手是……
我发了这句话，或点了这个按钮……
我以为会看到……
实际看到的是……
```

[贡献与打包指南](CONTRIBUTING.md) · [MIT 许可](LICENSE) · [Yubo](https://github.com/yubo-hash)

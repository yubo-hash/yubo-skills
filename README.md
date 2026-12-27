# ![Yubo Skills](assets/yubo-skills.svg)

**5 个技能，3 个下载包。** 点配图看完整用法，或直接下载 ZIP。

[做软件套件 ↓](packages/app-builder-suite.zip?raw=true) · [视频下载 ↓](packages/video-downloader.zip?raw=true) · [行情挂件 ↓](packages/market-ticker.zip?raw=true) · [安装](#怎么安装)

## 选一个技能

| 场景预览 | 可以这样问助手 |
| --- | --- |
| [<img src="skills/app-from-zero/assets/preview.png" width="316" alt="报修单示例，新增一条记录，区分待处理和已完成">](skills/app-from-zero/README.md) | **[零基础做软件](skills/app-from-zero/README.md)**　`app-from-zero`<br><br>群里报修常漏记。给我三种办法，选好后做个能点的页面。<br><br>[下载做软件套件](packages/app-builder-suite.zip?raw=true) |
| [<img src="skills/app-doctor/assets/preview.png" width="316" alt="检查代码并复测出错的操作">](skills/app-doctor/README.md) | **[项目体检与修 Bug](skills/app-doctor/README.md)**　`app-doctor`<br><br>点了保存，刷新后记录没了。在测试副本里重现，修好再复测。<br><br>[下载做软件套件](packages/app-builder-suite.zip?raw=true) |
| [<img src="skills/oss-reuse/assets/preview.png" width="316" alt="选择开源项目时核对许可条款、最近维护和安装步骤">](skills/oss-reuse/README.md) | **[找开源项目](skills/oss-reuse/README.md)**　`oss-reuse`<br><br>找三个现成的报修系统，核对许可和维护情况，告诉我还缺什么。<br><br>[下载做软件套件](packages/app-builder-suite.zip?raw=true) |
| [<img src="skills/video-downloader/assets/preview.png" width="316" alt="查看视频信息，将有权保存的作品下载为 MP4">](skills/video-downloader/README.md) | **[视频下载](skills/video-downloader/README.md)**　`video-downloader`<br><br>先查这条视频的标题、时长和画质，等我选好再保存为 MP4。<br><br>[下载视频技能](packages/video-downloader.zip?raw=true) |
| [<img src="skills/market-ticker/assets/preview.png" width="316" alt="挂件显示 ETH/USDT 和伦敦金，图中价格仅作示例">](skills/market-ticker/README.md) | **[桌面行情挂件](skills/market-ticker/README.md)**　`market-ticker`<br><br>自选只留 ETH/USDT 永续合约和伦敦金，网络不通时告诉我。<br><br>[下载行情挂件](packages/market-ticker.zip?raw=true) |

## 怎么安装

**做软件套件**　解压后有三个技能文件夹。刚开始可以只装 `app-from-zero`，也可以单独装另外两个。把选中的文件夹导入助手，或复制到它的技能目录。打开技能文件夹应该能直接看到 `SKILL.md`。

**视频下载**　解压到 `video-downloader` 文件夹，导入整个文件夹。只保存自己发布或已获授权的公开作品。抖音、快手和 B 站需要的工具不同，先看[环境准备](skills/video-downloader/references/setup.md)。

**桌面行情挂件**　解压到 `market-ticker` 文件夹，在里面运行[专用安装脚本](skills/market-ticker/README.md#安装)。脚本会安装本地程序并生成 MCP 配置。只复制技能文件夹不会启动挂件。

不确定助手的技能目录在哪，可以在解压后的目录打开新会话，把这段话发给能操作本机文件的助手。

```text
请找出文件夹里的 SKILL.md，告诉我每个技能能做什么。
把我选中的技能装到当前助手里，遇到同名技能先跳过。
如果还要安装依赖或启动后台程序，请先说明，再告诉我怎么验证。
```

<details>
<summary><b>已经下载整个仓库？展开查看命令行安装方法</b></summary>

在仓库根目录运行，每行对应一个下载包，按需选择。做软件和视频下载的脚本默认把技能复制到 `~/.codex/skills/` 并跳过同名目录。可以用 `-Target` 或 `--target` 换目录。Bash 也会读取 `CODEX_HOME`。行情挂件直接调用专用安装脚本。

**Windows PowerShell**

```powershell
.\install\install.ps1 -Skill app-from-zero,app-doctor,oss-reuse
.\install\install.ps1 -Skill video-downloader
powershell -ExecutionPolicy Bypass -File .\skills\market-ticker\scripts\install.ps1
```

**macOS / Linux**

```bash
bash install/install.sh app-from-zero app-doctor oss-reuse
bash install/install.sh video-downloader
bash skills/market-ticker/scripts/install.sh
```

</details>

## 装好后先试一次

- **做软件**　新建空目录，让助手启动[报修示例](skills/app-from-zero/README.md)。新增一条报修，刷新页面后检查记录还在不在。
- **视频下载**　让助手[检查依赖](skills/video-downloader/README.md#命令行用法)，先查一条视频的信息，不写入文件。
- **行情挂件**　让助手打开设置，选好要看的标的。隐藏后说「显示行情挂件」即可找回。[挂件看不见时怎么查](skills/market-ticker/references/troubleshooting.md)

## 反馈

在 [GitHub Issues](https://github.com/yubo-hash/yubo-skills/issues) 写下技能名、助手名、最后一步操作、预期和实际结果。截图请遮住个人信息，别附上密钥、数据库或完整日志。

[贡献与打包指南](CONTRIBUTING.md)　·　[MIT 许可](LICENSE)　·　[Yubo](https://github.com/yubo-hash)

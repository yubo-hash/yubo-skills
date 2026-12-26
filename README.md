# ![Yubo Skills](assets/yubo-skills.svg)

我是 [Yubo](https://github.com/yubo-hash)。这里分享我自己写的 Agent Skills，每个都能单独安装，也配了可以直接复制的提示词。

**[下载 ZIP](packages/video-downloader.zip?raw=true)**　·　[国内安装指南](#国内工具怎么装)　·　[命令行](skills/video-downloader/README.md#命令行用法)　·　[常见问题](skills/video-downloader/references/troubleshooting.md)

## Skills

### 视频下载 · video-downloader

从 **抖音、快手、B 站** 复制分享文案，整段发给助手就行。可以直接存成 MP4，也可以只看视频信息。遇到一套几十集的 B 站课程，指定第几 P 就只保存那一集。

[查看技能说明](skills/video-downloader/README.md)　·　[阅读脚本](skills/video-downloader/scripts)　·　[查看实测记录](skills/video-downloader/references/notes.md)

**复制这段，下一条消息直接发链接。**

```text
用 video-downloader 下载我接下来发的视频。
选最高清晰度，存成 MP4，重名保留两份。
放在当前工作目录的「视频素材」文件夹。
告诉我保存位置、实际清晰度和文件大小。
```

**想先试试？** 装好后复制下面这段。这个例子只查一条公开素材的信息，不会下载视频。

```text
用 video-downloader 查询 B 站视频
BV1Ut4y1y7iW 的第 23 P。
只看标题、时长和可用画质，先别下载。
```

<details>
<summary><b>更多提示词</b>　只下某一 P · 一次处理多个链接</summary>

**只保存第 2 P**

```text
用 video-downloader 下载下一条 B 站视频。
只要第 2 P。如果没有，请告诉我共几 P。
不要下载其他分集。
```

**整理多条分享文案**

```text
我会发几条分享文案。用 video-downloader
逐条保存视频，放到「待剪辑」文件夹。
用表格列出平台、标题和文件位置。
没下成功的，单独列出原因。
```

</details>

## 国内工具怎么装

先下载 **[video-downloader.zip](packages/video-downloader.zip?raw=true)**。如果下载了整个仓库，先解压，再从 `packages/` 取出这个小包。需要上传文件夹时，把小包解压到 `video-downloader/`，打开就能看到 `SKILL.md` 和 `scripts/`。

| 桌面工具 | 怎么装 | 怎么用 |
| --- | --- | --- |
| [WorkBuddy](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills-Market) | 左侧 **专家·技能·连接器 → 技能 → 添加技能 → 上传技能**，选择技能 ZIP | 到 **已安装** 确认已启用，新建任务并粘贴上面的提示词 |
| [豆包工作](https://www.feishu.cn/content/article/7677519271848610746) | 在桌面端的 **技能** 页面选择导入本地技能，按文件选择器提示上传 ZIP 或解压后的完整文件夹 | 在能访问本机的任务中点 **更多技能**，选中视频下载，再发提示词 |
| [千问办公](https://docs.qwenwork.cn/features/skills) | 左侧 **扩展 → 技能 → 安装技能**，上传解压后的 `SKILL.md` 和配套文件，保留目录结构 | 在对话框输入 `/` 选择技能，或直接点名 `video-downloader` |

**第一次使用，先把这段发给助手。** 如果找不到导入入口，也可以在支持本机执行的任务中选中解压后的文件夹，再发这段话。

```text
请打开 video-downloader 的 SKILL.md。
先在本机检查依赖，不要下载视频。
运行 python scripts/download.py --check
告诉我各平台缺哪些依赖，如何安装。
```

> [!NOTE]
> 助手需要能运行本地 Python、访问视频站点并写入目标目录。只在网页里粘贴提示词，视频不会自动出现在电脑上。若客户端不支持运行脚本，可按 [本机运行指南](skills/video-downloader/references/setup.md) 操作。三款工具的入口按官方资料整理，未逐一在客户端实测。

<details>
<summary><b>Codex、Claude Code、MiniMax Code 和终端用户</b></summary>

将解压后的 `video-downloader/` 文件夹放入对应工具的技能目录，保留 `video-downloader/SKILL.md` 这一层。也可以在仓库根目录运行下面的安装脚本。默认安装到 Codex，同名目录会跳过。

| 工具 | 用户技能目录 |
| --- | --- |
| Codex | `~/.codex/skills/` |
| Claude Code | `~/.claude/skills/` |
| MiniMax Code | `~/.minimax/skills/` |
| 千问办公 | `~/.qwenworkcn/skills/` |

**Windows PowerShell**

```powershell
.\install\install.ps1 video-downloader
```

**macOS / Linux**

```bash
bash install/install.sh video-downloader
```

指定其他目录时，PowerShell 用 `-Target`，Bash 用 `--target`。更新旧版可分别加 `-Force` 或 `--force`，会覆盖同名脚本和文档，保留本机配置、虚拟环境和下载文件。

安装脚本只复制技能文件。打开新会话后，可以发送上面的自检提示词，或自行 [准备 Python 环境](skills/video-downloader/references/setup.md)。

</details>

---

请只保存自己发布或已获授权的内容。遇到问题欢迎提 Issue，附上平台、链接类型和去掉个人信息的报错即可。

[仓库地址](https://github.com/yubo-hash/yubo-skills)　·　[贡献指南](CONTRIBUTING.md)　·　[MIT 许可](LICENSE)

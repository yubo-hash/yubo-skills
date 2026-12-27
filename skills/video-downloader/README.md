# 视频下载 · video-downloader

支持抖音、快手和 B 站。可以单条保存、指定分 P，也可以依次处理多个链接。

<img src="assets/preview.png" alt="视频预览与保存为 MP4 的示意图" width="620">

从 App 点「分享 → 复制链接」，连同文案一起粘贴即可。脚本把视频保存为本地 MP4，重名自动加上 `_2`、`_3`。只想确认内容时可以先查询，不写视频文件。

[环境准备](references/setup.md)　·　[命令行用法](#命令行用法)　·　[排查问题](references/troubleshooting.md)　·　[实测记录](references/notes.md)

## 第一次安装

把 `video-downloader.zip` 解压到 `video-downloader` 文件夹，将整个文件夹放进助手的技能目录。下载了整个仓库时可以直接用 `skills/video-downloader/`。确认能打开 `video-downloader/SKILL.md`，再开一个能运行本机命令的新会话。

```text
请用 video-downloader 检查本机依赖，先不下载视频。
按抖音、快手和 B 站分别告诉我哪些能用，缺少的工具该怎么装。
```

## 发给助手

**下载到指定目录**　复制后再发一条分享文案。

```text
用 video-downloader 下载我接下来发的视频。
保存到当前目录的「素材」文件夹。
优先选 720p，保留声音。
完成后给我文件链接，注明实际清晰度。
```

**试一下 B 站分 P**　这条可以原样发送。

```text
用 video-downloader 查一下这条视频的第 23 P。
https://b23.tv/BV1Ut4y1y7iW
只看标题、时长和当前画质，不下载文件。
```

## 支持哪些链接

| 平台 | 可以发什么 | 注意事项 |
| --- | --- | --- |
| 抖音 | `v.douyin.com` 短链、`/video/` 作品页、带 `modal_id` 的链接 | 需要 Playwright 和 Chromium。图集不支持 |
| 快手 | `v.kuaishou.com` 短链、带 `authorId` 的 `/short-video/` 链接 | 复制完整分享文案，保留问号后的参数 |
| B 站 | BV 号、av 号、`b23.tv` 短链、电脑或手机的 `/video/` 链接 | 普通投稿默认第 1 P。`?p=2` 指定第 2 P，`--page` 可覆盖链接选择 |

只处理公开且你有权保存的作品。不支持直播、图文、番剧、付费内容、登录可见内容或整套合集采集。B 站的清晰度取决于平台给访客提供的音视频轨，下载时用 FFmpeg 合并，不会把低清视频放大成高清。

## 命令行用法

首次使用先按 [环境准备](references/setup.md) 安装依赖。进入含 `SKILL.md` 的目录，使用同一个 Python 环境执行命令。

**1. 离线检查依赖**　分别给出每个平台缺少的组件。

```bash
python scripts/download.py --check
```

**2. 在线查询，不下载**　先看一个公开示例的第 23 P。

```bash
python scripts/download.py "BV1Ut4y1y7iW" --page 23 --info --json
```

**3. 保存视频**　把引号里的文字换成你有权保存的链接。多条链接用空格分隔，放在同一对引号内。

```bash
python scripts/download.py "粘贴视频链接" --out "./视频素材"
```

| 参数 | 用途 |
| --- | --- |
| `--check` | 仅检查本地依赖，不访问视频平台 |
| `--info` | 查询视频元数据和实际档位，不创建下载目录 |
| `--out DIR` | 指定文件夹，默认是运行命令时所在目录下的 `downloads` |
| `--page N` | 只处理单个 B 站投稿的第 N P，从 1 开始，超出范围会报错 |
| `--quality Q` | 默认 `best`。可优先选 `1080`、`720` 或兼容性更好的 `h264`。实际档位以返回结果为准 |
| `--json` | 输出 JSON 数组，按输入顺序返回每条的 `ok`、标题、画质等。下载成功时包含 `path` 和 `bytes` |
| `--headed` | 解析抖音时显示浏览器窗口 |

**保存偏好**　复制 [settings.example.json](settings.example.json) 为同目录的 `settings.local.json`。例如下面的设置把视频存进用户主目录下的 `Videos`。命令行参数优先，未设置的字段使用默认值。

```json
{
  "out_dir": "~/Videos",
  "quality": "720"
}
```

<details>
<summary><b>开发与测试</b></summary>

入口为 [scripts/download.py](scripts/download.py)。[链接识别](scripts/resolve.py) 负责短链和分 P，[抖音](scripts/douyin.py)、[快手](scripts/kuaishou.py) 和 [B 站](scripts/bilibili.py) 分别解析作品，[文件下载](scripts/downloader.py) 负责写入和合并。退出码 `0` 表示全部成功，`1` 表示至少一项失败，`2` 表示输入或配置错误。

```bash
python -m unittest discover -s tests -v
```

测试使用本地样本。未安装 FFmpeg 时，真实合并测试会跳过。脚本的外部依赖列在 [requirements.txt](scripts/requirements.txt)，FFmpeg 及各 Python 包遵循各自的许可。

</details>

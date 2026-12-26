---
name: video-downloader
version: 1.0.0
description: "Downloads the video from a shared Douyin (抖音) or Kuaishou (快手) link, including the full share text pasted from the app. Resolves the share short link, picks the highest available quality, and saves an MP4 with audio. Use when the user pastes a Douyin/Kuaishou video link or share text and wants the video saved locally; not for other platforms, live streams, or image-text posts."
descriptions:
  zh-Hans: "根据抖音或快手的分享链接（含 App 复制出来的整段分享文案）下载视频，自动解析短链、选择最高可用清晰度、保存带音轨的 MP4 文件。用于用户粘贴抖音/快手视频链接并要求保存到本地；不支持其他平台、直播和图文作品。"
displayNames:
  zh-Hans: "视频下载"
  en: "Video Downloader"
---

# 视频下载（抖音 / 快手）

把抖音、快手的分享链接或整段分享文案变成一个本地 MP4 文件。范围仅限这两个平台的其他平台请直接告知用户不支持，不要尝试临时拼凑。

## 支持范围

| 平台 | 链接形态 | 状态 |
| --- | --- | --- |
| 抖音 | `v.douyin.com/xxx` 短链、`douyin.com/video/<id>`、`douyin.com/note/<id>`、`?modal_id=` | 已实测通过 |
| 快手 | `v.kuaishou.com/xxx` 短链、`kuaishou.com/short-video/<id>?authorId=` | 已实测通过 |

明确不支持：西瓜视频、B 站、小红书、微博等其它平台；直播流；图文/图集作品；付费或仅粉丝可见的内容。遇到这些直接说明，不要用其它工具绕。

## 执行

`SKILL_DIR` 表示本 SKILL.md 所在目录。

1. 读取 `SKILL_DIR/settings.local.json`（不存在就用默认值，不追问）。可用字段：`out_dir`（输出目录，默认 `downloads`）、`quality`（默认 `best`）。用户本次明确指定的值优先。

2. 确认依赖可用。优先使用 `SKILL_DIR/.venv/Scripts/python.exe`，没有则用系统 Python。检查 `requests`、`playwright` 是否已安装；`playwright` 还需要浏览器内核（`python -m playwright install chromium`）。缺失时按 [setup.md](references/setup.md) 处理。

3. 调用：

   ```
   python "SKILL_DIR/scripts/download.py" "<用户给的链接或分享文案>" --out "<输出目录>"
   ```

   `--out` 传步骤 1 读到的 `out_dir`（目录不存在时脚本会自动创建）。
   常用参数：`--info`（只解析不下载，用于确认标题与清晰度）、`--quality 1080|720|best|h264`、
   `--json`（结构化输出）。用户给的是整段分享文案时，原样作为参数传入即可，脚本会自己挑出其中的链接。

4. 脚本输出 `[OK] 平台 | 标题 | 大小 -> 完整路径`。成功后用 `<deliver-assets>` 交付该 MP4（`type="file"`），并说明平台、标题、清晰度、文件大小和落盘绝对路径。

5. 失败时脚本会打印 `[FAIL]` 与具体原因，按 [troubleshooting.md](references/troubleshooting.md) 处理，不要凭猜测改代码。

## 默认口径

- 清晰度默认取最高可用档（`best`）。抖音按码率选、快手优先 HEVC（体积更小、画质相当）。
- 输出文件名格式 `<平台>_<标题>_<作品ID>.mp4`；标题里的非法字符会替换为下划线。重名文件自动加序号，不覆盖。
- 抖音与快手 CDN 都要求带对应站点 Referer 才能下载，脚本已内置，不要手工去掉。
- 本机没有 ffmpeg，但这两条链路拿到的都是已合成的单文件 MP4（视频+音频同轨），不需要 ffmpeg。产物若出现音视频分离，说明平台改版，需要处理 DASH 分轨后再交付。

## 边界

- 只下载用户自己有权保存的内容：自己发布的、已获授权的、或属于合理引用的素材。不得用于二次分发、商用搬运或去除作者署名。
- 下载他人作品时不要替用户做授权判断，若用户明确要求搬运他人内容，先说明版权与平台条款风险。
- 抖音需要开一次无头浏览器页面来获取平台自己生成的请求签名，这是当前唯一可靠的取数方式（实测直连构造签名会被风控拦成 403）。因此每个作品约需数秒到十几秒，不要承诺秒级返回，也不要为此改成高频并发。
- 浏览器只用于取签名，下载本身走普通 HTTP 请求。
- 视频与音频分离、需要 ffmpeg 合并、批量账号采集等需求不在本技能范围内，用户提出时说明限制并给出替代建议。

## 维护

平台改版会让解析失效。判断某个平台是否还能用，直接跑一次 `--info`：能出标题和清晰度就是好的。抖音侧的签名细节、快手必须带 `authorId` 的原因等实测结论记录在 [references/notes.md](references/notes.md)。

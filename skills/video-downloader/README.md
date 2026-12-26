# 视频下载（抖音 / 快手）

根据**分享链接**下载短视频的 Agent Skill（Codex CLI / Claude Code / MiniMax Code 通用）。当前支持**抖音**与**快手**：粘贴 App 复制出来的整段分享文案，或直接给链接，自动解析短链、挑选最高可用清晰度，保存为带音轨的 MP4。

> 本技能是 [codex-skills](https://github.com/yubo-hash/codex-skills) 仓库里的一个技能。只想用这一个的话，把 `skills/video-downloader/` 单独拷到自己的 skills 目录也能用。

> 项目状态：可用。抖音、快手均已端到端实测通过（详见下方「实测结果」）。后续会陆续补充其它平台与更多功能。

---

## 支持平台

| 平台 | 支持的链接形态 | 状态 | 备注 |
| --- | --- | --- | --- |
| 抖音 | `v.douyin.com/xxx` 短链、`douyin.com/video/<id>`、`douyin.com/note/<id>`、`?modal_id=` | ✅ 已实测 | 最高 1080p，无水印 |
| 快手 | `v.kuaishou.com/xxx` 短链、`kuaishou.com/short-video/<id>?authorId=` | ✅ 已实测 | 优先 HEVC，体积更小 |

暂不支持：西瓜视频、B 站、小红书、微博等其它平台；直播流；图文/图集作品；付费或仅粉丝可见的内容。

---

## 实测结果

| 场景 | 输入 | 产物 |
| --- | --- | --- |
| 抖音（整段分享文案） | `7.86 复制打开抖音，看看【某人的作品】… https://v.douyin.com/iLYNG8vA/ 复制此链接…` | 9,932,163 字节 MP4，含视频轨 + 音频轨，1080p 无水印 |
| 快手（长链） | `https://www.kuaishou.com/short-video/3xwzr5dveyqc5fa?authorId=3xv7d3j7hqqpksi` | 528,665 字节 MP4，含视频轨 + 音频轨 |

产物为**已合成的单文件 MP4**（音视频同轨），无需 ffmpeg 即可直接播放。

---

## 安装

### 1. 获取代码

```bash
git clone https://github.com/yubo-hash/codex-skills.git
cd codex-skills
```

技能代码在 `skills/video-downloader/` 下，下面所有命令都在这个目录里执行：

```bash
cd skills/video-downloader
```

也可以用仓库自带的安装脚本（Windows）：

```powershell
.\install\install.ps1 -Skill video-downloader
```

macOS / Linux：

```bash
./install/install.sh video-downloader
```

### 2. 安装依赖

三个 Python 包，外加 Playwright 的浏览器内核（抖音必需，见下）：

```bash
pip install -r scripts/requirements.txt
```

推荐用独立虚拟环境，避免污染系统 Python：

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r scripts/requirements.txt
```

### 3. 安装浏览器内核

抖音的请求签名由网页自己生成，必须有真实浏览器跑一次页面来捕获，因此需要 Chromium：

```bash
python -m playwright install chromium
```

国内网络下载 Chromium 可能很慢或失败，可先切镜像：

```bash
set PLAYWRIGHT_DOWNLOAD_HOST=https://npmmirror.com/mirrors/playwright/
python -m playwright install chromium
```

### 4. 自检

```bash
python scripts/download.py --help
```

再跑一次只解析不下载，确认整条链路可用：

```bash
python scripts/download.py "https://www.douyin.com/video/7315711007567924489" --info
```

输出 JSON 且 `ok: true` 即环境就绪。

---

## 使用方法

### 方式一：作为 Skill 使用（推荐）

把本目录（`skills/video-downloader/`）拷到 Agent 的 skills 目录下：

| Agent | Windows 路径 |
| --- | --- |
| Codex CLI | `C:\Users\<你的用户名>\.codex\skills\video-downloader\` |
| MiniMax Code | `C:\Users\<你的用户名>\.minimax\skills\video-downloader\` |
| Claude Code | `C:\Users\<你的用户名>\.claude\skills\video-downloader\` |

或在会话里说「下载这个抖音视频：<粘贴分享文案>」，由 Skill 读取 `SKILL.md` 后按流程执行。

### 方式二：命令行直接使用

```bash
python scripts/download.py "<链接或整段分享文案>" --out <输出目录>
```

**整段分享文案可以直接原样传入**，脚本会自己从中挑出链接，不需要先手动提取。例如：

```bash
python scripts/download.py "7.86 复制打开抖音，看看【唐尼是个der的作品】全世界除了我，应该没人买这些东西吧？ https://v.douyin.com/iLYNG8vA/ 复制此链接，打开Dou音搜索，直接观看视频！" --out ./downloads
```

### 命令行参数

| 参数 | 说明 | 默认值 |
| --- | --- | --- |
| `target` | 分享链接，或整段分享文案（必填） | — |
| `--out DIR` | 输出目录，不存在会自动创建 | `downloads` |
| `--quality Q` | 清晰度：`best` / `1080` / `720` / `h264` | `best` |
| `--info` | 只解析并打印信息，不下载 | 关 |
| `--headed` | 抖音解析时显示浏览器窗口（调试用） | 关（无头） |
| `--json` | 以 JSON 输出结果，便于程序消费 | 关 |

### 输出示例

```
[OK] douyin | 全世界除了我，应该没人买这些东西吧？ | 9.47 MB -> ./downloads/douyin_全世界除了我，应该没人买这些东西吧？_7315711007567924489.mp4
```

文件名格式为 `<平台>_<标题>_<作品ID>.mp4`，标题中的非法字符会被替换为下划线；重名文件自动追加序号，不覆盖已有文件。

### 作为 Python 库调用

```python
import sys
sys.path.insert(0, "scripts")

import douyin, kuaishou

info = douyin.parse("7315711007567924489", quality="best")
print(info["title"], info["play_url"])

info = kuaishou.parse("3xwzr5dveyqc5fa", page_url="https://www.kuaishou.com/short-video/3xwzr5dveyqc5fa?authorId=3xv7d3j7hqqpksi")
print(info["title"], info["play_url"])
```

两个 `parse()` 返回同一套结构：

| 字段 | 说明 |
| --- | --- |
| `platform` | `douyin` / `kuaishou` |
| `title` / `author` | 标题与作者昵称 |
| `duration` | 时长（毫秒） |
| `cover` | 封面图地址 |
| `play_url` / `play_urls` | 播放地址（`play_urls` 为多 CDN 备份） |
| `quality` / `height` / `bit_rate` | 选中档位信息 |
| `formats` | 全部可用档位清单 |
| `referer` | 下载时必须携带的 Referer |

---

## 目录结构

```
codex-skills/
└── skills/
    └── video-downloader/
        ├── SKILL.md                  # Skill 入口：支持范围、默认口径、执行流程
        ├── README.md                 # 本文件
        ├── settings.example.json     # 配置样例（out_dir / quality）
        ├── agents/openai.yaml        # Agent 界面显示名
        ├── scripts/
        │   ├── download.py           # 统一命令行入口
        │   ├── resolve.py            # 链接识别、短链展开、平台判定、作品 ID 提取
        │   ├── douyin.py             # 抖音解析
        │   ├── kuaishou.py           # 快手解析
        │   ├── downloader.py         # 文件下载与命名
        │   └── requirements.txt
        ├── references/
        │   ├── setup.md              # 环境准备与自检
        │   ├── troubleshooting.md    # 故障排查对照表
        │   └── notes.md              # 平台实测笔记（改版时先看这里）
        └── tests/
            └── test_resolve.py       # 离线单元测试
```

运行测试：

```bash
python -m unittest discover -s tests -v
```

---

## 实现要点

### 抖音：为什么必须借浏览器

抖音 web 接口 `aweme/v1/web/aweme/detail/` 需要一组签名与指纹参数：`a_bogus`、`uifid`、`webid`、`fp`/`verifyFp`、`version_code=190500`、`x-secsdk-web-signature`，外加配套 cookie。手工构造会被风控拦成：

```
403 Blocked by ArgusSecurityPlugin Signature Not Found
```

实测对比了三条现成路线，全部不通：

| 方案 | 实测结果 |
| --- | --- |
| **yt-dlp** | `DouyinIE` 源码里留着 `# TODO: Run verification challenge code to generate signature cookies`，签名未实现；且 `_VALID_URL` 不匹配 `v.douyin.com` 短链 |
| **f2** | PyPI 0.0.1.7 与 GitHub master 版均 403，其 `version_code=290100` 已落后于现网 |
| **videodl** | 官方每日巡检面板上抖音 client 状态为 fail（`videoInfoRes` 已不在 SSR 数据中，改为客户端拉取） |

因此本项目的做法是：用 Playwright 打开作品页，捕获页面自己发出的 detail 请求（带真实签名），再用普通 HTTP 请求重放取 JSON，最后下载 CDN 直链。

补充实测结论：签名与作品绑定（不同作品的 `a_bogus`/`fp`/`webid` 全部不同），但时效较长（捕获后 240 秒重放仍然有效），所以每个作品开一次浏览器即可。

### 快手：必须带 authorId

快手作品页是 SSR 的，`window.__APOLLO_STATE__` 里直接带播放地址，**不需要 cookie、不需要浏览器**。但请求链接必须带 `authorId`：

| URL | 页面长度 | 状态树节点数 | 作品节点 |
| --- | --- | --- | --- |
| `.../short-video/<id>?authorId=xxx` | 89172 | 21 | ✅ 有 |
| `.../short-video/<id>`（无 authorId） | 74947 | 13 | ❌ 无 |

另外 `v.kuaishou.com` 短链的**第二跳会指向 CDN 域名**，跟到底会拿到非 HTML 内容，所以只跟到出现 `/short-video/` 为止。

> 这些结论的完整实测记录见 [`references/notes.md`](references/notes.md)。平台改版时先看它，能省掉大量重复排查。

---

## 扩展新的平台

新增平台按下面的步骤接入，现有架构不用改：

1. **新建 `scripts/<平台名>.py`**，实现 `parse(<作品ID>, ...) -> dict`，返回与 `douyin.py` / `kuaishou.py` 相同结构的字典（至少要有 `platform`、`title`、`play_url`、`referer`）。如果平台需要签名，参考 `douyin.py` 用 Playwright 捕获页面自身请求的方式。

2. **在 `scripts/resolve.py` 注册**：把平台域名加进 `DOUYIN_HOSTS` / `KUAISHOU_HOSTS` 那一组常量，在 `platform_of()` 里返回平台标识，并实现一个 `extract_<平台>_id()` 从链接里抽作品 ID、在 `resolve()` 里补上对应分支。

3. **在 `scripts/download.py` 的 `_parse_one()` 里加一个 `elif`**，调用新模块的 `parse()`。

4. **在 `SKILL.md` 的「支持范围」表格里登记**，写清支持的链接形态；不支持的形态要明确写出来，避免用户误以为全平台通用。

5. **在 `tests/test_resolve.py` 补用例**，覆盖链接形态识别与 ID 提取（离线，不触网）。

6. **在 `references/notes.md` 记录实测结论**——尤其是那些反直觉的坑（比如快手必须带 authorId、抖音响应不能声明 `Accept-Encoding: br`）。

---

## 故障排查

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| `未从输入中找到链接` | 文案里没有 http 链接 | 确认给的是分享链接 |
| `不支持的平台` | 是西瓜/B 站等其它平台 | 本项目暂不支持 |
| 抖音 `未产生 detail 请求` | 作品已删除/私密，或抖音改版 | 换作品验证；持续失败说明需适配 |
| 抖音 `HTTP 403` | 签名失效或被风控 | 重新运行（每次都会重开浏览器取新签名） |
| 快手 `缺少快手作者 ID` | 链接没带作者信息 | 用 App「分享 → 复制链接」拿完整短链 |
| 快手 `该快手作品已失效` | 作品被删除或设为私密 | 换一条链接 |
| 快手 `页面未包含 __APOLLO_STATE__` | 临时风控 | 脚本会自动重试 3 次 |
| 产物没有声音 | 平台返回音视频分离（DASH）流 | 本项目只处理单文件 MP4，需合并后交付 |

判断某平台当前是否还能用：对该平台的一个作品跑 `--info`，能打印出标题与清晰度即为正常。

---

## 合规说明

本项目仅供学习与技术研究使用。请只下载你**有权保存**的内容：自己发布的、已获授权的、或属于合理引用的素材。不要用于二次分发、商用搬运，也不要去除作者署名。Cookie 与登录态属于账号凭证，不要外传。

各平台对下载行为有各自规定，使用者需自行承担相应责任。

---

## 相关链接

- 字节跳动系解析现状参考：[videodl 每日巡检面板](https://charlespikachu.github.io/videodl/)
- 上游项目（均因签名/结构变动未能直接使用，仅作参考）：[yt-dlp](https://github.com/yt-dlp/yt-dlp)、[f2](https://github.com/Johnserf-Seed/f2)、[videodl](https://github.com/CharlesPikachu/videodl)

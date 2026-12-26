# 实测笔记

记录本机（Windows / Python 3.12.10 / 2026-12-01）逐条验证过的结论，以及为什么这样实现。平台改版时，先改这里再改代码。

## 抖音：为什么必须借浏览器

抖音 web 接口 `https://www.douyin.com/aweme/v1/web/aweme/detail/` 需要一组签名与指纹参数：
`a_bogus`（请求签名）、`uifid`、`webid`、`fp`/`verifyFp`、`version_code=190500`、`version_name=19.5.0`、
`x-secsdk-web-signature`，外加配套 cookie（`UIFID_TEMP`、`s_v_web_id`、`ttwid`、`odin_tt` 等）。

实测结果：

- 手工构造请求 → `403 Blocked by ArgusSecurityPlugin Signature Not Found`。
- 把签名参数去掉只留业务参数 → 同样 403。
- 用浏览器加载页面让它自己发请求 → 200，`aweme_detail` 正常返回。

因此实现方式：用 Playwright 打开 `https://www.douyin.com/video/<aweme_id>`，监听
`aweme/v1/web/aweme/detail` 响应，拿到浏览器生成的完整 URL 与 cookie，再由普通 HTTP 请求重放取 JSON。

上游项目的现状（2026-12-01 实测）：

- **yt-dlp**：`yt_dlp/extractor/tiktok.py` 里的 `DouyinIE` 走 `aweme/v1/web/aweme/detail/`，
  源码里明确留着 `# TODO: Run verification challenge code to generate signature cookies`，
  签名未实现；且 `_VALID_URL` 只匹配 `douyin.com/video/<数字>`，不匹配 `v.douyin.com` 短链。
- **f2**：PyPI 0.0.1.7 与 GitHub master 版都实测 403。其 `f2/utils/abogus.py` 是纯 Python
  签名实现（依赖 gmssl，无需 JS 引擎），但请求参数里 `version_code=290100/version_name=29.1.0`
  已落后于现网的 190500/19.5.0，签名与参数不匹配。
- **videodl**：`DouyinVideoClient` 走 `iesdouyin.com/share/video/<id>` 的 `_ROUTER_DATA`，
  但实测该页面现在只返回 `loaderData['video_(id)/page']` 的骨架（`ua`/`isSpider`/`webId`/
  `query`/`renderInSSR`/`lastPath`），`videoInfoRes` 已不在 SSR 数据里（改为客户端拉取），
  故其官方巡检面板上该 client 状态为 fail。

### 签名的性质（实测）

- 签名与作品绑定：不同作品抓到 `a_bogus`、`fp`、`webid`、`uifid` 全部不同，不能跨作品复用。
- 时效较长：捕获后 240 秒重放仍然 200。因此每个作品开一次浏览器取签名即可，不必每步都开。

### 响应编码坑

重放请求时**不要设置 `Accept-Encoding`**（或用 `deflate`/`zstd`），服务端会直接返回明文 JSON。
若声明 `br`，服务端返回 brotli 压缩体，而 requests 不会自动解 brotli，会拿到乱码并报 JSON 解析失败。
脚本已在 `_replay` 中不设该头。

### 拿到的数据结构

`aweme_detail.video.bit_rate[]` 每项含 `gear_name`（如 `normal_1080_0`）、`bit_rate`、
`play_addr.url_list[]`。选最高码率即可得到 1080p 无水印直链。下载需带
`Referer: https://www.douyin.com/video/<id>`。

实测产物：`douyin_全世界除了我，应该没人买这些东西吧？_7315711007567924489.mp4`，
9,932,163 字节，MP4 box 含 `vide` + `soun` 两条轨道。

## 快手：必须带 authorId

快手作品页是 SSR 的，`window.__APOLLO_STATE__` 里直接带播放地址，**不需要 cookie、不需要浏览器**。

关键坑：**请求链接必须带 `authorId` 查询参数**。实测对比同一作品的两种链接：

| URL | 页面长度 | defaultClient 节点数 | 作品节点 |
| --- | --- | --- | --- |
| `.../short-video/3xwzr5dveyqc5fa?authorId=3xv7d3j7hqqpksi` | 89172 | 21 | 有 `VisionVideoDetailPhoto` |
| `.../short-video/3xwzr5dveyqc5fa`（无 authorId） | 74947 | 13 | 无 |

所以不要自己拼 `short-video/<id>`，必须用用户给的原始链接或展开后的完整链接。

### 短链展开

`v.kuaishou.com/xxx` 302 → `www.kuaishou.com/short-video/<id>?...`，
**再 302 会跳到 `kph1tf76.m.chenzhongtech.com`（CDN 域名）**。
跟到底会拿到非 HTML 内容、解析不出状态树。因此 `resolve.expand()` 只跟到出现
`/short-video/` 或 `/video/` 为止。

### UA 敏感性

桌面 Chrome UA 稳定返回带 `__APOLLO_STATE__` 的页面（实测 3/3）；
iPhone / Android UA 返回的是另一套页面（160KB，无该字段）。因此固定用桌面 UA。

### 拿到的数据结构

`defaultClient` 里的键形如 `VisionVideoDetailPhoto:3xwzr5dveyqc5fa`，
其 `photoUrl`（h264）与 `photoH265Url`（hevc）为单文件直链；
`videoResource.json` 下另有 h264/hevc 的 adaptationSet / representation，含多清晰度（720p/高清）。
优先选 HEVC（体积更小）。

实测产物：`kuaishou_#萌妹子_3xwzr5dveyqc5fa.mp4`，528,665 字节，含 `vide` + `soun`。

## 西瓜视频：暂不支持

- 桌面页 `www.ixigua.com/<id>` 对无 Cookie 请求返回 72914 字节的空壳 HTML
  （`<html><head></head><body></body><script>..._$jsvmprt...`），是字节同款 JS 字节码风控页。
- 移动页 `m.ixigua.com/video/<id>` 能拿到 `window._SSR_DATA`，其中
  `data.storeState.detail.videoData.result` 有标题、时长、封面、清晰度，
  但 `url` 字段是 AES 密文，且页面上没有对应的 key（key 只在客户端 JS 里）。
- 官方 XiguaApis 项目的做法是 AES-CBC 解密，key 取自 `ptk` 字段，而当前页面不再下发该字段。

结论：西瓜要落地需逆向客户端 JS 拿解密 key，成本高，本技能 v1 不覆盖。

## 其他平台的现状（同样实测）

- yt-dlp 的 extractor 清单里有 `DouyinIE`、`IxiguaIE`、`XiaoHongShuIE`，**没有快手 extractor**。
- videodl 官方每日巡检面板（`charlespikachu.github.io/videodl`）2026-11-30 数据：
  70 个 client 中 56 ok / 4 partial / 10 fail；快手 ok（4/4），
  抖音、西瓜、小红书均为 fail。面板数据可作为平台可用性的公开参考。

## 本机环境备注

- Python 3.12.10（`D:\dev-sofa\python\Python312`），**没有 ffmpeg、没有 aria2c**。
- 抖音与快手拿到的都是已合成的单文件 MP4，v1 不需要 ffmpeg。
  若平台改版返回 DASH 分轨，才需要引入合并能力。

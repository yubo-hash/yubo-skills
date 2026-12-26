# 环境准备

本技能只依赖三个 Python 包，外加 Playwright 的浏览器内核。

## 1. Python 依赖

```bash
pip install -r scripts/requirements.txt
```

或者用技能自带的虚拟环境（推荐，避免污染系统 Python）：

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r scripts/requirements.txt
```

## 2. 浏览器内核（抖音必需）

抖音的请求签名由页面自己生成，必须有真实浏览器跑一次页面来捕获。安装内核：

```bash
python -m playwright install chromium
```

国内网络下载 Chromium 可能很慢或失败。若 `playwright install chromium` 卡住，可先设置镜像：

```bash
set PLAYWRIGHT_DOWNLOAD_HOST=https://npmmirror.com/mirrors/playwright/
python -m playwright install chromium
```

## 3. 自检

```bash
python scripts/download.py --help
```

解析一个已知的抖音作品确认整条链路可用（会真的下载，可用 `--info` 只解析）：

```bash
python scripts/download.py "https://www.douyin.com/video/7315711007567924489" --info
```

输出 JSON 且 `ok: true` 说明环境就绪。

## 常见环境问题

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| `ModuleNotFoundError: playwright` | 没装依赖 | 装 requirements 或用 `.venv` |
| `playwright install` 提示浏览器缺失 | 只装了 pip 包 | 跑 `python -m playwright install chromium` |
| 抖音报「未产生 detail 请求」 | 作品已删除/私密，或页面改版 | 换作品验证；仍失败说明抖音改版需适配 |
| 抖音报 HTTP 403 | 签名过期或被风控 | 重新运行（脚本会重开浏览器取新签名） |

# 在本机运行视频下载工具

在终端打开能看到 `SKILL.md` 和 `scripts/` 的文件夹。如果拿到的是整个项目，先进入 `skills/video-downloader/`。建议使用 Python 3.12，下面的命令在技能目录里建一个独立环境。

## Windows · PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r scripts/requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe scripts/download.py --check
```

## macOS / Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r scripts/requirements.txt
.venv/bin/python -m playwright install chromium
.venv/bin/python scripts/download.py --check
```

之后在 [使用示例](../README.md#命令行用法) 中，把 `python` 换成上方最后一行的解释器路径。没有激活环境时，直接运行系统 Python 可能会提示缺少依赖。

## 只装自己需要的部分

如果只用一个平台，可以把上面的依赖安装步骤换成对应行。以下 `python` 也指同一个虚拟环境的解释器。

| 要用的平台 | 安装依赖 | 还需要做什么 |
| --- | --- | --- |
| B 站 | `python -m pip install requests imageio-ffmpeg` | 如果系统已安装 FFmpeg，或只查信息，只装 `requests` 即可 |
| 快手 | `python -m pip install requests json_repair` | 不需要浏览器内核 |
| 抖音 | `python -m pip install requests playwright` | 再运行 `python -m playwright install chromium` |

`--check` 会检查三个平台。只用 B 站时，其他两项缺组件不影响 B 站。检查结果只说明本机依赖情况，验证平台能否返回内容请使用 `--info`。

## 第一次试用

复制其中一条命令，查询一条公开素材的标题、时长和画质。看到 `"ok": true` 且 `"page": 23` 即完成本次解析，没有保存视频。

**Windows**

```powershell
.\.venv\Scripts\python.exe scripts/download.py BV1Ut4y1y7iW --page 23 --info --json
```

**macOS / Linux**

```bash
.venv/bin/python scripts/download.py BV1Ut4y1y7iW --page 23 --info --json
```

如果当前客户端没有本机文件或命令执行权限，可以在自己的终端按以上步骤操作。遇到错误请看 [常见问题](troubleshooting.md)。

# 安装与接入

[返回挂件说明](../README.md)　·　[排查问题](troubleshooting.md)

## 准备桌面环境

在解压后的技能目录运行检查。Windows 脚本优先找 `python`，然后是 `python3` 和 `py`。Bash 优先找 `python3`。请用同一个解释器安装 Pillow、运行挂件和自检。

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 -Check
```

```bash
bash scripts/install.sh --check
```

- 提示缺 Pillow 时运行 `python -m pip install --upgrade Pillow`。
- 提示缺 Tk 时，给当前 Python 安装 Tk 支持。Linux 还需要可用的图形桌面和中文字体。
- Windows 有多个 Python 时可以指定解释器。请把路径改成实际安装位置。

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 -Python "C:\path\to\python.exe"
```

## Codex

Windows 默认调用本机的 Codex CLI 注册本地插件。只需要 MCP 配置时，可以加 `-Targets mcp`。macOS 或 Linux 想注册插件时运行下面这行。

```bash
bash scripts/install.sh --codex
```

自动注册需要本机可以执行 `codex plugin`。如果当前终端找不到该命令，脚本会打印手动注册命令。注册成功后重启 Codex，在新会话里输入 `@行情挂件`。已经注册插件时不用再导入同名 MCP 服务。

## 其他助手

安装后查看 `~/.market-ticker/adapters/mcp.json`。它包含本机 Python 的绝对路径、启动参数、工作目录和环境变量。把 `mcpServers` 下的 `market-ticker` 条目合并进助手的本地 MCP 设置，保留原来的其他服务。

| 助手 | 同一份配置的分目录副本 |
| --- | --- |
| MiniMax Code | `adapters/minimax-code/mcp.json` |
| Z Code | `adapters/z-code/mcp.json` |
| WorkBuddy | `adapters/workbuddy/mcp.json` |
| 豆包 | `adapters/doubao/mcp.json` |
| Codex CLI | `adapters/codex-cli/mcp.json` |

这些是通用 stdio 配置片段。客户端如果只接受表单，照文件中的 `command`、`args`、`cwd` 和 `env` 分项填写。如果客户端只接收远程服务地址，这个本地配置无法直接使用。配置后可以用 `ticker_search` 搜索「伦敦金」，无需联网取价。

## 程序放在哪里

默认目录是 `~/.market-ticker`。可以在安装前设置 `MARKET_TICKER_HOME` 改到其他目录。下面的命令假设使用默认目录。列出的文件由程序在本机生成，不需要提交到 GitHub。

| 路径 | 内容 |
| --- | --- |
| `app/market_ticker/` | 挂件、行情引擎和 MCP 服务 |
| `adapters/` | 本机生成的 MCP 配置片段 |
| `settings.json` | 保存后的自选、位置、刷新间隔等偏好 |
| `daemon.json`、`overlay.json` | 后台服务和挂件的进程状态 |

## 检查网络

```bash
cd ~/.market-ticker/app
python -m market_ticker doctor
```

`doctor` 会访问各数据源，按类别汇总结果。它只能说明探测接口的状态。查具体标的时请以 `quotes` 返回的来源和错误为准。

| `proxy_mode` | 取数方式 |
| --- | --- |
| `auto` | 默认，按来源尝试系统代理和直连，优先使用之前走通的线路 |
| `system` | 使用系统网络配置 |
| `direct` | 直连 |
| `custom` | 使用 `proxy` 中指定的代理 |

如已配置自己的代理，可在挂件设置里填写地址。请勿把个人代理地址或带认证信息的配置发到公开页面。

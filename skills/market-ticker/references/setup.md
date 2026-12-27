# 环境准备

## Python 和 Pillow

安装脚本会自动找 `python` / `python3` / `py`，要求 3.8 及以上。找不到时手动指定：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install.ps1 -Python "C:\path\to\python.exe"
```

Pillow 只用来画卡片，缺了会明确报出来：

```powershell
python -m pip install pillow
```

## 加密货币通常需要代理

实测里 Binance、OKX、Bybit 直连基本不通，走系统代理才通。所以先让系统代理生效，再跑：

```powershell
python -m market_ticker doctor
```

逐类看结果。`doctor` 会写明每个源是走了代理还是直连。

线路策略有四种，写在 `~/.market-ticker/settings.json` 里：

| `proxy_mode` | 含义 |
| --- | --- |
| `auto` | 默认。每个源自己在系统代理和直连之间挑走得通的那条，并记住结果 |
| `system` | 只走系统代理 |
| `direct` | 只直连，不走代理 |
| `custom` | 只走 `proxy` 字段里写的地址 |

指定自己的代理：

```powershell
python -m market_ticker config proxy_mode custom
python -m market_ticker config proxy http://127.0.0.1:7890
```

## 装到别的 Agent

安装脚本会把配置片段写到 `~/.market-ticker/adapters/mcp.json`，同时在下面各放一份：

```
minimax-code/mcp.json
z-code/mcp.json
doubao/mcp.json
workbuddy/mcp.json
codex-cli/mcp.json
```

把对应那份内容粘进对应助手的 MCP 服务器设置即可。内容形如：

```json
{
  "mcpServers": {
    "market-ticker": {
      "type": "stdio",
      "command": "python",
      "args": ["-m", "market_ticker", "mcp"],
      "cwd": "~/.market-ticker/app",
      "env": {
        "PYTHONPATH": "~/.market-ticker/app",
        "PYTHONIOENCODING": "utf-8",
        "MARKET_TICKER_HOME": "~/.market-ticker"
      }
    }
  }
}
```

`command` 建议写绝对路径，避免助手进程的环境里没有 `python`。

## 装到别的目录

程序固定装在 `~/.market-ticker/app`，配置在 `~/.market-ticker`。想换位置可以设环境变量 `MARKET_TICKER_HOME`，指向另一个目录即可。

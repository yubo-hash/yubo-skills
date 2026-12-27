---
name: market-ticker
version: 1.0.1
display_name: 桌面行情挂件
display_name_en: MarketTickerWidget
description: "在桌面显示 ETH/USDT、BTC 等加密货币、A 股指数与个股、黄金白银和基金 ETF 的行情，可以自选要显示哪些标的。用户问币价、股价、金价、基金净值，或要求在桌面显示行情时使用。网络取不到某类资产时必须说明不支持，不要编造价格。"
description_zh: "桌面行情小挂件：加密货币、A 股、黄金白银、基金 ETF 一屏看完，可自选标的；网络不通会明说哪一类资产取不到。"
description_en: "A desktop widget showing quotes for crypto, A-shares, gold and fund ETFs, with a user-pickable watchlist. Reports clearly which asset classes the network cannot reach."
examples_zh:
- "用 market-ticker 查一下 ETH 现在多少钱，涨了还是跌了。"
- "把 ETH/USDT 和伦敦金加到我的行情挂件，其他的都去掉。"
- "我这网络能看加密货币行情吗？A 股和黄金呢？"
examples_en:
- "Use market-ticker to check the current ETH price and its change."
- "Put ETH/USDT and spot gold on my market ticker watchlist and drop the rest."
- "Can this machine reach crypto quotes, A-share quotes and gold quotes?"
author: "Yubo"
license: MIT
metadata:
  version: "1.0.1"
  display_name: "桌面行情挂件"
  display_description: "桌面显示币价、A 股、黄金、基金行情，可自选标的；网络不支持时明确说明。"
---

# 桌面行情挂件

用本地 MCP 工具查询行情、调整自选和控制桌面挂件。只查询时不改用户设置。

## 工具怎么选

| 用户想要什么 | 操作 |
| --- | --- |
| 查价或看自选 | `ticker_quotes` 或 `ticker_watchlist`。要绕过缓存时给前者传 `refresh: true`。 |
| 增删标的 | `ticker_search` 核对名称和代码，再用 `ticker_add` 或 `ticker_remove`。匹配不明确时先问。 |
| 只留 ETH 和伦敦金 | 先查现有自选，补齐 `crypto.eth.usdt` 和 `gold.hf.xau`，再移除其他项，最后复查。 |
| 找回、隐藏或调整挂件 | `ticker_overlay` 的 `status`、`show`、`hide`、`settings`。进程已退出时，说明需重新启动。 |
| 改合约或现货、置顶、点击穿透、配色和刷新间隔 | `ticker_settings`。想自己选择标的和位置时打开设置窗口。 |
| 检查当前网络 | 调用 `ticker_network`，需要重新探测时传 `probe: true`。用户只问某个标的时优先看具体取价结果。 |

## 报价规则

- 正常报价带上标的、计价单位、返回的涨跌幅和来源。涨跌幅缺失时说明未提供。区分永续合约、现货和稳定币美元参考价。场外基金只报已公布净值。
- 显示网络不支持时，说明哪些来源取不到以及失败原因。只有探测尚未完成时，先探测再答。数据解析失败单独报告。不要用缓存、估算或其他市场的价格填补缺失值。
- 切换代理、修改自选或启动进程前核对用户要求，避免误删和重复启动。不在对话里展示个人代理配置。

## 安装与自检

已接入 MCP 时直接使用工具。未安装时从完整下载包或仓库技能目录运行下列命令。安装会复制程序、生成配置并启动后台服务和挂件。Windows 默认尝试注册 Codex 插件，Bash 加 `--codex` 可注册。

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1
```

```bash
bash scripts/install.sh
```

只检查时分别加 `-Check` 或 `--check`。在技能目录运行 `python scripts/selfcheck.py` 查看本机依赖、进程和自选。执行 `python -m market_ticker` 系列命令前先进入 `~/.market-ticker/app`。详见[环境准备](references/setup.md)和[找回挂件](references/troubleshooting.md)。

---
name: market-ticker
version: 1.0.0
display_name: 桌面行情挂件
display_name_en: MarketTickerWidget
description: "在桌面显示 ETH/USDT、BTC 等加密货币、A 股指数与个股、黄金白银和基金 ETF 的实时行情，可以自选要显示哪些标的。用户问币价、股价、金价、基金净值，或要求在桌面显示行情时使用。网络取不到某类资产时必须说明不支持，不要编造价格。"
description_zh: "桌面行情小挂件：加密货币、A 股、黄金白银、基金 ETF 一屏看完，可自选标的；网络不通会明说哪一类资产取不到。"
description_en: "A desktop widget showing live prices for crypto, A-shares, gold and fund ETFs, with a user-pickable watchlist. Reports clearly which asset classes the network cannot reach."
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
  version: "1.0.0"
  display_name: "桌面行情挂件"
  display_description: "桌面显示币价、A 股、黄金、基金行情，可自选标的；网络不支持时明确说明。"
---

# 桌面行情挂件

一个本地 MCP 服务加一个桌面小挂件。数据全部在本机抓取，不上传任何东西。

## 什么时候用

| 用户在说什么 | 用哪个工具 |
| --- | --- |
| 「ETH 多少钱」「茅台多少」「金价涨了没」 | `ticker_quotes` |
| 「把 XX 加到挂件」「去掉 XX」 | `ticker_add` / `ticker_remove`（先用 `ticker_search` 确认唯一标的） |
| 「挂件不见了」「显示出来」「藏起来」 | `ticker_overlay` |
| 「我这网络能不能看加密货币 / A 股 / 黄金」 | `ticker_network` |
| 「改刷新间隔 / 配色 / 位置 / 置顶」 | `ticker_settings` |

## 执行

`SKILL_DIR` 代表本文件所在目录。

1. 还没装过，或用户要重装时，先跑安装脚本。它会把程序复制到 `~/.market-ticker/app`、在 Codex 里注册插件、给别的 Agent 生成 MCP 配置片段，并拉起后台服务和挂件。

   ```powershell
   powershell -ExecutionPolicy Bypass -File "SKILL_DIR/scripts/install.ps1"
   ```

   ```bash
   bash "SKILL_DIR/scripts/install.sh"
   ```

   只做检查不改任何东西时用 `-Check`（PowerShell）或 `--check`（Bash）。依赖缺了看 [环境准备](references/setup.md)。

2. 查行情直接用 `ticker_quotes`，要最新数据就带 `refresh: true`。逐条看返回里的 `status`：
   - `ok`：正常报数，附上价格、涨跌幅和实际用的数据源。
   - `unsupported`：**当前网络不支持这类资产**。照实说明，并把工具给出的原因（哪个源不通）转述给用户，再给出建议（开代理、换网络、换数据源）。不要自己编价格，也不要拿旧缓存或估算冒充实时价。
   - `error`：数据源报错了。说明是「数据源异常」而不是「网络不支持」，附上错误信息。
3. 涨跌幅直接用返回里的 `change_pct`，不要自己拿两个时间点的价格去算。
4. 挂件本身的开关和设置用 `ticker_overlay` 和 `ticker_settings`；要让用户自己点着改，用 `ticker_overlay` 的 `settings` 动作弹图形设置窗口。

## 怎么判断成功

- 装完能跑通自检：`python "SKILL_DIR/scripts/selfcheck.py"`。它会报告依赖、后台服务和挂件进程的状态，不联网也不会改配置。
- 挂件出现在桌面右下角，右键能看到「立即刷新 / 设置… / 隐藏挂件 / 退出挂件」。
- 用户说「看不见挂件」时，先 `ticker_overlay` 查 `overlay_visible`，再确认是不是被别的置顶窗口盖住了；必要时让用户拖动一下，位置会记住。

## 先问用户再做

- 安装、改 `~/.codex/config.toml`、启动后台进程之前，先说一声要做什么。
- 换代理、删自选、退出挂件进程之前确认。
- 报数字时必须带上数据源，并区分实时价和 T+1 净值。

## 边界

- 加密货币默认报 **U 本位永续合约**价格（`market_type: perp`），用户要现货就改成 `spot`。
- A 股、场内 ETF 是实时价；场外基金是 **T+1 官方净值**，不是盘中估值，别说成实时。
- 桌面小挂件只在 Windows 上做了原生实现（真透明、圆角、投影、点击穿透）；macOS 和 Linux 用 Tk 版本，观感略有差别。

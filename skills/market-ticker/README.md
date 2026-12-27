# 桌面行情挂件

工作时把行情贴在桌面，想随时看到就切到置顶。可以只留 ETH/USDT 和伦敦金，也能在设置里选 A 股、指数、ETF 或场外基金。

<img src="assets/preview.png" alt="深色挂件显示 ETH/USDT 和伦敦金两行示例行情" width="620">

*配图由挂件绘制，价格和涨跌幅仅作示例。*

[安装](#安装)　·　[改自选](#改自选)　·　[找回挂件](#找回挂件)　·　[数据来源](#数据来源)　·　[故障排查](references/troubleshooting.md)

## 安装

准备 Python 3.8 或更高版本、Tk 和 Pillow。解压下载包，在能看到 `SKILL.md` 和 `scripts` 的目录打开终端。只想先检查环境，给安装命令加 `-Check` 或 `--check`。

**Windows PowerShell**

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1
```

**macOS / Linux**

```bash
bash scripts/install.sh
```

安装脚本把程序放在 `~/.market-ticker/app`，生成 MCP 配置，随后启动后台服务和挂件。Windows 使用原生窗口，macOS 和 Linux 使用 Tk，需要图形桌面。只安装文件、不启动程序可以加 `-NoLaunch` 或 `--no-launch`。

| 你用的助手 | 怎么接入 |
| --- | --- |
| Codex | Windows 脚本默认尝试注册。Bash 加 `--codex`。看到“已注册插件”后重启 Codex，输入 `@行情挂件`。若提示未自动注册，请按提示安装或使用 MCP 配置。 |
| MiniMax Code、Z Code、WorkBuddy、豆包等 | 在支持本地 stdio MCP 的版本中导入 `~/.market-ticker/adapters/mcp.json` 里的服务条目。各客户端入口和支持情况见[接入说明](references/setup.md)。 |

在刚才的解压目录运行自检。它只查本机依赖、进程和自选，不向行情网站发请求。系统使用 `python3` 时，把下文的 `python` 换成 `python3`。

```bash
python scripts/selfcheck.py
```

## 改自选

右键挂件，点 **设置**。搜索名称或代码，点一下选中，再点取消。切换搜索词会保留已选项，最后点 **保存**。也可以把下面任意一句发给已接入的助手。

```text
用 market-ticker 把自选改成 ETH/USDT 和伦敦金，其他的都去掉。
查一下 ETH/USDT 永续合约的价格、涨跌幅和来源。
检查这台电脑能否访问加密货币、A 股和黄金的数据源。
```

| 你想要的效果 | 操作 |
| --- | --- |
| 不挡工作窗口 | 选 **贴桌面**。默认在右下角，普通窗口会盖住它。 |
| 一直看得见 | 选 **置顶**。Windows 可以同时打开 **点击穿透**，鼠标直接点到下层窗口。 |
| 移到别处 | 关闭点击穿透，拖动挂件，或在设置里选一个角。 |
| 临时收起 | 右键选 **隐藏挂件**。选 **退出挂件** 会结束挂件进程。 |

## 找回挂件

**只是隐藏了**，直接对助手说「显示行情挂件」。**开了点击穿透**，说「打开行情挂件设置」就能改回去。

也可以用终端。先进入安装目录，之后再运行 `python -m market_ticker` 开头的命令。

```bash
cd ~/.market-ticker/app
python -m market_ticker overlay show
```

| 自检结果或需求 | 在安装目录的 `app` 下运行 |
| --- | --- |
| 挂件进程已退出 | `python -m market_ticker overlay` |
| 后台服务未运行 | `python -m market_ticker daemon` |
| 打开设置 | `python -m market_ticker settings` |
| 临时置顶，便于找到 | `python -m market_ticker config overlay_mode topmost` |
| 查询 ETH 和伦敦金 | `python -m market_ticker quotes ETH 伦敦金` |
| 检查网络 | `python -m market_ticker doctor` |

直接运行 `daemon` 和 `overlay` 会占用当前终端。也可以回到解压目录重跑安装脚本，它会检查并启动缺少的进程，保留已有设置。

## 数据来源

| 查询内容 | 程序按顺序尝试的来源 |
| --- | --- |
| ETH/USDT 等交易对 | Binance → OKX → Bybit。默认 U 本位永续合约，可以切换现货。 |
| 单独查询 USDT 等稳定币 | CoinGecko 的美元参考价 |
| 伦敦金、伦敦银等 | 新浪财经 → 腾讯财经 |
| A 股、指数、场内 ETF | 腾讯财经 → 新浪财经 → 东方财富 |
| 场外基金 | 天天基金的基金资料和历史净值接口，按已公布的净值日期查看 |

挂件默认每 30 秒刷新。卡片时间是本机取数时间，行情可能延迟，休市期间可能显示最近一次报价。网络取不到某个标的时，该行显示「网络不支持」。要看具体失败的来源，请让助手查询该标的。

[依赖和代理设置](references/setup.md)　·　[常见问题](references/troubleshooting.md)　·　[验证记录](references/notes.md)　·　MIT 许可

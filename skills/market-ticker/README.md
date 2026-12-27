# 桌面行情挂件

在桌面上放一个小挂件，显示 **ETH/USDT 等加密货币、A 股指数与个股、黄金白银、基金 ETF** 的实时行情。
能自己勾选要显示哪些标的；**某一类资产的网络取不到时，会直接写「当前网络不支持」并说明是哪个数据源不通**，不会编一个数字糊弄你。

- 数据全部在本机抓取，不上传任何东西。
- 依赖只有 Python 和 Pillow，不装别的东西。
- 桌面小挂件在 Windows 上是原生分层窗口：真透明、圆角、柔和投影，可点穿透，不抢焦点。

## 一分钟装上

**Windows**

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install.ps1
```

**macOS / Linux**

```bash
bash scripts/install.sh
```

脚本做四件事：

1. 把程序复制到 `~/.market-ticker/app`（自包含，不依赖这个仓库还在不在）。
2. 在 Codex 里注册成插件，重启 Codex 后就能用 `@行情挂件`。
3. 给 MiniMax Code、z code、豆包等生成 MCP 配置片段：`~/.market-ticker/adapters/mcp.json`。
4. 拉起后台服务和桌面挂件。

装完看一眼有没有装好：

```powershell
python scripts\selfcheck.py
```

这条命令离线跑，不改任何配置，会报告 Python 版本、Pillow、后台服务、挂件进程和当前自选列表。

**想先看看会装成什么样**，加 `-Check`（PowerShell）或 `--check`（Bash），它只检查不改动。

## 装完怎么用

挂件在桌面右下角，右键有四个菜单项：

| 菜单 | 作用 |
| --- | --- |
| 立即刷新 | 马上拉一次行情 |
| 设置… | 弹图形设置窗口：勾选标的、刷新间隔、配色、位置、置顶、点击穿透、不透明度 |
| 隐藏挂件 | 藏起来，进程还在 |
| 退出挂件 | 关掉挂件进程 |

拖动挂件可以换位置，位置会被记住。

### 藏起来之后怎么找回来

```powershell
python -m market_ticker overlay show    # 显示
python -m market_ticker overlay hide    # 隐藏
python -m market_ticker overlay         # 重新启动一个挂件进程
```

也可以直接跟助手说「显示行情挂件」「把 ETH 加到挂件」。

## 给助手的话术

**先查价**

```text
用 market-ticker 查一下 ETH/USDT 现在多少钱，涨了还是跌了。
```

预期：给出价格、涨跌幅和实际用的数据源；网络不通时会说明是哪个源不通。

**换成我要的标的**

```text
用 market-ticker 把自选改成 ETH/USDT 和伦敦金，其他的都去掉。
```

预期：自选只剩这两项，桌面挂件随之变成两行。

**问这台机器能看什么**

```text
用 market-ticker 检查一下这台电脑的网络现在能不能看加密货币、A 股和黄金。
```

预期：逐类给出「可用 / 被拦截 / 不支持」和原因。

## 命令行

```powershell
python -m market_ticker doctor                 # 自检各数据源通不通、走的哪条线路
python -m market_ticker quotes ETH 茅台 上证指数  # 在终端看行情
python -m market_ticker catalog 黄金            # 搜可添加的标的
python -m market_ticker config                  # 看全部设置
python -m market_ticker config overlay_mode topmost   # 改成置顶
python -m market_ticker daemon                  # 后台服务（127.0.0.1:8756）
python -m market_ticker overlay                 # 桌面挂件
python -m market_ticker settings                # 单独打开图形设置窗口
```

## 依赖

| 依赖 | 版本 | 说明 |
| --- | --- | --- |
| Python | 3.8+ | 安装脚本会自动找 `python` / `python3` / `py` |
| Pillow | 任意版本 | 只用来画卡片，`pip install pillow` |

桌面小挂件只在 Windows 上有原生实现；macOS 和 Linux 会用 Tk 版本显示，透明靠色键，观感略有差别。

需要代理才能访问的行情源，见 [环境准备](references/setup.md)。取不到数据时怎么排查，见 [常见问题](references/troubleshooting.md)。

## 数据从哪来

| 类别 | 数据源（按顺序尝试） |
| --- | --- |
| 加密货币 | Binance → OKX → Bybit → CoinGecko |
| A 股指数与个股、场内 ETF | 腾讯 → 新浪 → 东方财富 |
| 黄金白银、外汇 | 伦敦金银业协会（现货价） |

同一类资产里某个源失败会自动换下一个；全都失败才会显示「当前网络不支持」。
线路策略 `proxy_mode`：`auto`（默认，每个源自己在系统代理和直连之间挑走得通的那条）、`system`、`direct`、`custom`。

## 更多

- [环境准备](references/setup.md)：代理、Python 路径、换数据源
- [常见问题](references/troubleshooting.md)：挂件看不见、点击穿透、高分屏、网络不支持
- [实测记录](references/notes.md)：各数据源在不同网络下的实际表现

MIT 许可。

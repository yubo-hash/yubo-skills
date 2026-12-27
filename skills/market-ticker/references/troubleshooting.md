# 挂件常见问题

[返回挂件说明](../README.md)　·　[安装与接入](setup.md)

## 挂件看不见

先在解压后的技能目录运行 `python scripts/selfcheck.py`，看后台服务、挂件进程和可见开关。下面的命令都需要先进入已安装的程序目录。

```bash
cd ~/.market-ticker/app
```

| 看到什么 | 怎么恢复 |
| --- | --- |
| 进程在跑，开关为 `false` | 对助手说「显示行情挂件」，或运行 `python -m market_ticker overlay show`。 |
| 进程在跑，开关为 `true` | 先显示桌面。贴桌面模式会被工作窗口遮住。想置顶就运行 `python -m market_ticker config overlay_mode topmost`。 |
| 换过显示器，位置不对 | 运行 `python -m market_ticker settings`，把位置选回右下角并保存。 |
| 挂件进程没在跑 | 如果开关为关，先打开，再运行 `python -m market_ticker overlay`。 |
| 后台服务没在跑 | 回到解压目录，重新运行[安装脚本](../README.md#安装)，或在单独终端运行 `python -m market_ticker daemon`。 |

## 能看见，但是点不动

Windows 的点击穿透会让右键菜单也收不到点击。让助手「打开行情挂件设置」，取消 **置顶时点击穿透**。也可以在程序目录运行下面这行。

```bash
python -m market_ticker config click_through false
```

## 价格不更新

先看卡片右上角的取数时间。默认刷新间隔是 30 秒，右键 **立即刷新** 可跳过行情缓存。遇到休市或场外基金净值尚未公布，即使刷新，价格也可能不变。

```bash
python -m market_ticker quotes ETH 伦敦金
```

- **网络不支持**　查看报错里的来源和原因，按[网络检查](setup.md#检查网络)核对。合约接口不可用时，挂件不会把现货或美元参考价填到合约那一行。
- **获取失败**　可能是数据源没有返回标的，或返回格式发生变化。先用 `python -m market_ticker catalog 黄金` 核对代码。
- **未连接**　请检查本机后台服务。安装脚本启动失败时，可以在本机查看 `daemon.log` 或 `overlay.log`。

## 更新后还在用老版本

更新文件不会强行结束正在运行的进程。关闭旧挂件和后台服务后重新运行安装脚本，或重启电脑后再运行脚本，并重启助手。重装会保留自选和位置，不需要额外的 `-Force` 参数。

## 移除

在助手里移除行情挂件插件或对应的 MCP 服务，退出挂件并停止后台服务。默认安装目录 `~/.market-ticker` 包含个人自选和设置，需要保留时先备份。请勿删除其他插件共用的目录或整份助手配置。

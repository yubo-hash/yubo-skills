# 常见问题

## 挂件看不见

按这个顺序查：

1. **状态对不对**：`python -m market_ticker overlay` 起的进程还在吗？

   ```powershell
   python -m market_ticker config overlay_visible
   ```

   是 `false` 就跑 `python -m market_ticker overlay show`。
2. **是不是贴在桌面底层了**。默认 `overlay_mode` 是 `desktop`（贴桌面、不置顶），普通窗口一盖就看不见。想一直悬浮着：

   ```powershell
   python -m market_ticker config overlay_mode topmost
   ```

3. **是不是被别的置顶窗口盖住了**。聊天软件的小窗、输入法状态栏都可能是置顶的。挂件每 3 秒会把自己抬回最前，但还是可能被后创建的置顶窗口压住，拖到别处更稳妥。
4. **拖到屏幕外了**。位置会记住，窗口不会跑出屏幕；如果还是看不到，把 `position` 改回默认：

   ```powershell
   python -m market_ticker config position '{"anchor":"bottom-right","dx":-28,"dy":-28}'
   ```

## 右键菜单点不动

开了「置顶时点击穿透」之后，挂件不接鼠标事件，右键菜单自然点不到。两个办法：

- 让助手执行 `ticker_settings` 把 `click_through` 改成 `false`。
- 命令行改：

  ```powershell
  python -m market_ticker config click_through false
  ```

## 高分屏上字太大或太小

Windows 上进程是 DPI 感知的，界面按屏幕缩放比例走。200% 缩放下卡片大约 518×422 物理像素。

macOS 和 Linux 用 Tk 版本，缩放由系统决定，观感和 Windows 略有差别。

## 某一类资产显示「当前网络不支持」

这不是程序坏了，是这一类资产的数据源在这台机器上真的取不到。挂件底部会列出每个源的失败原因。

先跑 `python -m market_ticker doctor` 看具体哪个源不通、走的哪条线路，再按 [环境准备](setup.md) 里的办法处理。

## 数字不更新

挂件按 `refresh_seconds` 刷新，默认 45 秒。想更快：

```powershell
python -m market_ticker config refresh_seconds 15
```

后台服务不在时挂件会显示「未连接」：

```powershell
python -m market_ticker daemon
```

## 想彻底重装

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install.ps1 -Force
```

程序和配置都在 `~/.market-ticker` 下，重装不会删掉你的自选列表和位置。

## 想清干净

删掉这两个位置，再重跑安装脚本即可：

- `~/.market-ticker/app`
- `~/.codex/plugins/local-marketplace/plugins/market-ticker`

`~/.codex/config.toml` 里注册的那段 marketplace 配置需要手动删。

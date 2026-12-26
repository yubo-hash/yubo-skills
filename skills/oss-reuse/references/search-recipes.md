# 检索配方

## 一、中文转英文（最大的隐形障碍）

用户搜「客户管理」搜不到任何东西。搜之前先做一次翻译。

| 用户说的 | 搜这些 | 也可以搜 |
| --- | --- | --- |
| 客户管理 | `crm`、`customer management` | `client management`、`contact management` |
| 订单 | `order`、`order management` | `ecommerce`、`purchase order` |
| 报修 / 维修 / 派工 | `maintenance`、`ticket system`、`helpdesk`、`repair` | `work order`、`field service` |
| 考勤 | `attendance`、`timesheet` | `shift scheduling`、`leave management` |
| 进销存 / 库存 | `inventory`、`stock management`、`warehouse` | `erp`、`pos` |
| 聊天 / 客服 | `live chat`、`support` | `helpdesk`、`chat widget` |
| 会员 / 积分 | `membership`、`loyalty`、`points system` | `subscription` |
| 报表 / 数据看板 | `dashboard`、`admin panel`、`analytics` | `bi`、`charts`、`reporting` |
| 权限 / 角色 | `rbac`、`role based access control` | `permission`、`authorization` |
| 预约 | `booking`、`appointment`、`scheduling` | `calendar`、`reservation` |
| 工单 / 审批 | `workflow`、`approval` | `ticket`、`task management` |
| 文件上传 | `file upload`、`storage` | `s3`、`uploader` |
| 消息推送 | `notification`、`push` | `websocket`、`realtime` |
| 知识库 / 问答 | `knowledge base`、`rag`、`chatbot` | `faq`、`docs site` |
| 记账 / 发票 | `invoice`、`billing` | `accounting`、`payment` |
| 二维码 | `qrcode`、`qr code` | `barcode` |
| 地图定位 | `map`、`geolocation` | `gis`、`location` |

**通用套路**：中文业务名词 → 英文 → 加 `open source` / `self-hosted` / `template` / `alternative` / `dashboard`。

## 二、GitHub 搜索语法

直接用，不要让用户去搜。

```
topic:crm language:typescript stars:>500 pushed:>2025-01-01 license:mit
```

| 过滤器 | 作用 |
| --- | --- |
| `topic:<名>` | 按主题标签，GitHub 搜索最准的入口 |
| `language:<名>` | 按语言 |
| `stars:>N` | 人气门槛 |
| `pushed:>2025-01-01` | **最近有没有更新**，判断是否停更最有效的过滤器 |
| `license:mit` | 直接筛许可证 |
| `archived:false` | 排除归档项目 |
| `fork:false` | 排除 fork，只看原创 |
| `good-first-issues:>0` | 适合想参与贡献的项目 |

**关键词前缀**：

| 前缀 | 意思 |
| --- | --- |
| `awesome-` / `awesome` | 精心整理的清单，找方向 |
| `-starter` / `-template` | 起步模板 |
| `-boilerplate` | 项目骨架 |
| `example` / `demo` | 示例 |
| `self-hosted` | 可自己部署的服务 |
| `admin` / `dashboard` | 后台管理系统 |

## 三、不只是 GitHub

| 站点 | 用途 | 怎么用 |
| --- | --- | --- |
| **GitHub Trending** | 发现同类项目 | 按语言和周期看 |
| **Awesome 清单** | 找方向 | 搜 `awesome-<主题>` |
| **官方文档 Examples** | 框架自带的例子，最稳 | 文档站的 Examples / Templates 页 |
| **npm / PyPI / Maven** | 找零件级依赖 | 搜包名 |
| **OpenAlternative** | 找「某商业软件的开源替代」 | 输入商业软件名 |
| **shadcn/ui、模板市场** | 前端组件和整页模板 | 看示例代码 |
| **Gitee 优秀项目** | 中文项目多，国内访问快 | 搜中文业务词 |
| **GitHub Trending 榜单里的 self-hosted** | 找能直接部署的服务 | 搜 `awesome-selfhosted` |
| **产品的「Self-hosting」页** | 云服务都有开源版 | 直接搜 `<产品名> self-hosted` |

## 四、成品级检索的做法

1. 用**业务英文词**搜：`crm self-hosted`、`inventory management open source`
2. 再搜一次带 `alternative`：`Jira alternative open source`
3. 去 **OpenAlternative** 搜对应的商业产品名
4. 搜 `awesome-selfhosted`、`awesome-open-source` 这类清单里有没有

**判断是不是「成品级」**：README 里有完整的界面截图、有安装部署说明、有用户手册——通常说明它是能用的完整产品，而不是一个库。

## 五、零件级检索的做法

1. 搜功能英文词 + `library` / `npm` / `pypi`
2. 在 npm 上看**周下载量**和**最近发布**（比 star 更实在）
3. 看官方文档有没有中文
4. 看 issue 里有没有大量「装不上」的抱怨

**优先选**：官方维护 > 知名组织维护 > 社区活跃 > 个人项目。

## 六、做法级检索的做法

搜 `awesome-<主题>`、`best practices <技术>`、`<技术> example project`、`<技术> production ready`。

**关键纪律**：这一档只**看设计和做法，不抄代码**。抄了就要处理许可证和升级问题。

## 七、停止条件

- **最多两轮检索。** 第一轮换关键词再来一轮，还不行就停。
- 找到 3 个够用的候选就停，不要凑更多。
- 明确说「没有现成的」比硬凑一个差的项目强。

## 八、真实存在的验证

写方案之前，**必须实际打开仓库 URL** 确认能访问，并把链接给用户。

如果搜索结果里出现你不太确定的仓库名：

- 先打开 https://github.com/<owner>/<repo> 确认
- 打开不了就**删掉这一条**，不要写进方案
- 绝不编造仓库名、star 数、许可证或最后更新时间

用户点开一个 404 的链接，比你没推荐任何东西更伤。
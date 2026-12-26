# 开源许可初筛

颜色是本技能对引入风险的提示。先查计划使用的**具体版本和具体文件**，别把颜色当作授权或法律结论。

| 档位 | 典型情况 | 怎么处理 |
| --- | --- | --- |
| 🟢 优先候选 | MIT、Apache-2.0、BSD-2-Clause、BSD-3-Clause、ISC | 阅读原文，按要求保留许可、版权和免责声明。Apache-2.0 还要核对修改标记和 NOTICE 等要求 |
| 🟡 先核对用法 | LGPL、MPL-2.0、复合或不熟悉的许可 | 说明是否修改、如何链接、分发哪些文件。逐条核对义务，别只看其中一个标识 |
| 🟠 暂缓闭源分发 | GPL | 分清内部使用、独立运行和作为产品组成部分交付。闭源交付前核对适用范围及提供对应源码的要求 |
| 🔴 暂停直接引入 | AGPL、缺少明确许可或许可范围不明 | 修改 AGPL 程序后向用户提供网络交互时，需核对向这些用户提供对应源码的要求。授权不明时只参考思路，不能复制实现 |

## 核对顺序

1. 看对应标签下的 `LICENSE`、`COPYING`、`NOTICE` 和相关文件头。留意代码、商标、示例数据、字体和图片的授权可能不同。
2. 对照包信息、仓库声明和实际引入方式。没有识别到 SPDX 标识不代表作者没有提供许可证。声明相互冲突时先暂停。
3. 列出要保留的文件、修改记录及可能需要提供的源码。用户说「同意风险」不能代替作者授权。出售、白标、闭源交付或多种许可混用有疑问时请专业人士复核。
4. 在 `THIRD_PARTY.md` 记录版本、链接、用途和待确认事项。仅查资料时直接在答复中说明，无需创建文件。

## 核对原文

[MIT](https://opensource.org/license/mit) · [Apache-2.0 第 4 节](https://www.apache.org/licenses/LICENSE-2.0) · [GPLv3](https://www.gnu.org/licenses/gpl-3.0.html) · [AGPLv3 第 13 节](https://www.gnu.org/licenses/agpl-3.0.html) · [GitHub 仓库许可说明](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository)

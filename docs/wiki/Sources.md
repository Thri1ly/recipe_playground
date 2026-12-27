# 数据来源、署名与使用限制

[指南首页](Home.md) · [发布副本说明](../../DISTRIBUTION.md) · [P3 审校记录](../../README-P3.md)

## 每道菜从哪里来

| 资料 | 采用方式 | 核查入口 |
| --- | --- | --- |
| Anduin2017/HowToCook 贡献者 | 先锁定 24 篇，再增 30 篇。另有 106 篇进入补充语料 | [固定提交](https://github.com/Anduin2017/HowToCook/tree/060a7433067336951686c23c9c9c0cf0bc87a32b) · [上游 The Unlicense](../../data/LICENSE.HowToCook) · [54 篇清单](../../v12/lock/sample.json) |
| xiongwilee/recipes 贡献者 | 2 篇，按指定小节核对事实、重写摘要。该版本未见独立许可 | [固定 README](https://github.com/xiongwilee/recipes/blob/5e881f9d3b4cc61498e5869dfe4bc647c8082e5c/README.md) |
| Maggie Zhu · Omnivore’s Cookbook | 6 张公开食谱卡的结构化事实，保留作者、日期和来源。未取得整篇文章再许可 | [选入页与字段说明](../../corpus/SOURCES.md) |

后两项与 HowToCook 的 106 篇合为增补 114 篇。可查[逐篇索引](../../corpus/index.csv)、[原文锚点](../../corpus/anchors.csv)与[来源指纹](../../corpus/sources.json)。同一菜品的不同做法分别计篇。网页内容可能变化，指纹不符时先复核，不直接覆盖旧记录。

[家常卷](../../corpus/family/SOURCES.md)另有 232 篇，来自香港衞生署及各供稿方 30 篇、Omnivore’s Cookbook 48 篇、味の素 146 篇和福井県 8 篇。原页标注中餐 45 篇、中式风格 140 篇，口径见[逐条分组](../../corpus/family/source_review.csv)。逐菜查[来源和操作摘要](../../corpus/family/index.csv)、[投料定位](../../corpus/family/anchors.csv)和[材料对齐](../../corpus/family/bindings.csv)。福井県资料依 CC BY 4.0 译写，其余限事实记录与独立编写的中文操作。原站文章和照片未随库授权。

**图片**　家常卷 232 篇使用通用插画占位。21 张上游图按固定 HowToCook 提交的原文引用选取并转为 WebP，见[一期记录](../../v13/ACCEPTANCE.md)。另 147 张为离线 AI 示意图，含原库 33 张和新增 114 张。[逐图清单](../../corpus/previews/index.csv)可查提示词与文件。不能据图推定实际用量、成分或烹调结果。

## 食材名称、营养与厨房知识

- [食材目录署名](../../pantry/README.md)和[来源清单](../../pantry/sources.json)记录了台湾卫生福利部食品药物管理署食品营养成分资料集（政府資料開放授權條款第 1 版）、美国农业部农业研究局 FoodData Central（CC0）、Public Health England 的 CoFID 2021（Open Government Licence v3.0）、FoodOn contributors（CC BY 4.0）和 Wikipedia contributors（相关改编按 CC BY-SA 4.0）。中译、分类、别名筛选由项目整理，具体署名及修订号请保留原清单。
- 营养使用 USDA FoodData Central 的 SR Legacy 2018-04。查[原样本依据](../../v12/sources.tsv)、[增补食品表](../../v14/foods.csv)和[早期逐谱覆盖](../../v14/final/coverage.csv)。代理食品与份量区间仅用于估算，已知小计不能当作一餐完整营养或个体膳食建议。
- [风味依据](../../v14/SOURCES.md)区分来源做法与本地试配建议。[备菜来源](../../v14/prep/sources.tsv)、[技巧卡](../../v14/prep/cards.tsv)和[安全台账](../../v14/prep/safety.tsv)记录适用范围。规则覆盖有限，无法替代商品标签、实际状态检查和专业判断。

## 发布和复用

原研究保留用户指定的 AI 审校者 g 的[元数据披露](../../review/g/review_meta.json)和[后续意见](../../review/g_v1.2/phase_b_review.md)。AI 对照与独立真人审校分列，不能把工程测试通过写成真人金标已冻结。

各来源保留自己的条件。HowToCook 的许可范围不能外推到所有代码、网页、第三方材料或配图。本版未另设全仓统一许可证。再发布前逐项核对上游条件、署名和使用范围。工具另见 [ROBOT 许可](../../lean/LICENSE.ROBOT)及所装依赖各自的许可。

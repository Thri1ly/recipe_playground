# 基于 HowToCook 语料的食谱领域本体构建执行计划书

**v1.1 ｜ 2026-12-25 ｜ 执行定稿**

> 本版可独立执行，替代 v1.0 的执行与验收条款。适用对象为本体工程师、自动化编程代理与独立审校人。文中的示例、覆盖目标和预期结果均为设计要求，实际数据以锁定版本的原文和运行报告为准。

## 0. 目标与执行约定

从 HowToCook 四类目录各选 6 篇中文食谱，共 24 篇。以六组能力问题（CQ）驱动术语捕获、OWL 2 DL 核心模型（TBox）、实例（ABox）、SHACL 数据校验、推理与 SPARQL 查询。最终交付可重建的本体，以及每个答案如何追溯到原文的证据。

先用其中 4 篇验证完整流程，再将同一流程应用于全部 24 篇。试建样本包含在总数内。结果只说明本语料与本版规则下的表现。过敏原筛查仅反映有证据的配料信息，不能据此保证实际成品安全。

### 0.1 本次修订的执行要点

| 决策 | 实施位置 | 验收证据 |
|---|---|---|
| 来源、成分、角色分开表示，蛋奶素与纯素分开推理 | 第 3、4、6 节 | 蛋、菌菇、复合配料及未知来源对照例 |
| 保留原始用量，显式记录估算与缺失 | 第 4、7 节 | 每条用量的原文位置、类型和单位 |
| 区分文本顺序与必要依赖，区分主热设备和辅助工具 | 第 2、4 节 | 并行分支、长环和设备替代方案测试 |
| 增设阶段 3.5，先验证格式转换和推理结果 | 第 5、6 节 | 四篇试建报告、推理前后差异 |
| 六组查询对照独立标准答案，允许有依据的空集 | 第 2、8 节 | 漏报、多报、未知及重复行清单 |

### 0.2 责任与方法

- **执行人员或代理**负责可复现抽样、编写脚本、建立模型、生成证据索引并运行检查。严禁用预期答案回填实例或在查询里硬编码菜名列表。
- **独立审校人**根据原文和预先约定的规则核对标准答案。可以使用带证据的标注草稿，不能从待测图谱、抽取 JSON 或推理结果反推标准答案。无人审校时继续工程检查，最终状态按第 8 节处理。
- **方法依据**沿用 Gruber（1993）的概念定义与形式化约束、Uschold 与 Gruninger（1996）的范围界定及捕获和编码分离、Noy 与 McGuinness（2001）的迭代建模与实例检验。下文的数量阈值、饮食口径和测试规则均为项目约定。
- **变更管理**每阶段保存输入版本、产物和检查结果。失败先定位到语料、抽取、建模、查询、环境或标注，再修改对应层。禁止以调整答案、删样或补造事实消除失败。

### 0.3 目录与运行入口

```text
recipe-ontology/
  PLAN.md                         本计划书
  README.md                       环境、重建操作、状态说明
  requirements.txt                锁定验证过的 Python 依赖版本
  data/
    raw/HowToCook/                原始仓库，加入 .gitignore
    selected_recipes/             保留相对路径的 24 篇副本
    corpus_manifest.json          版本、样本、试建标记与选择理由
    extracted_recipes.json        可追溯的结构化记录
  docs/
    01_scope_and_cqs.md
    02_term_extraction_raw.csv
    03_glossary_semi_informal.md
    04_disambiguation_and_decisions.md
    05_modeling_spec_and_naming.md
    06_iteration_log.md
  ontology/
    recipe_core.ttl               核心术语与公理
    recipe_nutrition_psv.ttl      独立营养扩展
    catalog-v001.xml              核心本体 IRI 到本地文件的导入映射
    recipe_shapes.shacl.ttl       完整性及跨节点约束
    recipe_instances.ttl          事实、证据及有条件的闭合断言
    recipe_full.ttl               核心与实例合并，推理前
    recipe_inferred.ttl           通过一致性检查后导出的查询图
  scripts/
    00_sample_corpus.py
    01_extract_terms.py
    02_build_tbox.py
    03_build_abox.py
    04_run_evaluation.py
  tests/
    queries/                      第 2 节列出的 6 份参数化查询
    gold/                         预期答案、证据、复核状态与版本
    fixtures/                     隔离的合成样例与负例
    test_ontology.py
  reports/
    pilot/                        四篇试建的独立产物与报告
    environment.json              工具版本、运行参数及语料版本
    cq_diff.json                  每组查询的预期、实际和差异
    evaluation_report.md          最终结论、限制与重建说明
```

## 1. 阶段 0 ｜ 环境与抽样

1. 在独立环境配置 Python 3.10 以上版本、RDFLib、Owlready2、pySHACL、pytest 和能运行 HermiT 的 Java。记录操作系统、Python、依赖、Java 与推理机实际版本。按 [ROBOT 安装说明](https://robot.obolibrary.org/) 配置命令行工具并锁定版本，将 `robot` 加入 PATH。用 `robot validate-profile --help` 做预检。第 6.3 节给出实际调用方法。
2. 从 [HowToCook](https://github.com/Anduin2017/HowToCook) 取得语料。首次运行解析并保存完整提交 SHA。重建时检出同一提交，逐篇验证文件摘要，发现不一致就停止混用版本。只在首次缺少原始仓库时执行克隆。
3. 检查 `dishes/vegetable_dish/`、`dishes/meat_dish/`、`dishes/soup/`、`dishes/staple/` 的实际文件结构。按相对路径稳定排序，剔除目录说明、重复文本和非食谱。每类各选 6 篇，保留选择理由、候选不足原因及替换记录。目录名只作抽样分层。
4. 优先覆盖植物或菌类、蛋奶、肉或水产、复合调料、过敏原、定性与区间用量、炒锅和其他主热设备、有并行操作的步骤。争取包含 2 篇有可靠证据的快手纯素、2 篇含蛋或肉、1 篇含目标过敏原、2 篇仅需炒锅的食谱。覆盖不足时记录缺口，在隔离样例中补测。不得为了配额估造用时或删去调料。
5. 清单逐篇记录 `id, title, category, source_path, commit_sha, sha256, selection_reason, pilot`，附难度、耗时、工具和过敏原的初筛证据或未知状态。四类各指定 1 篇试建，优先让四篇合计覆盖上述风险。

**门禁 G0**　24 个唯一记录与文件一一对应，四类各 6 篇，试建 4 篇。若目录改变或真实候选不足，给出缺口和候选映射，保留未满足状态。缺 Java 时允许执行非推理步骤。

## 2. 阶段 1 ｜ 范围与能力问题

### 2.1 业务边界

以一份可追溯到原文的 `Recipe` 为查询对象。`Dish` 表示可有多种做法的菜品，通过可选的 `realizesDish` 连接。纳入食材用量、来源、成分证据、忌口、过敏原、技法、厨具、步骤依赖、难度、总耗时和人数。暂不建模单次烹饪记录、市场价格、产地、完整营养计算、生产线交叉接触或个体医学风险。

参考 [Schema.org 的 recipeIngredient](https://schema.org/recipeIngredient) 所列 Text、PropertyValue 和 ItemList，以及 [FoodOn](https://foodon.org/) 的食品分类。记录复用对象、版本、映射方向及差异。保留 `IngredientUsage`，以表达同一食材在不同食谱中的用量、角色和证据。未经等价性核验不得直接声明类等价或个体相同。

### 2.2 CQ 与模型、查询、验收的追溯矩阵

| 编号与查询文件 | 问题和固定参数 | 模型依据 | 比对结果 |
|---|---|---|---|
| CQ1 · `cq1_allergen_vegan.rq` | 1a 纯素且排除指定过敏原，1b 在 1a 上额外排除葱姜蒜 | `VeganRecipe`、成分和目标覆盖证据 | 每个食谱的三态、理由、命中成分及证据编号，分别导出符合清单 |
| CQ2 · `cq2_quick_easy.rq` | 总耗时 ≤20 分钟且难度 ≤2 星 | `totalTimeMinutes`、`difficultyLevel`、时间依据 | 食谱 ID、耗时、难度、时间来源，估算候选另列 |
| CQ3 · `cq3_wok_only.rq` | 是否有一套完整方案仅以炒锅作为主热设备 | `EquipmentPlan`、`HeatCookware`、`PrepTool` | 食谱 ID、合格方案及设备集合，未知单列 |
| CQ4 · `cq4_step_dependency.rq` | 给定食谱和关键步骤，哪些步骤必须先完成 | `directlyPrecedes`、`precedes` | 直接前置集合、全部前置集合与仅间接前置集合 |
| CQ5 · `cq5_reverse_ingredient.rq` | 按规范食材反查各次用量 | `usedInRecipe`、`IngredientUsage`、`QuantitySpecification` | 食谱、用量节点、角色、类型、值或区间、单位及原文 |
| CQ6 · `cq6_auto_classified.rq` | 哪些食谱自动归入快手、纯素、蛋奶素、含肉及快手纯素 | 第 6 节等价类和推理新增类型 | 五类各自的完整 ID 集合及快手纯素交集校验 |

在 `docs/01_scope_and_cqs.md` 中固定过敏原目标、忌口词表、CQ4 的食谱与步骤 ID、CQ5 的食材 ID，以及每组结果的唯一键。CQ1 至少选一个独立于动物来源的目标，例如花生，另设虾类目标。虾、贝类与海鲜分别定义匹配范围。CQ4、CQ5 参数来自锁定语料。禁止根据查询输出临时改参数。

### 2.3 标准答案的建立

在 `tests/gold/` 分开保存 `parameters.json`、`expected.json`、`evidence.csv` 和 `review.json`。每条答案记录食谱 ID、参数、预期行或状态、原文路径与行号、短摘录、判定依据。空集须有复核理由。标注人员先看原文与规则，独立确定标签、用量和前置关系，再对分歧做裁决。记录审校人、日期、规则版本、语料 SHA 和冻结文件摘要。后续修订必须保留差异、原因和复核记录。

**门禁 G1**　六组问题都有参数、输出列、主键、负例和判定规则。标准答案可处于草稿状态，冻结前的结果仅供调试。

## 3. 阶段 2 ｜ 术语捕获与去歧义

运行 `01_extract_terms.py` 扫描标题、材料与工具、计算、操作及备注，保留原文位置。按菜品与食谱、食材与饮食属性、过程与技法、设备与计量四个工作区整理术语。先定义中间层高频概念，再归纳上位概念与细分项。

- `02_term_extraction_raw.csv` 记录术语、频次、原文例句、所在工作区、纳入状态和理由。
- `03_glossary_semi_informal.md` 逐项列出中文名、英文标识、非循环定义、别名、正反例、跨区引用与边界。
- `04_disambiguation_and_decisions.md` 对下表各组执行“暂时去掉歧义词 → 白话解释 → 分义编号 → 选择保留义项 → 确定规范名”，保存原词与规范标识的映射和理由。

| 词组 | 处理规则 |
|---|---|
| 份量、人数、每人用量 | 区分食谱总产出、用餐人数与单次食材投放，按人计算时保留公式 |
| 焯水、切丁、已焯水 | 技法属于 `CookingMethod`，具体动作属于 `CookingStep`，加工状态记录在用量或步骤上 |
| 主料、辅料、调料 | 角色挂在用量节点，同一食材在不同食谱或步骤可以承担不同角色 |
| 番茄和西红柿、生抽和酱油、铁锅和炒锅 | 分别按同义、下位与上位、材质与用途处理。泛称不得自动细化 |

**门禁 G2**　三份文档可交叉追溯，四组歧义均有示例与裁决。低频但影响忌口或过敏原的词不得仅按频次丢弃。

## 4. 阶段 3 ｜ 数据模型与约束

### 4.1 类、属性和命名

在 `docs/05_modeling_spec_and_naming.md` 输出类层级、属性定义域与值域、基数、逆属性、数据类型、互斥矩阵及 CQ 映射。沿用命名空间 `http://example.org/ontology/recipe#`，类名用英文单数大驼峰，属性用小驼峰，标识符稳定且不依赖显示名称。所有命名的领域类、属性与个体提供中英文标签，类和属性另附中文定义。匿名限制、列表节点及外部词汇不参与命名检查。

| 起点 | 属性 | 终点与约束 |
|---|---|---|
| Recipe | hasIngredientUsage / usageOfRecipe | 至少一项 IngredientUsage，每项只属于一份食谱 |
| IngredientUsage | refersToIngredient / hasQuantity | 恰好一个 Ingredient 和一个 QuantitySpecification，另记角色、是否可选与原文位置 |
| Recipe | usesIngredient / usedInRecipe | 按所选做法的实际投料推导，保留不同投料事件 |
| CompoundIngredient | hasComponent | Ingredient，仅记录直接成员。未解析的嵌套配料可保留为节点，其所在清单不得闭合 |
| Ingredient | hasAllergen | Allergen，记录已知过敏原，另存来源和每个目标的覆盖状态 |
| Recipe | hasStep / stepOfRecipe | 至少一个 CookingStep，步骤所属食谱唯一 |
| CookingStep | usesMethod / directlyPrecedes | 关联技法及必要的直接后继步骤 |
| Recipe | hasEquipmentPlan | 关联设备方案，每个方案独立记录完整性 |
| EquipmentPlan | requiresEquipment / usedByPlan | 关联 Equipment，区分主热设备与辅助工具 |

食谱、食材、用量、计量规格、步骤、技法、设备、设备方案、过敏原、单位等互不兼容的实体类型声明互斥。来源与角色分别建模。禁止把组成关系写成继承。兄弟节点数偏离 2～12 只产生提醒，允许有理由的单子类。

### 4.2 来源、复合配料和三态判定

**项目口径**　纯素允许有证据的植物、真菌、水和矿物来源。广义蛋奶素在此基础上允许蛋奶，包含纯素。肉、禽和水产的组织及其明确提取物归入本项目的含肉口径。其他已确认动物来源（如蜂蜜）在本版不属于上述两种素食允许集，也不自动归入含肉类。上述边界须随结果展示。

1. 将原子食材分为 `PlantIngredient`、`FungiIngredient`、`MineralOrWaterIngredient`、`AnimalFleshIngredient`、`EggOrDairyIngredient`、`OtherAnimalIngredient` 等互斥类别。后面三类均为 `AnimalIngredient` 的子类，且动物来源与植物、真菌、水及矿物来源互斥。未知来源用证据状态表示，禁止默认为植物或无机物。
2. `CompoundIngredient` 仅展开一层 `hasComponent`。使用原文指明的配方或有出处且与该产品匹配的成分资料。配方不同的同名调料使用不同实例。存在未解析的嵌套成分时标为不完整，保留已知风险。禁止为所有同名调料复制某一品牌的成分。
3. 区分食谱投料清单完整性、复合配料成分完整性、针对每个过敏原或忌口目标的覆盖完整性。按对象和目标保存 `present / verifiedAbsent / unknown`、证据编号和判定理由。未填写 `hasAllergen` 不能直接产生 `verifiedAbsent`。
4. 对原文可选配料和择一用料先确定有证据的基准做法。未明确选择时保留候选及不确定状态，不能擅自删去风险项，也不能把互斥选项当成同时投入。未决候选与实际投料分开记录，不经 `hasIngredientUsage` 推入已选食材。必要时给出按方案分别判断的结果。

| 判定顺序 | 条件 | 输出 |
|---|---|---|
| 先查明确冲突 | 已选配料或任一已知成分违反目标条件，即使其他信息缺失 | 确认不符合，列出命中项 |
| 再查充分证据 | 清单非空、所需证据完整，饮食分类已由推理机证实，所有指定排除项均有排除依据 | 确认符合，列出证据 |
| 其余 | 关键成分、选项、来源或目标覆盖无法确定 | 无法确定，列出缺口 |

对各个目标分别判定，CQ1a 和 CQ1b 再按上表合并。相同对象出现相互矛盾的直接证据时先报告数据冲突，待裁决后重跑。保留结果分母，不能只输出符合的食谱。

**贯穿示例（合成测试，不进入正式语料）**　设一道食谱的必选原料只有香菇、盐和一款复合酱料，清单已确认完整。原文明确总耗时 18 分钟、难度 2 星。下表每行使用同一基础食谱的独立副本，目标为排除花生。

| 酱料证据 | CQ1a | CQ2 | CQ6 预期 |
|---|---|---|---|
| 成分未公开，其他原料信息完整 | 无法确定 | 命中 | 仅推得快手 |
| 仅确认含鸡肉提取物，其他成分未知 | 确认不符合 | 命中 | 快手、含肉 |
| 成分全部可核且均为植物来源，含花生 | 确认不符合 | 命中 | 快手、纯素、蛋奶素、快手纯素 |
| 成分全部可核且均为植物来源，所有原料均已核实排除花生 | 确认符合 | 命中 | 快手、纯素、蛋奶素、快手纯素 |

### 4.3 用量、时间、难度和人数

每个用量节点关联一个计量规格，`rawQuantityText` 保留原文。用 [SHACL 的 sh:xone](https://www.w3.org/TR/shacl/#XoneConstraintComponent) 约束恰好一种表达。分支必须校验类型标识，禁止并存的值字段。下表示例只用于设计。

| 类型 | 示例 | 必填内容与拒绝条件 |
|---|---|---|
| Exact | 1 勺 | 正数和一个单位。允许勺、个、瓣等原单位，不猜克重 |
| Range | 200～300 毫升 | 上下限同单位，0 < 下限 ≤ 上限 |
| Qualitative | 盐适量 | 非空定性描述，禁止虚构数值 |
| Conditional | 每人 1 个 | 条件、原始表达式及可辨认的单位，未确定人数时不生成总量 |
| Unknown | 只写食材名称 | 缺失原因与证据位置，允许没有原始用量文字 |

- 同种食材分次使用时保留每次用量。若只给出总量，记录一次并关联相关步骤，禁止重复分摊。CQ5 以用量 ID 区分事件，量纲不一致时不强行合计。
- `difficultyLevel` 有值时为唯一的 1～5 整数。`servingSize` 有值时为正整数，人数区间另存上下限。缺失时保留未知，界面如需按 1 人展示，应注明默认值且不写入原文事实。
- `totalTimeMinutes` 仅收录可信的原文明确总耗时，统一使用正的 `xsd:decimal` 分钟值。区间和估算另存，原文不足时标未知。总耗时包含等待时间，不能把烹饪时间自动当作总耗时。
- 若步骤时长和执行方式充分，可生成 `estimatedTimeMinutes` 并记录公式。明确串行才累加，明确并行时按最晚分支完成时间合并，设备或人员不能并行时计入串行约束。缺少关键时长时只报告已知部分或范围。CQ2 与 CQ6 主结果只用确定总时长，估算和时间区间单独报告。

### 4.4 步骤与厨具

- `stepIndex` 仅表示原文顺序，同一食谱内为唯一正整数。若 A 必须先于 B 完成，只在实例中写入 `A directlyPrecedes B` 并附依据。缺少依赖证据的相邻步骤不自动连边。步骤图允许并行、汇合和多个起点，禁止跨食谱连边。
- `HeatCookware` 包含炒锅、烤箱、电饭煲等主热设备，`PrepTool` 包含刀、碗和锅铲等辅助工具。CQ3 要求至少存在一个与基准做法相容、设备清单完整的方案，其必需主热设备集合恰为 `{炒锅}`。存在未分类的必需工具时先复核。
- “炒锅或烤箱”建两个备选方案，“炒锅和烤箱”建一个必须同时具备的方案。若无合格方案且备选方案清单未完整核实，输出未知。单列火源等通用前提，不能用排除少数设备的黑名单代替集合判定。

**门禁 G3**　每个 CQ 能追溯到输入字段、模型元素、推理或查询规则、输出键和测试样例。角色、来源和证据状态无混用。完成后方可进入试建。

## 5. 阶段 3.5 ｜ 四篇试建

在 `reports/pilot/` 下隔离运行第 6～8 节的最小完整流程。复用正式脚本的 `--pilot` 参数，不另写简化分类器。

1. 生成最小核心、约束和四篇实例，逐项核对原始食材、用量、步骤、证据及未解析字段。保留至少一个存在信息缺口的测试场景。
2. 完成 Turtle 转换、OWL 2 DL 结构检查、SHACL、HermiT 一致性与分类、查询图导出。逐层检查一个用量节点能否导出食材关系、反向查菜和原始用量。
3. 执行六组 CQ，包括两组 CQ1 参数。真实样本未覆盖的边界放在 `tests/fixtures/`，独立命名空间和独立图，绝不计入 4 篇或 24 篇。
4. 记录各步骤耗时、失败原因、未返回的预期推理关系及修订。每次调整规则同步更新追溯矩阵，在独立审校后才能调整冻结答案。

**门禁 G3.5**　四篇可追溯、原始事实通过约束、推理与查询流程通过、隔离正反例满足预期。缺少 Java 或审校时，明确列出未验证项，允许继续抽取和模型准备，禁止标记对应检查通过。已发现的真实逻辑错误必须修复后才可扩展。

## 6. 阶段 4 ｜ 形式化编码

### 6.1 核心公理

通过 `02_build_tbox.py` 生成核心和形状。以下为便于审阅的描述逻辑简写，落地时编码为实际 OWL 公理。`≡` 表示充要条件，`⊑` 表示必要条件。原子类和复合类互斥。`hasComponent` 的定义域为 `CompoundIngredient`，值域为 `Ingredient`，允许记录未解析的成分节点。遇到嵌套配料时本版只记录直接成员，外层标为不完整。仅在判定允许集时，才要求所有直接成员都属于相应的基础类别。

```text
Recipe ⊑ (∃ hasIngredientUsage.IngredientUsage) ⊓ (∃ hasStep.CookingStep)
IngredientUsage ⊑ (=1 refersToIngredient.Ingredient) ⊓ (=1 hasQuantity.QuantitySpecification)
hasIngredientUsage ∘ refersToIngredient ⊑ usesIngredient

VeganBase ≡ PlantIngredient ⊔ FungiIngredient ⊔ MineralOrWaterIngredient
VegetarianBase ≡ VeganBase ⊔ EggOrDairyIngredient
CompleteCompound ≡ CompoundIngredient ⊓ (componentListComplete value true)
                   ⊓ (∃ hasComponent.Ingredient)
VeganAllowed ≡ VeganBase ⊔ (CompleteCompound ⊓ ∀ hasComponent.VeganBase)
VegetarianAllowed ≡ VegetarianBase ⊔ (CompleteCompound ⊓ ∀ hasComponent.VegetarianBase)
ContainsFlesh ≡ AnimalFleshIngredient ⊔ (∃ hasComponent.AnimalFleshIngredient)
ContainsAnimal ≡ AnimalIngredient ⊔ (∃ hasComponent.AnimalIngredient)

ListedRecipe ≡ Recipe ⊓ (ingredientListComplete value true) ⊓ (∃ usesIngredient.Ingredient)
VeganRecipe ≡ ListedRecipe ⊓ (∀ usesIngredient.VeganAllowed)
VegetarianRecipe ≡ ListedRecipe ⊓ (∀ usesIngredient.VegetarianAllowed)
MeatRecipe ≡ Recipe ⊓ (∃ usesIngredient.ContainsFlesh)
NonVeganRecipe ≡ Recipe ⊓ (∃ usesIngredient.ContainsAnimal)
QuickRecipe ≡ Recipe ⊓ (∃ totalTimeMinutes.xsd:decimal[>0, ≤20])
QuickVeganRecipe ≡ QuickRecipe ⊓ VeganRecipe

VeganRecipe ⊑ VegetarianRecipe
MeatRecipe ⊑ NonVeganRecipe
MeatRecipe ⊓ VegetarianRecipe ⊑ ⊥
VeganRecipe ⊓ NonVeganRecipe ⊑ ⊥
```

**空清单检查**　保留 `ListedRecipe` 的存在条件。用量公理与属性链可以推出某个食材存在，却无法保证原文中有可核对的投料记录。生成闭合断言前检查每份食谱的显式用量及对应食材。SHACL 在未推理的事实图上对 `hasIngredientUsage` 要求 `sh:minCount 1`，对每个用量的 `refersToIngredient` 要求恰好一个值。空清单触发数据错误。已有投料但成分证据不足时，保留事实并按第 4.2 节判断。

**分类口径**　CQ6 固定比较第 2.2 节的五类。`NonVeganRecipe` 仅辅助判定与互斥检查，单列在基线报告中。没有推得纯素时，不能据此断定非纯素。已知含肉时无需等待完整清单才推断含肉。菌菇可独立满足允许条件，水盐组合是否纳入语料由范围决定。`QuickRecipe` 只看时间，CQ2 另加星级筛选。

### 6.2 局部闭合与 OWL 2 DL 边界

- 对清单非空、所有已选投料已核实且没有未决候选的食谱，按用量节点去重生成 `r : ∀ usesIngredient.{i₁,…,iₖ}`。对组成已核实的非空复合配料生成 `c : ∀ hasComponent.{a₁,…,aₙ}`。同时保留正向关系或其推导依据。禁止对未知清单生成闭合，禁止对所有个体统一封闭。
- 每次重建根据事实重新生成枚举。校验枚举中的 IRI 集合与实际关系严格相同，完整性为真必须有核验依据。通过 SHACL 或构建检查发现错漏，不能假设不同 IRI 在 OWL 中自动代表不同个体。两个清单完整性标记各为唯一布尔值。缺证据时标为 false，不生成相应闭合断言。
- `directlyPrecedes` 声明为非自反、非对称，逆属性为 `directlyDependsOn`，且为 `precedes` 的子属性。`precedes` 具传递性，逆属性为 `dependsOn`。禁止在传递属性或属性链结果等非简单属性上使用受限的基数、非自反或非对称声明。保留 `usesIngredient` 与 `usedInRecipe` 的互逆关系。结构检查依据 [OWL 2 DL 全局限制](https://www.w3.org/TR/owl2-syntax/#Global_Restrictions_on_Axioms_in_OWL_2_DL)。
- `recipe_nutrition_psv.ttl` 单向导入核心，只演示 `NutritionalProfile` 和热量属性。设置本地导入映射，核心和六组查询不依赖扩展。

### 6.3 约束与格式

1. 在推理前的事实图上检查显式字段。SHACL 对必填关系同时检查存在、唯一性、值类型与范围。缺少难度、人数或耗时时必须有未知原因。使用逆路径检查步骤与用量所属食谱，不能依赖尚未生成的逆边。
2. 以 `CookingStep` 为检查目标，使用 `SELECT $this WHERE { $this rec:directlyPrecedes+ $this . }` 检测任意长度的环，预先绑定命名空间。另查跨谱边、重复序号和无证据边。路径语义见 [SPARQL 1.1](https://www.w3.org/TR/sparql11-query/#propertypaths)。
3. 保留 Turtle 主文件，用 RDFLib 转成 RDF/XML 或 N-Triples，再用 Owlready2 加载。转换前后比较 RDF 图同构，重点检查枚举、属性链、数据区间与语言标签。分别验证核心、合并图与扩展导入闭包。参考 [Owlready2 格式说明](https://owlready2.readthedocs.io/en/latest/onto.html)。
4. 使用独立推理环境运行 HermiT，显式请求 `sync_reasoner(infer_property_values=True)`，收集原图和推理新增结果。检查命名类可满足性时排除 `owl:Nothing`。参考 [Owlready2 推理说明](https://owlready2.readthedocs.io/en/latest/reasoning.html)。

在项目根目录创建 `reports/` 后，评估入口执行以下 [ROBOT 结构检查](https://robot.obolibrary.org/validate-profile)。试建时替换为试建路径。核心检查在生成核心后执行，完整图检查在第 7 节合并后执行。将扩展模块导入的核心本体 IRI 映射到本地 `recipe_core.ttl`，按 [ROBOT 的 XML Catalog 说明](https://robot.obolibrary.org/global#xml-catalogs) 在输入文件同目录放置 `catalog-v001.xml`。先核对映射和目标文件，再离线加载，确认导入闭包包含核心本体。

```bash
robot validate-profile --profile DL --input ontology/recipe_core.ttl --output reports/core-dl.txt
robot validate-profile --profile DL --input ontology/recipe_nutrition_psv.ttl --output reports/extension-dl.txt
robot validate-profile --profile DL --input ontology/recipe_full.ttl --output reports/full-dl.txt
```

三次检查分别保存退出状态、标准错误和报告。DL 违规、导入失败或已配置工具执行出错均记 FAIL。工具缺失时相应检查记 SKIP，只有其余检查无失败时，总状态才可为 PARTIAL。SHACL 形状单独验证，不并入 OWL 结构检查。

**门禁 G4**　核心、扩展和形状均可解析，导入可离线解析，结构检查无违规，核心一致且无不可满足的业务类。数据完整性与推理一致性分别报告。

## 7. 阶段 5 ｜ 全量抽取与查询图

1. `03_build_abox.py` 读取清单和原文，按章节解析并交叉核对计算、工具、操作及备注。对只在步骤中出现的油、调味料、隐含工具等建立待核查清单。不得仅凭菜名、目录或经验补全原文。
2. 将每个字段的 `source_path, line_start, line_end, raw_text, normalized_value, evidence_status, rule_id` 保存到 JSON 或关联证据表。区分原文、规范化、估计、人工核验和未知。覆盖性判断另存依据，修正项单独留痕，重跑可复现。
3. 生成纯实例和合并图。推理前断言无手工写入的目标食谱分类、无测试样例、原文 ID 集合与清单完全一致。先运行 SHACL 和结构检查，再运行合并图推理。一致性失败时停止发布查询图。
4. 导出 `recipe_inferred.ttl` 并验证类归属、属性链、逆向边与传递关系是否可查。若接口没有写回某些对象关系，可用用量路径、逆向路径和直接边的传递路径生成单独标明来源的查询视图。对照直接事实逐关系检查差集，记录由推理机和查询层分别提供的结果。CQ6 的类型只能来自真实 OWL 推理，禁止用程序规则代填。若声称某项关系已经由推理机得出，须有独立的蕴含检查或实际输出证据。
5. CQ5 按食材反查后，必须再次约束同一用量节点的 `refersToIngredient` 等于目标食材，避免把同食谱的其他用量拼入结果。组成成分命中不能冒充直接投放量。

**门禁 G5**　24 篇均有真实用料和步骤，事实图无 SHACL 违规，闭合枚举与证据一致，查询图生成方式可追溯。对未知、估算、未决候选和覆盖缺口分别计数。

## 8. 阶段 6 ｜ 验收与回归

### 8.1 测试矩阵

每个负例在全新的图和推理环境中只改变目标事实，断言失败原因、对象与触发的约束。不能将加载失败、缺少 Java 或任意异常当作成功拦截。合成样例与语料统计分开。

| 组别 | 检查或注入 | 预期 |
|---|---|---|
| 基线 | 推理前与推理后比较 | 核心和完整本体一致，业务类可满足，分类来自推理 |
| 数据 | 删除步骤、难度改为 9、数量为负、区间倒置、同时填定性与精确值 | 各自触发目标 SHACL 约束，真实“适量”可通过 |
| 标注 | 检查中英文标签、中文定义、层级、IRI、导入 | 无缺失、错误继承或标识冲突，结构提醒附处理理由 |
| 互斥 | 已知含蛋的食谱强制断言纯素 | HermiT 报不一致。单独测试去掉强制断言后可恢复 |
| 分类 | 已核实的菌菇与盐、蛋奶与菜、含肉提取物、未知复合料 | 依次为纯素、蛋奶素且非纯素、含肉、不推定为纯素或含肉 |
| 嵌套成分 | 复合酱料含未解析的复合配料，另建一例在酱料中直接加入已知鸡肉提取物 | 两图均保持一致，外层成分清单不闭合。前者纯素判定未知，后者明确不符合且推得含肉 |
| 显式投料 | 在两个独立副本中分别删除全部用量关系、删除某次用量的食材引用 | 构建前置检查拒绝生成闭合断言。在隔离图上分别验证 SHACL 报出对应缺失路径 |
| 分类边界 | 已核实仅含鸡蛋和植物的食谱 | CQ6 命中蛋奶素，不命中纯素或含肉。基线单独推得 `NonVeganRecipe` |
| 清单闭合 | 删除必要闭合、错列枚举成员、保留未决选项 | 前两项触发闭合一致性检查。未决选项保留为未知。在独立推理样例中移除必要闭合后不能再推得纯素 |
| DL 检查 | 在隔离副本给传递属性加非自反声明，另模拟缺少 ROBOT 的环境 | 前者须被结构检查拒绝。后者对应检查 SKIP，其余无失败时总状态为 PARTIAL。另有实测失败则总状态为 FAIL |
| 三态 | 已知花生且其他成分未知、未核实花生、已核实排除花生 | 分别为不符合、未知、符合，其他筛选条件保持满足 |
| 时间 | 19、20、21 分钟，2 星与 3 星，估计 18 分钟，耗时缺失 | 20 分钟入快手，3 星不入 CQ2，估算或缺失不入主结果 |
| 设备 | 仅炒锅加刀、炒锅与烤箱、炒锅或烤箱、设备不明 | 分别为符合、不符合、符合、未知 |
| 依赖 | 自环、双向边、三步环、跨谱边及合法的两支汇合 | 错误逐项拦截，合法并行不产生虚假先后关系 |
| 路径 | A→B→C，D→C，查询 C | 直接为 B、D，全部为 A、B、D，仅间接为 A |
| 用量 | 同一食材分两次投放并同时有其他食材 | 保留两项对应的原单位和用量，无错配或重复拼接 |
| 六组 CQ | 冻结答案与实际查询逐项比对，另测空集 | 结果一致，无未解释的遗漏、多报、重复或状态错误 |

### 8.2 指标与结论

- 先固定比较键、数值规范化和单位映射，再检查总行数、重复键、结果集合及各列。CQ1 保留全部 24 篇的判定及证据，CQ4 按步骤 ID 比较，CQ5 按用量 ID 比较，CQ6 分类别比较。合理空集可通过，但对应功能必须有独立正反例。
- 分类报告列出 TP、FP、FN、Precision、Recall、F1。分母为零写 N/A。另列无法确定数、覆盖率及未知误判为符合的数量。试建 4 篇与其余 20 篇分列，不能把调试过的样本说成独立盲测。
- 区分原始自动抽取和人工校正后结果，保留各自快照，列出用量、单位、成分及依赖边的差异。评估报告列出六组实际查询表、参数、证据链接、失败用例、跳过项、环境和重建命令。

| 总状态 | 触发条件 |
|---|---|
| FAIL · 未通过 | 任一必测项实测失败、已配置推理机运行出错、结构或语料不合格、冻结答案存在未裁决差异。失败优先于缺项 |
| PARTIAL · 部分验收 | 已执行项无失败，但缺 Java、未完成 OWL 检查、标准答案未独立审校冻结、必测项跳过或其他必需证据缺失 |
| PASS · 完整通过 | 语料、文档、推理、约束、正负例、独立复核和六组 CQ 全部达标，无必测跳过，报告可重建 |

无 Java 时推理相关测试记为 SKIP，报告首页注明缺项。即使 pytest 退出码为零，总验收也不得自动判为 PASS。建议评估入口用退出码 0、1、2 分别表示 PASS、FAIL、PARTIAL。

### 8.3 运行约定与修订

下列是实现后须支持的命令接口。首次开发按阶段编写脚本和过程文档，完成 G2 后再编码，G3 后先运行试建。重建时从已冻结的清单读取源版本。

```bash
python -m pip install -r requirements.txt
java -version
python scripts/00_sample_corpus.py
python scripts/01_extract_terms.py
python scripts/02_build_tbox.py --pilot
python scripts/03_build_abox.py --pilot
python scripts/04_run_evaluation.py --pilot
python scripts/02_build_tbox.py
python scripts/03_build_abox.py
python scripts/04_run_evaluation.py
```

评估入口调用 `python -m pytest -v tests/test_ontology.py`，试建时传入对应数据目录。试建参数单独保存，CQ4 与 CQ5 重新绑定到四篇内的对象，正式参数保持冻结。收集测试结果后即使失败也应写出报告。已验证的同一构建无需重复手工运行测试。`docs/06_iteration_log.md` 逐条记录现象、根因、修改、受影响的 CQ、复测结果及版本。局部修复先跑相关用例，最终在同一冻结输入上完成一次全量验收。

## 9. 交付核对

- [ ] 提供 PLAN、README、锁定依赖、环境记录、语料版本、24 篇清单和原文证据索引。
- [ ] 六份过程文档齐全，四篇试建记录与全量数据可区分，六组 CQ 可追溯。
- [ ] 核心、营养扩展、形状、实例、完整图和推理查询图均有明确来源，能从原文重建。
- [ ] 标准答案及其复核记录、隔离测试、查询文件和差异报告均可审查。
- [ ] 评估报告首页明确 PASS、PARTIAL 或 FAIL。缺项逐一列出，不以演示结果代替正式验收。

**完成标准**　交付工程时说明实际达到的状态。只有满足第 8.2 节全部通过条件，才能声明食谱本体 v1.1 完成正式验收。

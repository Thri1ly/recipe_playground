# 审校方 `g` · P2 实质审校交付总览（AI 独立审校对照）

> **身份与非盲审披露（重要）**：
> - 审校方 `g` 为用户委托的 **AI 独立审校方**（`reviewer_kind: "ai"`, `strict_human_blind: false`）。
> - 协调者 `g` 此前已审阅过 v1.1 执行报告；为最大程度保证原文标定独立性，本轮由**全新上下文执行代理**严格分两阶段完成：
>   - **Phase A** 仅读取 `PLAN.md`、`docs/01_scope_and_cqs.md`、`data/corpus_manifest.json`、`tests/gold/parameters*.json`、`review/blank/RULES.md` 与 24 篇原始 Markdown，先完成独立标定并落盘 `independent_review.json` 与 `evidence.csv`；
>   - **Phase B** 在 Phase A 完整落盘并校验后，才只读比对 `tests/gold/expected*.json`、`reports/cq_diff.json`、`data/extracted_recipes.json`、`ontology/recipe_instances.ttl` 及 `review/blank/`。
> - **本目录产出仅作为可程序比对的 AI 独立审校对照，不自称“真人审校”或“完全盲审”，亦不代替独立真人冻结标准答案。**

---

## 1. 文件索引（均位于 `review/g/`，未触碰任何其他目录）

| 文件 | 阶段 | 用途 |
|---|---|---|
| `independent_review.json` | Phase A | 24 篇原始 Markdown 的隔离独立标定结果、139 条原词食材表、135 条必要直接依赖边、全量与试建六组 CQ 独立预期 |
| `evidence.csv` | Phase A | 108 条逐字核验原文证据（UTF-8 无 BOM），覆盖 24 篇全部维度及行号定位 |
| `blank_audit.json` | Phase B | 对 `review/blank/` 及 `review/blank.zip`（37 文件）的完整性、防泄漏与 v1.1 规则一致性核验结论（`PASS`） |
| `adjudication.json` | Phase B | `g` vs `tests/gold/` vs 系统实测的结构化三方比对、争议裁决与三项诊断指标 |
| `adjudication.md` | Phase B | 面向人工审阅的详细三方比对报告、边界裁决表与三项诊断指标拆解 |
| `expected_g.json` | Phase B | 与 `tests/gold/expected.json` 字段格式完全对齐的 AI 复核版全量 24 篇六组预期答案（便于程序直接比对） |
| `expected_pilot_g.json` | Phase B | 与 `tests/gold/expected_pilot.json` 字段格式完全对齐的 AI 复核版试建 4 篇预期答案（与原试建草案完全一致） |
| `gold_patch_suggestion.json` | Phase B | 相对 `tests/gold/expected*.json` 的结构化差异补丁建议与可选本体建模改进项 |
| `review_meta.json` | Phase B | 审校元数据、先验暴露披露、语料提交 SHA、写入隔离声明及全部交付文件的字节数与 SHA-256 校验表 |
| `README.md` | Phase B | 本总览文档 |

---

## 2. `review/blank/` 与 `review/blank.zip` 核验摘要

- **核验结论**：**`PASS`**（详见证据文件 `review/g/blank_audit.json`）。
- **完整性**：目录与 `blank.zip` 共 37 个文件逐字节一致；`SHA256SUMS.txt` 36 项摘要 0 失配；`source/R01.md`–`R24.md` 与 `data/selected_recipes/` 逐字节一致；`parameters.json` / `parameters_pilot.json` 与 `tests/gold/` JSON 内容完全等价（仅换行符差异）。
- **防泄漏**：8 份空表（`recipes.csv`, `targets.csv`, `ingredients.csv`, `steps.csv`, `edges.csv`, `plans.csv`, `cq4.csv`, `review.csv`）**零预填答案**；`RULES.md` 8 项 v1.1 关键口径全部对齐且 **0 处泄漏**单篇食谱答案、草案或争议提示。

---

## 3. 核心比对结论与争议裁决速览

- **试建 4 篇（`R06, R08, R18, R24`）**：`g`、原草案与系统实测在 **6 组 CQ 上 100% 完全一致**。
- **全量 24 篇**：
  - **CQ1a、CQ2、CQ3、CQ4、CQ6**：三方状态与集合 **100% 一致**（仅 `R19` 有盐牛油建议在食材层补充上位 `AnimalIngredient` 证据，不改分类）。
  - **CQ5（`I01` 食用油）**：**`g` 与系统均检出 7 条且完全一致**；确认原草案漏报 **`R01_U28`（2ml）** 与 **`R02_U24`（15ml，L34 不重复计）**，且排查全 24 篇其余含“油”行无一漏收或误收。
  - **CQ1b**：23/24 一致，唯一分歧为 **`R23` 酸辣蕨根粉**——`g` 依正文操作 L52 实际撒葱蒜小米辣判 **`N`（hits: `葱,蒜`）**，原草案与系统因 L15-17/L57 可选说明将其归入未决候选判 **`U`**（两种口径均不放行 `Y`）。

---

## 4. 三项诊断指标汇总（AI 独立审校基准，非真人冻结指标）

1. **食材规范化覆盖率**：全量 **128 / 131 = 97.71%**（试建 **34 / 34 = 100.00%**，其余 20 篇 **94 / 97 = 96.91%**）；含未决候选全集（`hasIngredientUsage ∪ rec:candidate`）覆盖率 **139 / 139 = 100.00%**。
2. **烹饪依赖覆盖率**：直接边精确命中 **132 / 135 = 97.78%**（试建 **24 / 26 = 92.31%**，其余 20 篇 **108 / 109 = 99.08%**；传递可达覆盖率 **134 / 135 = 99.26%**）。
3. **正式未知误判率**：
   - 筛查问题（`g=U → sys=Y`）：CQ1a **0 / 8 (0.00%)**、CQ1b **0 / 6 (0.00%)**、CQ3 **0 / 16 (0.00%)**，合计 **0 / 30 (0.00%)**（试建 CQ1a/1b 分母为 0 报 `N/A`，CQ3 `0 / 3 = 0.00%`）。
   - `食谱 × 目标` 120 格（`g=unknown → sys=verifiedAbsent`）：**0 / 59 (0.00%)**。

---

## 5. 对 `tests/gold/` 的更新建议清单（未直接修改 `tests/gold/`）

1. **必改项（明确原文漏标）**：
   - `tests/gold/expected.json` → `cq5` 补录 `["R01", "R01_U28", "辅料", "Exact", "2", "", "", "ml", "5. 加入 2ml 食用油"]` 与 `["R02", "R02_U24", "辅料", "Exact", "15", "", "", "ml", "- 食用油 15 ml"]`（并同步补全 `tests/gold/evidence.csv` 对应理由）。
2. **待真人终裁边界项**：
   - `tests/gold/expected.json` → `cq1b` 中 `R23` 建议在真人审校时明确裁定：采纳正文 L52 基准（改判 `N`，并同步调整系统 `R23` 葱/蒜/小米辣入基准投料）或维持 L16-17/L57 未决候选口径（保留 `U` 并注明去葱蒜变体边界）。
3. **可选本体完善项**：
   - 为 `ontology/recipe_instances.ttl` 中 `rec:I51_R19`（有盐牛油）补充上位 `AnimalIngredient` 证据；评估是否补齐 `R08` (`S01->S04`, `S03->S05`) 与 `R23` (`S05->S08`) 直接依赖边。

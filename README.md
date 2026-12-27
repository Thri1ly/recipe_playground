# HowToCook 食谱本体 · 执行版 1.1

> [本机食谱预览版](http://127.0.0.1:18748/#book) · [图片覆盖与截图](corpus/previews/README.md) · [逐菜提示词及文件清单](corpus/previews/index.csv)
>
> [最终交付报告和复验步骤](corpus/final/REPORT.md) · [本机试用四页新版](http://127.0.0.1:8747/)
>
> [中期记录 · P0 数据修正与 P1 性能](corpus/revision/REPORT.md)

> 当前看板默认加载 168 篇食谱。见[中餐扩库执行报告、演示与复建](corpus/REPORT.md)及[新增 114 篇来源清单](corpus/index.csv)。下文保留原执行版的评估口径。

**PARTIAL，尚未独立人工冻结。** 请先读 [自包含 HTML](reports/evaluation_report.html) 或 [Markdown 报告](reports/evaluation_report.md)。[四篇试建](reports/pilot/evaluation_report.html) 与全量隔离。评估 0 为 PASS，1 为 FAIL，2 为 PARTIAL。当前结果仅用于这 24 篇文本的配料证据核查，不能推断成品安全。

## 发布副本说明

[文件范围及来源](DISTRIBUTION.md) · [原始核验摘要](provenance/p3_verification.original.json) · [发布副本核验摘要](reports/p3_verification.json)。原项目的绝对路径已脱敏，旧快照精简为复算所读的 8 个原始成员。审校结果与验收口径保持不变。重建会再次生成包含本机路径的报告与日志，请在独立工作副本运行，公开前重新检查。

## 重建

在本目录打开 PowerShell 7。需要 Git、Java 和 uv，原验证使用 Python 3.12.13 虚拟环境，发布副本不携带环境。首次重建会从 PyPI 安装 requirements.txt 所锁依赖，从 ROBOT 官方发行页获取 1.9.11 并检查 SHA-256。Java 沿用本机 Zulu OpenJDK 21.0.13.1。未改系统 PATH。原始仓库用稀疏检出，仅拿 Markdown 与许可；已存在时复用。检查 Git 提交、原始字节及 24 个副本摘要，任何不一致须先排查，不可换样抵消。

```powershell
pwsh -NoProfile -File .\rebuild.ps1
$LASTEXITCODE
```

脚本内依次运行 00、01、02→03→04 --pilot、02→03→04。04 内部运行 pytest 和 ROBOT，当前 Windows 虚拟环境可直接逐段执行以下命令。前两阶段只需跑一次。

```powershell
$env:PYTHONUTF8='1'
$env:PATH="$PWD\.tools;$PWD\.venv\Scripts;$env:PATH"
python -m pip install -r requirements.txt
java -version
robot validate-profile --help
python scripts/00_sample_corpus.py
python scripts/01_extract_terms.py
python scripts/02_build_tbox.py --pilot
python scripts/03_build_abox.py --pilot
python scripts/04_run_evaluation.py --pilot
python scripts/02_build_tbox.py
python scripts/03_build_abox.py
python scripts/04_run_evaluation.py
```

仅重排现有结果可用 python scripts/report.py 或追加 --pilot。重建会覆盖过程报告，复核前请保留原输出。空白节点编号与时间不固定，使用同构和逐键结果比对。原始许可见 data/LICENSE.HowToCook，核心本体 IRI 为 http://example.org/ontology/recipe，词汇以 # 分隔。

## 独立审校和报告口径

只将 [独立审校包](review/blank.zip) 提供给首次审校者，文件夹副本为 review/blank/。不要连同本 README、报告、旧草案或任何已标注材料一起交给盲审者。包中 CSV 使用 UTF-8，先另存填写，不修改空表。生成入口 scripts/blank_review.py 仅在没有既有包的独立工作副本运行，避免覆盖。独立真人冻结、用户指定 AI 对照分列，AI 不能替代 PLAN §8.2 的人工复核。DRAFT_MATCH 表示与旧草案相符，PENDING 表示待审；两者均未冻结。新增四项诊断只用于分析，计算明细见 [diagnostics.json](reports/diagnostics.json)。[历史对照](reports/iterations/20261225_baseline/summary.json) 保存 12 月 25 日首次交付的状态。

## P3 · g 的独立 AI 对照

用户指定的 g 已完成 AI 审校。其协调者曾读过执行报告，按 [元数据披露](review/g/review_meta.json)，执行代理在新上下文中先标原文再与系统对照。不是独立真人盲审，也没有冻结金标。评估仍按 PLAN §8.2 判定。系统对齐 g 的 B 阶段文件并不代表 A 阶段所有字段一致。

- 入口为 scripts/04_run_evaluation.py，在图推理与查询结束后才调用 scripts/ai_review.py。复用当前已生成图和结果时，可分别用 python scripts/ai_review.py --pilot 和 python scripts/ai_review.py 复算，再运行同范围的 scripts/report.py。完整重建见上文。未将 g 表格作为抽取、推理或查询输入。
- [P3 前复算快照](reports/iterations/pre_p3/baseline.zip) 和 [摘要保护表](reports/iterations/pre_p3/guard.json) 为复算输入，请保留这两份文件。核验原计划、清单、24 个副本、旧草案和 g 文件，任何摘要不符先检查版本，不可静默更新锁定值。
- [三方明细](reports/three_way.json) 中 pre 和 current 分别是修订前和本轮。rows 给出并集键和三方完整列，null 为缺行，pairs 给出单方行及变更列。CQ1a/b、CQ2 按食谱，CQ3 按食谱与方案，CQ4 按食谱与步骤，CQ5 按食谱与事件，CQ6 按食谱与类。试建见 [同名明细](reports/pilot/three_way.json)。
- [AI 复算](reports/ai_metrics.json) 按全量、试建和其余 20 篇列出 self_report、pre、current。strict 严格排除带可选或未决标记的原词，expanded 是计入实际味素及米上位词的敏感性分析。事件明细按编号、原文行、规范词连接，另存同谱异行和总量到分次的证据。边表、候选、未知状态及逐格差异可逐条查询。百分比用十进制四舍五入到 0.01 个百分点。
- g 的 adjudication.md 表 3e 分母为 11 与 48，按逐格数据及 adjudication.json 复算为 12 与 47。复查 ai_metrics.json 的 markdown_targets、phase_A_by_recipe 和 raw_rates。该差异不影响全量 0/59。第一轮 P3 完整归档仅在原项目保留。
- [证据索引](reports/ai_evidence.json) 含 g 身份与摘要、逐篇引文、边界裁决建议、A 阶段不是逐字摘录的原料说明、食用油角色变化及词表。只读参照见 [g 说明](review/g/README.md)、[A 阶段](review/g/independent_review.json)、[B 阶段](review/g/adjudication.json)。原始条件与判读以 [范围定义](docs/01_scope_and_cqs.md) 和锁定原文为准。
- 原 §8.2 未通过完整验收，正式三项覆盖或误判指标仍为 N/A。待独立裁决事项包括 R23 基准、CQ5 漏标和角色、R19 食材证据粒度以及直接依赖定义。工程修订的依据见 [变更记录](docs/06_iteration_log.md)。

## 完成独立标注后使用的材料索引

1. [执行定稿](PLAN.md)、[范围与键](docs/01_scope_and_cqs.md)、[规格](docs/05_modeling_spec_and_naming.md)、[迭代记录](docs/06_iteration_log.md)。原始候选与命中行见 data/candidates.csv、docs/02_term_extraction_raw.csv，术语和裁决见 [术语表](docs/03_glossary_semi_informal.md)、[去歧义记录](docs/04_disambiguation_and_decisions.md)。
2. [锁定语料清单](data/corpus_manifest.json) 与 data/selected_recipes。完成独立标注后再查 tests/gold/ 下的 parameters*.json、evidence.csv、checklist.csv、expected*.json 与 review.json。独立审校必须由人完成。从 review/g/ 只读加载已交付的 g 材料。草案以 scripts/draft_gold.py 的原文判读和参数写出，脚本拒绝覆盖已有审校记录，常规构建不调用。
3. [待裁决事项](reports/adjudication_queue.csv) 与 [逐列差异](reports/cq_diff.json)。CQ5 实际多出 R01_U28 和 R02_U24，两者均有明确原文。R23 正文做法按原规则从 U 变为 N，去葱蒜及未决变体仍为 U，保持草案不变。审校时另存工作副本，登记原和新摘要、变更理由、审校人、日期、意见和裁决历史。仅在独立真人确认后另建新版本，登记审校人、冻结文件摘要与旧版差异，更新版本入口并保留本次完整性快照。审校人不得以当前调试结果替代原文核对。
4. data/automatic.json 对照 data/extracted_recipes.json 与 data/corrections.json。自动版仅抓常见计算段和步骤，校正版由执行代理按原文编制，有别于独立人工校正。按行查 [字段证据](data/evidence.json)、[候选与操作复核](data/review_queue.csv)、[目标覆盖](data/target_coverage.csv)。data/ingredients.tsv 为规范标识、中文、来源代号与英文。P/F/W/M/E/C/U 依次指植物、真菌、矿物水、肉、蛋奶、复合与来源未知。data/annotations.txt 为绑定到 SHA 的逐行标注，字段用竖线分隔，依次为编号、时间行和值、人数与位置、工具、投料、直接前置、未决候选及理由。投料形如 34食用油5-10ml@4，开头为原文行号，@ 后为步骤，! 表示已采用的可选料，= 保留公式，~ 保留定性或近似原文，? 为缺独立量。仅选择与正文相容的基准做法，另行建议留在原文和复核队列。
5. ontology/ 下的 core、nutrition、catalog、shapes、instances、full、inferred。核对 reports/closure.json、catalog.json、*-dl.txt 及同名 .json/.stderr、shacl.txt、重建时生成的 *.nt、*.hermit.log、*.reasoning.json、full.added.ttl、relations.json、path.added.ttl。接口写回与按路径补齐分列，CQ6 类型只取 OWL。
6. tests/queries 的六份 SPARQL 由 scripts/queries.py 绑定参数，CQ1 与 CQ3 对返回明细按规则归组。reports/cq*.rows.json 为原始行，metrics.json 为分组结果，pytest.stdout/.stderr、pytest.json、summary.json、environment.json、rebuild.log 与 rebuild.exit 保存命令、版本和状态。tests/fixtures/build.py 生成隔离样例。reports/iterations 保留早期运行供比较。
7. 手工核对时特别留意 R12 冲突时间、R21 米种未定、植物糖词义、复合调味配方、未指明锅型、鸡蛋及葱姜蒜共量。筛查采用原料身份层面的单一来源判据，营销名与建议品牌不作完整成分证明。

[HowToCook 原始提交](https://github.com/Anduin2017/HowToCook/tree/060a7433067336951686c23c9c9c0cf0bc87a32b) · [ROBOT 发行](https://github.com/ontodev/robot/releases/tag/v1.9.11) · [DL 检查](https://robot.obolibrary.org/validate-profile) · [Owlready2 推理](https://owlready2.readthedocs.io/en/latest/reasoning.html) · [SHACL](https://www.w3.org/TR/shacl/)

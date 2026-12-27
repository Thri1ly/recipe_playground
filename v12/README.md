# 独立复算 v1.2

在仓库根目录以 PowerShell 7 运行。准备 Python 3.12、原 requirements.txt、Java 21 和 ROBOT 1.9.11。沿用 v1.1 README 的依赖安装段，不运行旧 rebuild.ps1。将 python、java、robot.cmd 放在 PATH，robot.jar 和包装器同目录，或将它们置于本工作树 .tools/。ROBOT 的 SHA-256 有硬检查。允许只读复用同一版本工具目录。不设置 PILOT，不启用 Python -O。Windows 下所有命令使用 UTF-8。

~~~powershell
$env:PYTHONUTF8='1'
python -B v12/rebuild.py
$LASTEXITCODE
~~~

工程重建只需已提交材料和上述环境，含 A/B 封存件，离线复用核心、旧实例和 24 篇发布快照。需要几分钟。工程成功退出 0，失败非零，独立 AI 对照和 v1.1 正式验收另列。日志在 v12/out/execution.json、checks.json。旧 65 项用 SHA256SUMS 逐项复制到临时目录运行，旧测试有写日志的副作用，请勿直接对发布目录跑。脚本会刷新 v12/out 和 v12/report.*，不会改动锁定预测。图受空白节点和序列化顺序影响，核验同构与查询行，执行耗时也会变化。

- 预注册见 ../PLAN_v1.2.md。select_sample.py 仅供空白目的目录的一次性导入，参数为只读上游路径。screen.json 由 python v12/screen.py 上游路径 输出文件 复查锁定对象，含模板在内 375 个 Markdown 的原始 Git 对象号、标题路径与短时线索。它是事后复核索引，短时窗口有局部时间与估算误命中，人工核读导语和分支，不作为自动标签。仅使用上游原文，许可见 ../data/LICENSE.HowToCook。
- 锁定顺序为 select_sample、extract.py freeze、extract.py first-hold。首次固定后常规入口只用 check，校验锁链和两组预测。开发时知道选样标题、开发原文和部分候选导语，通用词典含可能见于留出的词，不主张盲测。不得用 edits.txt 或 g 的材料更新自动快照。edits.txt 从左至右为编号、删除的行号和名称、补入事件、替换器具、剔除步骤行、直接边链、裁决说明，- 表示不变或无项。问号开头说明未解决选项或冲突阻止清单闭合。边按原文行号连接，取明确依赖的保守子集。台账 corrections.json 保留 before、after、相关原行、星级、时间、人数、关系和依据。规范名与量单位的评分口径以盲包为准。半自动步骤不代替逐菜原文审校。
- v12/extension.ttl 通过本地 catalog 导入旧营养模块和核心，run.py 只展开本地导入，保留单一本体头。out/extension-flat.ttl 为展开 TBox。out/base.ttl 复用旧 24 事实并加入 30 篇和控制层，out/knowledge.ttl 仅为正向配料增量，out/full.ttl 合图。out/inferred.ttl 是 Extended 推理查询视图，HermiT 新增类见 checks.json，属性路径补齐另见 *-relations.json。SHACL 由原形状与 shapes.ttl 合用，控制层另查摘要、行号、来源、叙述和投料。CQ1–6 重用 ../tests/queries 及 ../tests/gold/parameters.json 的只读查询参数，行格式见 ../scripts/queries.py。旧回归的目标来自 ../reports/cq_diff.json 的 actual，未将 expected 当作训练数据。新查询在 queries/，out/base.json 和 extended.json 收齐各次结果。summary.json 以 Extended 相对 Base 记录分类增减和行变更，transitions.json 含 CQ1 全部轨迹，compounds.json 逐复合节点，scenarios.json 单独模拟产品选择，thermal.json 存技术需求、配置和逐条证据。
- sources.tsv 为可交接的外证，sr.json 为 FDC 最小数值快照。可从 N01 取得官方 CSV ZIP 后用 python v12/usda.py 原始ZIP 输出.json 抽取，在相同档案下与 sr.json 比较，切勿把 ZIP 或二进制放进版本库。营养字段按每百克计，质量边界乘对应值除 100 后相加，取原文入料一批。水包括工艺水，默认白糖和糖用粒糖近似，普通牛奶以全脂、淡奶油以重奶油、黄油以无盐、蔬果以相应生可食部代理；带皮损耗、吸收、剩余和加热变化未知。份量上下界是 USDA 指定记录的举例，不能视作总体置信区间。contributions.json 含原行、食品编号、单位、换算、四项贡献与遗漏。只有 complete 表示本次建模投料均可折算，partial 仅已知小计，none 没有数值。
- 第一次只交 review/blank_v1.2 目录。A 阶段提交独立另存的 annotations.json 和元数据，外证 B 阶段再交 sources.tsv 和 sr.json，另存 evidence_review.tsv 按证据编号核对版本、适用性、原料身份、设备模式和数值。原文评分单独运行 python -B v12/score.py 参考文件路径，输出 JSON 到标准输出，默认无参仅 PENDING。模板空集、重复键及无效行拒绝。未写入 review/g_v1.2。不把 A 用于 B 之前的调参。

## 阶段 A 与复核后的图

本地提交 aeed5a4 按授权逐字节纳入 g 封存的七份原件。放在 review/g_v1.2/ 下的 annotations.json、evidence_and_disputes.json、disputes.md、meta.json 按 phase_a.py 的四个 SHA-256 核验。重建先完成图、推理和查询再进入阶段 A。无参单独评分显示 PENDING，正式整套重建要求全部七份文件在位。缺件、版本或原文行不一致时，阶段 A 失败，不自动调整摘要。阶段 B 审的是原始 8ce79fa，修订版另待终审。

~~~powershell
python -B v12/score.py review/g_v1.2/annotations.json
python -B v12/phase_a.py
python -B v12/report.py
~~~

上述命令复用已有图和查询，不触发推理。首条只向标准输出发出锁定计分器的结果。第二条检查封存、逐行证据和三份外证输入摘要，调用同一评分器，再以主键连接独立核对每个分组、字段、分子分母及差异行。仅 v12/lock/dev.json 与 hold.json 参与预测侧。输出 out/ai.json、ai_metrics.tsv 和 ai_errors.tsv。errors 中两侧数组是键外的附加字段，[] 表示键存在、无附加列，null 表示该键在对应计分集合缺席。量和单位各自只计非空，联合按含空串的完整元组。最后一条重排报告，执行日志由整套入口记录。

out/ai_recipes.json 单列复核层与 A 逐篇分歧，不算作原始抽取成绩。before_A.json 是从 8ce79fa 的 out/base.json、extended.json 和 corrections.json 的 after 项抽取的快照。out/post_A_changes.json 对照该快照列出修订前后两次图查询的所有行增删、复核修改、估时与整菜声明。约数、区间和冲突时长不作为快手证据。R35 仅数量有争议，L27 已明确四种食材身份。R46 的整菜声明在直接投料以外单独建模，declared.rq 只补充动物来源冲突，不能借此关闭商品配方或排除其他风险。留出篇的这些复核均发生在看到 A 之后。评估层不写回 g 文件。

## B 的核验与复跑

phase_b.py 核验 review/g_v1.2/phase_b_review.json、phase_b_review.md、phase_b_meta.json，连同 A 四件核对七个摘要。original_8ce79fa/ 逐字节保留 B 的三份输入。工作版 sources.tsv、standards.tsv、sr.json 和 evidence_review.tsv 是输入，重建不会生成、清空或签署审校表。59 行原键中 g_method 与 g_result 区分 g 的检索、抽检和未直取，reviewer 及 x_method 为执行方 AI 补核。B06 直达待核。新增 K11 的核验在 standards.tsv 单列。decisions.tsv 逐项对应 B 建议与测试，out/audit_b.json 含封存摘要与设备变动。commit 8ce79fa 保留旧版图及全部结果。

用 python -B v12/phase_b.py 单独复算营养向量、校验证据和原始评分表摘要。它复用当前查询结果。若想从源包复检，可把 N01 的 ZIP 置于忽略目录 .tools/sr.zip，运行 python -B v12/usda.py .tools/sr.zip .tools/reextract.json，再用 Get-FileHash .tools/reextract.json,v12/sr.json 逐字节比较。下载不是常规重建步骤。

### 已冻结口径的事后澄清

- 总耗时按 v1.1 §4.3。一般或一般初学者限定典型场景或人群，R25–26 L3、R27 L5 仍有完整无冲突的单值总分钟。预计、约、大概等修饰时间的表述仅作估算（R37、R49）。范围、模糊数、工序耗时、未覆盖备料等待或存在明显冲突均不提升为明确单值。这是复核裁决说明，未修改抽取规则锁。R37 为四个 A 提名中唯一只差明确时长的纯素候选。
- CQ3b 的斜杠表示替代，加号要求并行，其余逐个必需。无热加工 N/A_NO_HEAT 单列并附原文非热器具。热水、开水是备料条件，配置未提供 readyInputs 时返回 U，不从微波功率推出已备水。明确主动煮制仍需对应通路。R46 L13 允许无上下火，L28 热风只是候选替代。R35 L28 的焖编码表示盖上续煮的能力需求。R42 L39 与 L48、60 冲突，实际蘸汁按操作计，是否用蚝油未知，不据缺席排除。
- CQ7 标记 water_salt_only_partial、singlePortionProxy、portionSpecs、processWater、ediblePortion、sourceAnomaly。上下界只反映数量和已列规格。K01 正向成分不推出大豆小麦过敏原关系，hasAllergen 的应用范围仍限花生和虾。

## 报告独立一致性核查

完整重建成功后执行 python -B v12/verify_report.py。该只读脚本从 HTML 提取表格，独立对照 Markdown、原始评分表 21 行、15 个处理记录、全部证据链接、旧 24 查询快照、54 行状态与覆盖数、图检查退出码和运行日志。报告内的实现号指生成器和修订规则所在提交，交付版本使用包含报告和结果的后续提交。执行日志中的计时与本地时区随运行而变。

# 独立复算 v1.2

在仓库根目录以 PowerShell 7 运行。准备 Python 3.12、原 requirements.txt、Java 21 和 ROBOT 1.9.11。沿用 v1.1 README 的依赖安装段，不运行旧 rebuild.ps1。将 python、java、robot.cmd 放在 PATH，robot.jar 和包装器同目录，或将它们置于本工作树 .tools/。ROBOT 的 SHA-256 有硬检查。允许只读复用同一版本工具目录。不设置 PILOT，不启用 Python -O。Windows 下所有命令使用 UTF-8。

~~~powershell
$env:PYTHONUTF8='1'
python -B v12/rebuild.py
$LASTEXITCODE
~~~

重建只需已提交材料和上述环境，离线复用核心、旧实例和 24 篇发布快照。需要几分钟。工程成功退出 0，失败非零，独立 AI 对照和 v1.1 正式验收另列。日志在 v12/out/execution.json、checks.json。旧 65 项用 SHA256SUMS 逐项复制到临时目录运行，旧测试有写日志的副作用，请勿直接对发布目录跑。脚本会刷新 v12/out 和 v12/report.*，不会改动锁定预测。图受空白节点和序列化顺序影响，核验同构与查询行，执行耗时也会变化。

- 预注册见 ../PLAN_v1.2.md。select_sample.py 仅供空白目的目录的一次性导入，参数为只读上游路径。screen.json 由 python v12/screen.py 上游路径 输出文件 复查锁定对象，含模板在内 375 个 Markdown 的原始 Git 对象号、标题路径与短时线索。它是事后复核索引，短时窗口有局部时间与估算误命中，人工核读导语和分支，不作为自动标签。仅使用上游原文，许可见 ../data/LICENSE.HowToCook。
- 锁定顺序为 select_sample、extract.py freeze、extract.py first-hold。首次固定后常规入口只用 check，校验锁链和两组预测。开发时知道选样标题、开发原文和部分候选导语，通用词典含可能见于留出的词，不主张盲测。不得用 edits.txt 或 g 的材料更新自动快照。edits.txt 从左至右为编号、删除的行号和名称、补入事件、替换器具、剔除步骤行、直接边链、裁决说明，- 表示不变或无项。问号开头说明未解决选项或冲突阻止清单闭合。边按原文行号连接，取明确依赖的保守子集。台账 corrections.json 保留 before、after、相关原行、星级、时间、人数、关系和依据。规范名与量单位的评分口径以盲包为准。半自动步骤不代替逐菜原文审校。
- v12/extension.ttl 通过本地 catalog 导入旧营养模块和核心，run.py 只展开本地导入，保留单一本体头。out/extension-flat.ttl 为展开 TBox。out/base.ttl 复用旧 24 事实并加入 30 篇和控制层，out/knowledge.ttl 仅为正向配料增量，out/full.ttl 合图。out/inferred.ttl 是 Extended 推理查询视图，HermiT 新增类见 checks.json，属性路径补齐另见 *-relations.json。SHACL 由原形状与 shapes.ttl 合用，控制层另查摘要、行号、来源、叙述和投料。CQ1–6 重用 ../tests/queries 及 ../tests/gold/parameters.json 的只读查询参数，行格式见 ../scripts/queries.py。旧回归的目标来自 ../reports/cq_diff.json 的 actual，未将 expected 当作训练数据。新查询在 queries/，out/base.json 和 extended.json 收齐各次结果。summary.json 以 Extended 相对 Base 记录分类增减和行变更，transitions.json 含 CQ1 全部轨迹，compounds.json 逐复合节点，scenarios.json 单独模拟产品选择，thermal.json 存技术需求、配置和逐条证据。
- sources.tsv 为可交接的外证，sr.json 为 FDC 最小数值快照。可从 N01 取得官方 CSV ZIP 后用 python v12/usda.py 原始ZIP 输出.json 抽取，在相同档案下与 sr.json 比较，切勿把 ZIP 或二进制放进版本库。营养字段按每百克计，质量边界乘对应值除 100 后相加，取原文入料一批。水包括工艺水，默认白糖和糖用粒糖近似，普通牛奶以全脂、淡奶油以重奶油、黄油以无盐、蔬果以相应生可食部代理；带皮损耗、吸收、剩余和加热变化未知。份量上下界是 USDA 指定记录的举例，不能视作总体置信区间。contributions.json 含原行、食品编号、单位、换算、四项贡献与遗漏。只有 complete 表示本次建模投料均可折算，partial 仅已知小计，none 没有数值。
- 第一次只交 review/blank_v1.2 目录。A 阶段提交独立另存的 annotations.json 和元数据，外证 B 阶段再交 sources.tsv 和 sr.json，另存 evidence_review.tsv 按证据编号核对版本、适用性、原料身份、设备模式和数值。原文评分单独运行 python -B v12/score.py 参考文件路径，输出 JSON 到标准输出，默认无参仅 PENDING。模板空集、重复键及无效行拒绝。未写入 review/g_v1.2。不把 A 用于 B 之前的调参。

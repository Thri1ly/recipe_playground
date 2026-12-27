# 食谱本本地重构与验收记录

> 这是首轮历史记录。请以[第二轮验收](ROUND2.md)为准，其中补充了共用步骤保护、旧库重放、最新计数和同机测量。

## 范围与取舍

本地分支 Thri1ly/recipe-lean，基线 ea24fc6557e1a0cf328cb19db788ecb7d7b4b9ff。原始分母保持不变，未修改冻结证据、历史测试、全局设置、其他工作树或真实用户库。逐文件清单和规则见 [审计说明](AUDIT.md)、[起点](before.csv)、[终点](after.csv)、[分类合计](totals.csv)。

**尚未达到减半目标，暂不放行试用。** 在 290ef2f 统计，主指标 13,396 → 13,447 行，增加 51 行（0.38%），距 6,698 行还要减少 6,749 行。冷稿预览中位数缩短 33.5%，周排读取缩短 64.4%，确认到列表可见基本持平。计数终点是代码提交，报告、截图和本轮结果文件在之后单独提交。未启动 8757 常驻演示。

协调方独立复验发现 c7efbf0 仍会漏掉同句必选鸡肉熟制步骤，可能将 900 秒变为 0 并提前完成，还有黄瓜生食误归木耳的反例。根据后续指示等待专项增量，不在此分支重复实现。下文中的通过项均不代表这两例已排除。

| 分类 | 有效行数 | 字节 | 词元 | Python AST 语句 |
| --- | ---: | ---: | ---: | ---: |
| 主指标 | 13,396 → 13,447 | 807,704 → 811,224 | 198,603 → 198,758 | 10,295 → 10,365 |
| 在线 | 6,156 → 6,238 | 364,998 → 369,374 | 94,475 → 95,066 | 3,697 → 3,775 |
| 离线、构建和工具 | 6,874 → 6,843 | 414,736 → 413,880 | 95,623 → 95,187 | 6,598 → 6,590 |
| 规则和查询 | 366 → 366 | 27,970 → 27,970 | 8,505 → 8,505 | — |
| 测试 | 3,119 → 3,239 | 169,406 → 176,015 | 43,754 → 45,054 | 2,997 → 3,100 |
| 含测试全仓代码 | 16,515 → 16,686 | 977,110 → 987,239 | 242,357 → 243,812 | 13,292 → 13,465 |

逐文件净减少合计 265 行，净增加合计 316 行。工具中新增计数 52 行、同机采样 59 行，另有共享启动配置 15 行。木耳修复的在线净增 109 行，其他在线改动合计净减 27 行。以上均已计入。前端 1,755 → 1,751，静态投影之外保留了四页和移动交互。合并逻辑带来维护与速度收益，仍未带来整体代码量下降。

**剩余成本。** 起点单是非在线代码就有 7,240 行。按 SHA256SUMS 绑定、v12/、路径匹配 drill|browser|verify|bench|audit|evaluate|diagnos|replay|compare|measure 的顺序互斥归组，分别为 1,406、1,563、2,706 行。前一组含 181 行规则。若保留这三组、其余 185 行规则及 1,380 行重建等工具，即使在线完全重写为零仍超目标 542 行。若保留前三组和余下规则不变，在线与其他工具合计仅有 838 行预算。此为约束量级估计，不是不可压缩性证明。未发现可直接删除的等规模孤立实现。可继续逐场景提炼旧演练中的页面定位、时间判定与导出核对，分拆校验历史数据与现行投影的差异，并为每个旧命令建立独立行为对照。要消除大批历史实现，还需要解决冻结摘要与同时保持独立重建、旧命令和原始验收场景的冲突。未移走历史脚本，也未通过修改分母或改写测试取得减量。

### 改动路径

- 合并只读 RDF 视图。目录、分类和扩展图按引用组合，属性查询在每个视图内按主语缓存，最多 8192 项。投料一次读类型，避免逐类扫描。旧的全量路径仍可用，公共断言受到个人图影响时回退。只有所有限制都为空才能走无需逐项取证的路径。
- 复用来源、版本、步骤、食材集合和周排静态字段，保留实时厨房条件、数量、整周同名异配方检查和保存版本检查。前端复用服务端标签与旧餐位转换，按菜号索引。服务端合并预览和派生锁、只读事务及静态资源路由。
- 首稿先核对完整 NT 和分区，再让独立的 SHACL、ROBOT DL 与 HermiT 分类并行。仍逐项验收，任一失败不签发凭据。CLI 实例查询和全量验证保留。提交时重核内容、版本、环境和权限。原预览凭据上限 32，存活 600 秒。
- 复用演示环境、临时服务、浏览器上下文和已有服务的进程核对逻辑。保留历史端口、用途和特定菜数的演练约束。目录历史审计显式选择原 54 菜范围。保留旧版无营养断言并增设现行营养审计入口。
- 保留 168 道图文、1707 个目录条目和面向 SQLite 的兼容逻辑，未改静态知识或图片。全仓按类别及扩展名统计，other 包含数据、文档、证据和生成物。全部手写工具计入主指标。新增选料模块归在线，此分类扩充回算基线 CSV 内容逐项一致。

## 如何复测

使用本分支本地 Python 3.12.13、requirements-v13.txt、pytest 9.2.0、psutil 7.2.2、Playwright 1.66.1、Chrome 159.0.8154.113、Java 21 与校验过的 ROBOT 1.9.11。本机 PowerShell 样例须在本分支根目录运行，另备同版 .venv、.tools/robot.jar 和 robot 命令。每次换新目录，避免复用旧库、旧图或浏览器输出。下列版本指 Git 对象，HEAD 对应报告提交时的版本。

~~~powershell
$root=$PWD.Path
$env:PATH="$root/.venv/Scripts;$root/.tools;$env:PATH"
$env:ROBOT_JAR="$root/.tools/robot.jar"
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:TEMP=$env:TMP="$root/.tools"
python scripts/size.py ea24fc6 > .tools/recount-before.csv
python scripts/size.py HEAD > .tools/recount-after.csv
foreach ($rev in 'ea24fc6','HEAD') {
    $dir=Join-Path $root ('.tools/repeat-'+[guid]::NewGuid())
    git archive --format=tar $rev -o "$dir.tar"
    python -c "import tarfile;tarfile.open(r'$dir.tar').extractall(r'$dir',filter='data')"
    if ($rev -eq 'ea24fc6') { Copy-Item scripts/bench_notebook.py "$dir/scripts/" }
    Push-Location $dir
    $env:PYTHONHASHSEED='7'
    $env:RECIPE_INFERENCE_FAST='1'
    foreach ($round in 1..3) { python -m scripts.bench_notebook >> "$dir.jsonl" }
    Pop-Location
}
~~~

停止其他重负载任务后串行计时。两版同一驱动，每轮重建进程和临时回环库，服务会话可用为启动结束。首次请求检查 168 篇照片标志，随后按固定顺序分别解析、预览、确认番茄汤与土豆丝，再预览含未知配料的新稿，检索、排 2026-12-28 周、读周和 12 月 29 日晚餐采购与备菜。每稿均断言 SHACL、DL、一致性和不可满足类。visible 从提交到再次读取列表确认已出现，含提交耗时，不含 DOM 绘制。工作集峰值来自 Windows Python 进程，不含 Java 和 Chrome。三次为小样本，未控制系统文件缓存、功耗或调度，未以小幅变化推断显著性。

## 同机测量

[基线原始数据](baseline.jsonl) · [中间轮](intermediate.jsonl) · [优化后原始数据](after.jsonl) · [包含范围与散列个数的全表](performance.csv)

三轮中位数，时间为毫秒。基线 ea24fc6，中间轮 e279cdb，优化后 c1661de。中间轮首次读取菜谱中位数 526.66 毫秒，发现投料类型查询重复后改为单次取集合，重测三轮。290ef2f 随后只处理演示环境和未用导入。未把并行运行回归时的 Chrome 时间混入表中。

| 操作 | 基线 | 优化后 | 缩短 |
| --- | ---: | ---: | ---: |
| 服务就绪 | 6,121.23 | 4,625.92 | 24.4% |
| 首读菜谱 | 365.49 | 346.09 | 5.3% |
| 冷稿预览 | 43,837.62 | 29,165.84 | 33.5% |
| 热进程第二篇新稿 | 5,121.83 | 4,035.20 | 21.2% |
| 第三篇待核新稿 | 4,943.29 | 4,581.97 | 7.3% |
| 冷稿确认到列表可见 | 289.68 | 288.59 | 0.4% |
| 第二篇确认到列表可见 | 300.21 | 298.46 | 0.6% |
| 食材目录检索 | 4.06 | 3.56 | 12.3% |
| 找鱼菜 | 18.87 | 7.31 | 61.3% |
| 过敏条件检索 | 307.63 | 216.40 | 29.7% |
| 无条件推荐 | 108.80 | 12.26 | 88.7% |
| 生成 14 餐含采购和营养 | 345.20 | 176.35 | 48.9% |
| 重读整周 | 278.27 | 99.04 | 64.4% |
| 本餐采购 | 222.78 | 53.02 | 76.2% |
| 智能备菜 | 287.34 | 108.53 | 62.2% |
| Python 峰值工作集 MiB | 438.0 | 386.1 | 11.8% |

第二篇单独确认 250.18 → 251.72，解析 2.82 → 2.86 毫秒，均略慢。冷稿到可见和过敏检索各有一次长尾，分别达 556.25 和 504.34 毫秒。未验证 JVM 并发的总峰值内存，低内存设备仍需单独观察。

**输出差分。** 对排序 JSON 将独立 64 位小写十六进制串替换为固定占位后计算 SHA-256。除备菜外各步骤六轮散列一致，散列不证明动态标识字段等价。备菜有按每次排餐实例生成的投料绑定，profiles 的键顺序随之变化，六轮散列各不相同。另用两版各一份空库生成同一周，将每个 binding 替换为原 usage 后重新排序再比较，差异集中在 knowledge 增加 omitted、skipped，以及 C9d5b2964d96a 的替代湿木耳 u2 被归入 omitted 并移出执行档案。此检查未带个人样例，原始数据在本机 .tools/prep-start.json、.tools/prep-finalcheck.json。

## 回归和可复验边界

[本机验收输出节选](validation.txt) · [截图](screens/)。独立 git archive 导出后运行，不加载其他工作树的应用代码。原有 325 项全部保留，含 tests 65、v12 56、corpus 20、pantry 3、v13 59、v14 122。新增 v13/test_lean.py 4 项和 v14/prep/test_optional.py 42 项。按阶段和模块分组，合计 371 项全部通过，无跳过。下表描述实际运行版本，并非最终单一提交的一次性全量通过记录。

| 导出版本 | pytest 参数 | 结果 |
| --- | --- | --- |
| 8f73c10 | tests v12 | 121 通过，49.67 秒 |
| 8f73c10 | v13/test_roundtrip.py corpus/test_realize.py v13/test_negatives.py corpus/test_incremental.py | 6 通过，318.42 秒 |
| 60348bd | v13 pantry corpus v14/test_week.py v14/test_lab.py，逐项 --ignore 上一行四个文件 | 122 通过，351.74 秒 |
| e279cdb | v14/prep | 122 通过，35.85 秒 |
| c1661de | v13/test_lean.py v13/test_catalog.py v13/test_risk.py v13/test_stage2.py v13/test_receipts.py v13/test_web.py corpus/test_food.py corpus/test_final.py v14/test_week.py | 79 项复测通过，124.89 秒，不重复计数 |

入口为 python -u -m pytest -p no:cacheprovider -q --tb=short。主组、备菜组、复测有 TestClient 使用 httpx 的弃用告警。CLI 实跑 Skill 的 fish.json 与 variant，覆盖实例推理、预览和确认。覆盖快照切换、过期、容量、版本、配置、错误回滚、重启、并发消费和增量关闭回退。新增 8192 项上限与跨快照并发检验，以及 SHACL、DL、HermiT 三项各自失败阻断。另对内存与 SQLite 两种凭据各签 33 个，最老被淘汰，8 个并行请求只有一次成功消费最新凭据，余下 31 个仍可用。

### 浏览器、旧库和启动

以下均用隔离目录，Chrome 桌面 1440×1000 和触屏模拟 390×844。完整原始输出在本机工作树 .tools。以导出后的项目根目录运行，传入未存在的绝对输出路径。

- 8b5df5b 的 python -m v14.verify_dashboard <out> 通过四页、锁餐、营养与导出 465 条投料、派生、过敏、单菜旧库与重启检查。截图目录 dashboard-shots。见 [桌面](screens/dashboard-desktop.png)、[手机](screens/dashboard-mobile.png)、[派生](screens/dashboard-lab.png)。
- 84ac655 的 python -m v14.verify_shopping <out> 通过本餐采购、入库、两标签旧请求拒绝 422、重启及风险限制。目录 shopping-shots，见 [已入库](screens/shopping-recorded.png)。
- bc6adc0 的 python -m scripts.bench_browser 在真实 Chrome 完成录入、编辑、检索 1707 目录中的别名、手选两菜、派生保存，三个流程的 preview 和 confirm 均 200。详见 journey.log。
- e279cdb 的 python -m v14.prep.verify <out> 通过跨周、撤销、分装、换菜、单灶双灶、第二标签同步、重启保留和过敏变更后拒绝旧标签等。目录 prepui-shots，见 [手机备菜](screens/prepui-phone.png)、[拦截](screens/prepui-blocked.png)。
- 仅将 c7efbf0 相对 ea24fc6 的五个备菜实现和新增测试适配入库。另用该提交独立核验脚本 v14/prep/verify_optional.py 在两份临时导出中对照。先用 ea24fc6 的正式预览、确认路径执行 python -m v14.prep.verify_optional <out> --capture，再在 e279cdb 去掉 --capture 指向同一输出目录。旧版可错误勾选 L6 和合并组，新版对午餐及晚餐的旧版本、步骤和合并组均返回 422，保留无关已备份数 0 和 1，撤回后旧任务仍被拒绝。可选与必选、局部否定不代替熟制和已知混合句各有测试。目录 optional-ui，含 desktop-stop.png、desktop-omit.png、phone-stop.png、phone-omit.png。该外部对照脚本不属于应用依赖，未复制他人的演示证据。
- notebook.ps1 -Demo -Port 18767 的 start、status、restart、GET 和 stop 已正常完成。290ef2f 的托管分支用 corpus/demo.ps1 start -Port 18750，核对 168 篇、桌面与手机各 14 餐位后只停止了该演示。旧 browser_drill、lab_drill 脚本直接运行 --help 正常，复用的 managed 连接经过实际验证。未逐一执行要求历史 54 菜环境的每个演练分支。

### 离线和冻结快照

1. 两版逐项核对 SHA256SUMS 的 260 个文件，都只发现 .gitignore 和 README.md 与冻结摘要不同。verify_snapshot.py 均先在 .gitignore 失败，依赖它的 v12/rebuild.py 全链因此未通过，未改冻结摘要，也未用旧版重建代替新版结果。
2. python v12/extract.py check 与 python v12/verify_report.py 通过，报告 60,384 字节、297 行、30 个链接。发布图重建的重复字节比较和损坏图拒绝由 corpus/test_release.py 覆盖。
3. python -m pantry.verify 在 bc6adc0 复核旧 54 菜目录范围，42,686 条目录、68,620 条合图通过 SHACL、DL 和一致性检查。python -m v14.prep.build 重建 1,117 条及 80 份档案，DL、HermiT 通过，handling.ttl 与 cards.tsv 字节一致。
4. python -m corpus.verify_timed 沿用历史的补充菜无营养断言，与现有 114 篇的营养覆盖冲突，原版及优化版均失败。e911fed 新增 --current 后显式验证现行营养，97,033 条完整图、三类查询 7/15/4 与历史原始整图查询结果一致，耗时 118.67 秒。没有改动原始断言或证据。

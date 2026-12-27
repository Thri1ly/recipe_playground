# 三餐小记 v1.4 中期复核 · 周计划与采购单

2026-12-26，分支 `Thri1ly/recipe-v1.4`。本地的 `Thri1ly/recipe-web-mvp` 和 `origin/Thri1ly/recipe-web-mvp` 均指向 `1ceda03b943b8dc4e888c92c6c7d23320103d314`。只从已有 Git 对象导出历史版本。未操作远端、一期服务或真实用户库。新功能入口为 `/#week`，本轮截至第一段。

## 多菜增量

在 `7b5b0ad` 上更新。试用入口与启停见[使用说明](README.md)。新版使用 8742、独立试用库和原有本机访问限制。[试用入口截图](evidence/multi/entry.png)及[四页核对和脚本摘要](evidence/multi/live.txt)来自只读试用检查。以下写入操作均使用临时库。

- [周计划测试](evidence/multi/tests.txt) 15 项通过，包括旧单菜记录、个人菜改版与删除、过期写入、重复校验、多菜重排和采购营养。可运行 `.venv/Scripts/python.exe -B -m pytest -q v14/test_week.py`。
- 8862 的 [Chrome 演练](evidence/multi/browser.txt)覆盖桌面和[手机触摸视口](evidence/multi/mobile.png)、锁餐重启、单换与[过敏原未知](evidence/multi/conflict.png)。两人周一午餐选清炒花菜、西葫芦炒鸡蛋和老干妈拌面。[三道菜](evidence/multi/three.png)的[导出](evidence/multi/three.txt)有盐 9 g、待核 9 项。移除中间一道后，[两道菜](evidence/multi/two.png)的[导出](evidence/multi/two.txt)有盐 3 g、待核 5 项。水均为 3050 ml。已知热量由 275–386.7 降到 8.9–13.4 千卡，投料覆盖由 8/16 变为 4/10。最后一道移除后采购清空，54 篇食谱仍在。
- 8863 用一期存档 CLI 构造旧库，加入个人菜和公开菜，再移除公开菜，原食谱与厨房表未变。8864 用 `7b5b0ad` 的规划代码生成单菜锁餐，读取时原记录未变。解锁追加两道，刷新后顺序保留。登记花生过敏后，[同餐一项通过、一项未知、一项冲突](evidence/multi/partial.png)，[导出](evidence/multi/partial.txt)仅含通过项，覆盖 2/2。[实测记录](evidence/multi/legacy-week.txt)

## 快速复现

在这个工作树根目录用 PowerShell 7。示例采用新端口和新的 `.tools/demo-8824`，不要省略 `-Demo` 或 `-Port`。本机已备独立的 `.venv` 及 `.tools/robot.jar`、`robot.cmd`。若示例目录已存在或端口被占用，请全程换一个空闲端口。服务仅监听本机。关停会保留演练库以便重启核对。

~~~powershell
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$py='.venv/Scripts/python.exe'
$port=8824
pwsh -NoProfile -File notebook.ps1 start -Demo -Port $port
$base="http://127.0.0.1:$port"
(Invoke-RestMethod "$base/api/recipes" -NoProxy).rows.Count
(Invoke-RestMethod "$base/api/weeks/2026-12-28" -NoProxy).settings
"$base/#week"
~~~

浏览器打开打印出的地址。任选日期会回到所在周的周一。默认 2 人，每日午、晚两餐。想核对固定例子可先运行桌面演练，它要求这周尚未保存。脚本核对 Demo PID，会写入演练档案与周计划。新截图、导出文件和重启比对用的响应只放在 `.tools/multi-evidence/`。先后两段使用相同端口。

~~~powershell
& $py -B v14/browser_drill.py before --port $port
pwsh -NoProfile -File notebook.ps1 restart -Demo -Port $port
& $py -B v14/browser_drill.py after --port $port
pwsh -NoProfile -File notebook.ps1 stop -Demo -Port $port
~~~

手工检查时，在“我的厨房”填食盐、清水、鸡蛋、蒜。选择 2026-12-28，人数 3，安排一周。移除周一午餐的自动安排，手选 R02 清炒花菜，追加 R22 老干妈拌面并锁餐，晚餐换一道，再保锁重排。展开水可核对周一 50 ml 和 1000 ml 各乘 1.5，以及 1 升乘 3，合计 4575 ml。全周合计另有其他餐的用水。点菜名核对原文，点核查结论查看选入时的分数。手机在“每日安排”和“采购单”间切换。导出为带日期、餐次、食谱编号、行号、原量与份数依据的 UTF-8 文本。

## 判据与边界

- [计划与复核](planner.py) 从共享 Library 和图谱取个人与公开食谱。忌口与过敏原一经填写始终核查，禁用厨房时按公开结论，库存和自家声明停用。启用“厨具齐全”需要已启用档案、可用且完整的方案，工作日上限只看已核总时长。未勾选时不强制设备，不填上限不筛时间。库存只影响偏好。排除计数按原因统计，可重复计数。证据不能证明成品安全。
- 默认保留锁餐和多菜餐，再按日期和餐次顺序逐位择优。荤、蔬、汤、主食起分 12，糕点饮品与调料 -60，其余 0。同类每次 -4，相邻同类 -6，明确份数 +4，已有和共用每种分别 +3、+2，各限三种。共用忽略盐、水及普通油。同一菜品按图上的 Dish 或个人对齐名称归组，每次 -100，相邻 -10000，原位同菜 -40。平分按日期餐次、重排轮次和编号的稳定摘要决定。自动规划允许候选不足时重复，单换排除本餐已有的所有食谱，不同餐可重复。类别只用于轮换，蔬菜类不代表严格素食。评分是选入时的记录。
- [持久化](../v13/store.py) 按周一保存，首次写入增加 `weeks` 表。读取不迁移。每次读取、操作和导出前重新取档案、食谱及计划，事务写入时核对快照。过期请求需刷新。改档案或设置会重查全部餐位，删菜、同编号内容改变或规则版本更新会显示待处理。锁餐不会自动被替换，先解锁再编辑。仅冲突菜不计入汇总。取消含锁餐的餐次会被拒绝。其他标签页或 CLI 改动需刷新当前标签页查看。
- [采购与营养](shopping.py) 只按单值 `servingSize` 缩放。54 篇中 15 篇为确定份数。按原料 IRI 和量纲合并，仅换算 g/kg、ml/L 及对应中文单位。区间、条件量、定性、计件、可选、缺量或份数不确定均保留原方单列。同名库存只标记，未减量。采购只反映图中已建模投料。热量复用冻结的投料贡献上下界，按人数合计，单列覆盖和遗漏，未计烹调损耗。整日无可用依据时显示未知。个人菜通常缺明确份数、完整设备方案、总耗时和营养贡献。
- [API](../v13/web.py) 使用 `GET /api/weeks/{YYYY-MM-DD}` 和同路径 POST，日期须为周一。写操作沿用本机会话令牌和 JSON 限制，需携带最近一次响应的 `revision`。`generate` 与 `apply` 可带 `settings`，前者保留锁餐与多菜餐，后者保留所选餐次并复核。移除有菜的餐次还需 `confirm_drop: true`，有锁餐则拒绝。每周 1–50 人，早餐、午餐、晚餐可多选，时间上限 1–1440 分钟。
  - `lock / unlock` 传餐位 `slot`，如 `2026-12-28/午餐`。`add`（兼容 `pick`）、`remove`、`swap`、`recheck` 再传食谱 `key`，分别追加、移除、自动换菜、重新选用当前版本。重复、指定菜不存在或锁定时拒绝修改。未传编号的 `swap` 可用于空位或单菜餐，旧 `clear` 仅允许空位和单菜餐。
  - 每个 `slots[]` 的 `dishes[]` 按选入顺序返回 `key/title/reason/valid/errors`，餐位上的 `key/title/reason` 兼容返回第一道。餐位 `valid` 要求非空且全部通过，`days[日期].valid_dishes` 统计实际计入的道数。SQLite 沿用 `weeks` 表，旧单菜记录只在下次成功保存该周时转为整餐锁和有序菜品列表。请勿用旧程序写入已升级的库。
- 一期修正覆盖复合料 `originStatus`、洋葱对应 `onion`，以及烤鱼是鱼菜且非汤类的推理反例。发布图 SHA-256 `667cdf33cf6af2fe0b9438fd961cd5c3094ab86670df2b2e1110dba0e68ac934`。无改动到旧评测、语料、金标和审校状态。

## 中期历史验证与证据

Windows 本机，CPython 3.12.13、Java 21.0.13.1、ROBOT 1.9.11、HermiT 1.3.8.1099、FastAPI 0.168.5、pytest 9.2.0、Playwright 1.66.1、Chrome 159.0.8154.113。手机为触摸视口模拟，未接实体手机。TestClient 有一条 httpx 弃用提醒。没有上传、部署、开 PR 或开展第二段。

| 分项 | 实测结果 |
| --- | --- |
| [历史复算日志](evidence/legacy.txt) | 仅在 19af4cb 的临时 Git 导出内执行旧 rebuild。65 项本体、56 项发布测试，首尾快照均通过。日志内 isolated 指旧脚本是否另套子目录。 |
| [一期回归日志](evidence/v13.txt) | 33 通过，含 catalog 2、ingest 23、negatives 2、risk 1、roundtrip 1、web 4。SHACL、DL、HermiT 实跑，9 个负例与基线合图 26600 条，无鱼汤。 |
| [本期测试及相关 Web 回归](evidence/weekly-web.txt) | 新增 12 项通过，另复查一期 Web 4 项。合计 154 项旧测试与 12 项新测试，未重复计数。含并发快照、冲突重查、单位、库存、营养缺项、旧库和个人菜替换删除。 |
| [桌面](evidence/desktop.png) · [导出样例](evidence/sample.txt) | 1440×980。实际 HTTP 与 Chrome 在 8816 完整跑通，跨年周、生成、手选、锁餐、单换、保锁重排、切周、导出、两旧页。3 人样例有 19 项可合计、72 行待核。 |
| [手机](evidence/mobile.png) · [清单](evidence/mobile-list.png) · [冲突](evidence/conflict.png) · [无解](evidence/empty.png) | 390×844。重启前后整份周响应一致。更改过敏原后 14 餐均失效，重排保留 1 个冲突锁餐，解锁清空后无解。恢复档案后 21 餐，工作日 15 餐均不超过 10 分钟。 |
| [旧库与个人食谱](evidence/personal.png) | 实测 8817。用 1ceda03 的原版 CLI 导入仓库公开鱼汤样例并保存测试厨房，预览和确认均通过三道校验，合图 26343 条。新版读取后原库未变，Chrome 手选并锁定昂刺鱼豆腐汤后仅新增 weeks 表，原两表逐字段比对一致。9 项全部待核，营养未知。 |

如要单独重演旧库升级，以下命令会拒绝复用已有的演练目录。原版 CLI 导出到系统临时目录，新版 Web 只连接指定的演练库。

~~~powershell
$oldPort=8825
& $py -B v14/seed_legacy.py --port $oldPort
if ($LASTEXITCODE -ne 0) { throw '请检查工具或改用新端口' }
pwsh -NoProfile -File notebook.ps1 start -Demo -Port $oldPort
& $py -B v14/browser_drill.py personal --port $oldPort
pwsh -NoProfile -File notebook.ps1 stop -Demo -Port $oldPort
~~~

在新环境先按 [一期依赖](../v13/README.md) 准备 `.venv`、Java、锁定的 ROBOT JAR，另装 Chrome 和 `playwright==1.66.1`。旧测试需要同目录的 `.tools/robot.cmd`，内容为 `@java -Xmx2g -jar "%~dp0robot.jar" %*`。不要直接在本工作树执行旧 rebuild 或写报告的旧测试。

~~~powershell
& $py -B v14/replay_legacy.py
& $py -B -m pytest -p no:cacheprovider -q -s v13 v14 --tb=short
git diff --name-status 1ceda03b943b8dc4e888c92c6c7d23320103d314 HEAD
~~~

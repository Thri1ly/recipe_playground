# 本地食谱本盘点

起点为 ea24fc6557e1a0cf328cb19db788ecb7d7b4b9ff。按单人本机、偶有两个窗口并发写入评估。读过 notebook 和 demo 启动、依赖、FastAPI、Skill 调用的 v13 CLI、读写事务、推理链、周排和备菜。追踪了动态 import、文档命令、PowerShell 和 subprocess。离线报告、浏览器脚本、测试逐入口盘点，未逐行审读历史报告或人工标签。

1. 预览有独立的整图、受守卫增量和实例查询分支。checks.reason 对同一份 NT 首次先等 ROBOT 再做 HermiT，后续已可并行。并发只适用于独立检查，必须验证两个结果。确认需重新绑定规则、工具、厨房、版本及一次性凭据。CLI 跨进程必须重验。
2. Catalog 在内存复制只读目录和增补图。Library、Planner 和 shopping 重复查询行号、份量、投料及用量。assess 在没有任何限制时也逐项取证。周清单单餐投影依赖其他餐的同名异配方判断，不能只读取一种食谱就合并。按快照共享静态事实，实时判定限制和数量。
3. 网页的草稿、派生校验锁和 JS 资源处理重复。verify_week、verify_dashboard 和 prep/drill 各维护临时回环服务器。scripts/bench_audit 仍断言 54，现有默认总数已是 168。保留入口并共用实现。
4. 根 rebuild.ps1 分 pilot/full 执行 00–04，v12/rebuild.py 还调用 verify_snapshot、独立旧测试、run、summary、两轮评估和 report。SHA256SUMS 绑定旧脚本和输出。v14/replay_legacy、seed_legacy 是历史输入工具，禁止在线依赖。不能按 import 缺失删除独立命令、测试驱动和旧版锁定脚本。发布前需分清已有的快照差异。

## 固定口径

scripts/size.py 按 git archive 逐文件统计。Python 用 tokenize 去空白和注释，保留文档字符串及多行字面量中的非空行，另用 AST 数语句。其他语言按非空非整行注释计，移除块注释，词元用单词或非空标点近似。在线为服务、CLI、前端及 notebook，手写规则与查询单列，其他非测试脚本全部计入，包括历史演练和本次工具。tests 目录及 test_*.py 单列。预生成报告 HTML、生成图、静态资产和数据只计字节。锁定 6,156 + 366 + 6,874 = 13,396 行，目标 ≤6,698，含测试 16,515。各文件见 before.csv。

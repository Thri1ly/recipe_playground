# 中餐扩库与四页看板最终执行报告

2026-12-27 · 本地分支 recipe-chinese-corpus · 第二段基于 5972dc5。新增 114 篇中餐和 114 个菜品，发布库可查 **168 篇食谱、164 个菜品**。四页共享发布库。新增食谱尚未核全投料，设置限制后符合要求的数量会减少，不能把检索命中当作过敏安全保证。

[食谱库](http://127.0.0.1:8747/#book) · [智能推荐](http://127.0.0.1:8747/#find) · [周计划](http://127.0.0.1:8747/#week) · [创新实验室](http://127.0.0.1:8747/#lab)

## 本机复验

任意目录用 PowerShell 7 执行。8747 已从独立工作树在后台启动，仅监听 127.0.0.1。当前 168 篇均公开，个人稿为 0。请在这个演示上只读试用。脚本核对受管 PID、起始时间和监听地址，重复 start 可识别本实例。

~~~powershell
pwsh -NoProfile -File "C:\path\to\recipe-chinese-corpus\corpus\demo.ps1" start -Port 8747
~~~

服务读本机相邻 recipe-v1.4 的 Python 环境及 ROBOT，使用本机 Java、FAST=1 和按端口分开的 .tools/demo-端口 数据目录。未连接个人库，未更动原服务或全局设置，未推送。完整复验命令见文末。

## 数据交付与差异

[可筛选清单及原链接](../index.csv) · [新增 RDF](../recipes.ttl) · [结构记录](../records.json) · [自写摘要](../recipes.txt) · [来源版本、作者和指纹](../sources.json) · [许可及未纳入站点](../SOURCES.md) · [候选和排除理由](../candidates.csv) · [投料对齐](../bindings.csv) · [原文行与卡片定位](../anchors.csv) · [锁定清单](../lock.json)

采集于 2026-12-26。按文件、正文小节或结构化食谱卡计数，其他站点和镜像的排查见来源记录。仅使用事实与自写摘要，未收原图。表中各排除列互斥。

|来源及署名|原始|同源或别名重复|空缺或冲突|操作风险待审|本轮未选|纳入并可查|
|---|---:|---:|---:|---:|---:|---:|
|[HowToCook 贡献者，Unlicense](https://github.com/Anduin2017/HowToCook/tree/060a7433067336951686c23c9c9c0cf0bc87a32b/dishes)|375|54|5|4|206|106|
|[xiongwilee/recipes 贡献者，未见独立许可](https://github.com/xiongwilee/recipes/blob/5e881f9d3b4cc61498e5869dfe4bc647c8082e5c/README.md)|30|3|3|0|22|2|
|[Maggie Zhu，Omnivore’s Cookbook，整篇未获再许可](https://omnivorescookbook.com/)|6|0|0|0|0|6|
|合计|411|57|8|4|228|114|

旧集 54 篇对应 50 个菜品，保留同菜多方。新增按来源及做法归为中餐 114、其他 0、未定 0，包含饮品和甜食，未推断地域。剔除同源路径与同菜别名后比对新新及新旧 12,597 对，规范食材和步骤双字集合的 Jaccard 均达 0.8 的有 0 对。阈值只能辅助判重。统计可用 [verify.py](../verify.py) 和[本次日志](full.log)复算。

- 新增模块 28,417 三元组，含目录的发布全图 **97,033**。一共 346 个实际步骤，114 篇都有方法，113 篇有厨具线索。明确份数 47、区间 13、未给 54，明确总时长仅 5，另有 95 篇带估时。未补造精确时间、营养或配方闭合。
- 1,106 条投料中，直接复用 708、配方隔离对齐 238，共 946 条，约 85.53%。按不同写法计为 175/282。定量 801、区间 72、定性 122、未知 111。[待核 160 条](../revision/pending.csv)含未对齐 136、歧义 24。其中 61 条有正向类别线索，仍保留待核身份。可选投料也能构成风险。另见[32 篇肉及水产原文复查](../revision/protein.csv)。
- [首轮报告](../REPORT.md)记录 1d88397 的 28,154 条新增三元组和 348 步。[中期报告](../revision/REPORT.md)记录移出两个非操作首步、七篇附注、去除误判的碗、补充风险证据和鲮鱼组件等。其后以当前 recipes.txt、sources.json、recipes.ttl、records.json、index.csv（含附注）与 lock.json 为准。第二段未再改食谱数据，保留 54 篇基准、金标、1,707 项目录和前两轮证据。中期[逐篇分类](../revision/articles.csv)用于历史对照，当前展示以新版分类规则为准。

## 四页如何试用

**食谱库**　每页 12 篇，共 14 页。上一页、下一页、跳页和回顶可用。到第 14 页开关详情后页码保留，实测滚动差不超过 3 px。改搜索或页签回到第一页。搜索“凉粉”精确标题在先，花生碎显示 5 g，小数及原文另保留。去掉重复副标题，改良稿标出底菜和建议来源。两个本地图标入口均正常。按 g 先前观测，桌面长页约 14,742 px，本轮桌面首页 1,801 px、手机 2,688 px，视口及字体会影响高度。

鱼虾海鲜 15 篇、蔬菜 31 篇。按形态和必选食材类别确定餐类，再用原方顺序估计主料角色。跳过水、清水、油、食用油、盐、虾皮和干贝，取前两项必选投料。鱼虾贝类需在汤或荤菜中，蔬菜需在蔬菜类中。包馅面食归主食。此法会漏掉原料排序靠后的主料，仍可用食材搜索查看。鱼香肉丝、韭菜盒子和只有可选瑶柱的排骨苦瓜汤未误入海鲜页。搜索“鱼汤”可见昂刺鱼豆腐汤、鲫鱼豆腐汤、奶白鱼汤和宋嫂鱼羹。

**智能推荐**　空白厨房下，素菜 12 篇，限投料完整且有锁定的蛋奶素推理证据，含纯素，可含蛋奶。单有蔬菜分类不够。荤菜 66 篇，必选投料含肉、禽、鱼、虾或贝类，包括汤和主食。快手 10 篇，按 QuickRecipe 取明确总时长不超过 20 分钟的食谱，排除估时及缺失值。更严限时优先。组合取交集，“快手素菜”返回 0，页面列出条件。

“花生过敏 想吃鱼”解析为必需鱼、过敏排除花生、未识别项为空。157 篇不符食材，1 篇冲突，其余 10 篇投料未核全，返回 0。“花生过敏”有 13 篇符合，未核全且风险未知而隐藏 124 篇。提示数仅统计通过前置筛选且因未知被排除的未核全食谱，冲突另计。禁忌原因去重并保留别名、必选或可选身份及行号。未支持的“对麻油过敏”要求确认。建议查看原方与复合料标签，补核厨房记录，页面不会自动放宽限制。

**周计划**　点空餐或已有餐的添加，切换类别并按菜名、食材过滤，可跨筛选选取、取消，确认一次加入同一餐。单换、锁餐、重核仍可用。服务端检查版本和已有菜，在副本逐项执行相同校验，一次提交。空列表、重复、过期、锁定、第二项不存在或触犯禁忌均拒绝，回读无半写。营养和采购只取有效菜。锁餐后更改厨房限制会重判，冲突或未知的菜从统计中剔除。

待核项按规范名折叠，同名再按食材标识区分配方。日期、餐次、菜名、食谱标识、原量、单位和出处逐项可查。显示组只索引原明细，导出仍逐条。2027-01-18 一周，临时库 170 篇、2 人、午晚共 14 餐，每餐一道，实测 47 行可合计、**88 条待核折成 50 组**，导出 135 行勾选项。不同周与不同资料会改变分组数。

**创新实验室**　可搜索底菜，按当前目标、厨房条件和时间分为可试搭配、条件受限及暂无依据。空库增甜可试 4 篇，其余 164 篇缺依据，全部可查。录入示例后 169 篇中增甜、去腥、解腻分别有 5、3、1 篇可试。受限和缺证时不生成建议。

在独立临时库录入[清炖牛肉汤](../../v14/beef.txt)，发现“来源说明”曾被识别为步骤，已修正并从空库重演。现保留原文，操作仅第 5–7 行。增甜选胡萝卜并另存，检索“胡萝卜·清炖牛肉汤”，底菜未变。与清炒菜心跨筛选一起加入午餐并锁定。2 人采购算出菜心 225 g，改良稿第 10 行胡萝卜 80 g 因原方份数未知保持原量待核。两端同餐均为 12 条待核、11 组。刷新及服务重启后保留。两种预览都显示真实用时和校验说明，等待期间禁重复提交，错误后可更正重试。

## 验证结果与边界

### 第二段本机实跑

|项目|结果|用时|
|---|---|---:|
|[主体回归](regression.log)，第一遍|102 通过，1 条 TestClient 依赖弃用警告|366.04 秒|
|[实例负例和 CLI 往返](slow.log)|另 3 通过|251.10 秒|
|[修正后的定向回归](targeted.log)，含[新增 4 项 API 测试](../test_final.py)|59 通过，1 条同类警告|105.61 秒|
|[发布全图验证](full.log)|SHACL、ROBOT DL、HermiT 一致性通过，不可满足类为空。鱼、汤、鱼汤三类直接实例各 7、15、4，与[原查询](../revision/original-full.log)逐集合相等|112.89 秒|
|[桌面冷首稿和有效确认](integration.log)|录入 58,572 条预览图，预览和确认均成功|39.73 / 0.27 秒|
|同一服务热派生和有效确认|胡萝卜改良 58,751 条预览图，预览和确认均成功|4.45 / 0.31 秒|
|[重启后手机恢复](recovery.log)|重复稿 422 后重试新稿及白萝卜派生，均预览后放弃，版本未变|39.93 / 8.64 秒，两次预览|

主体与慢测有并发，不能相加作单进程耗时。首轮浏览器演练发现来源说明误作步骤及韭菜盒子误入海鲜页，修正后跑定向组、空库端到端及全图，未再重跑所有分组。59 含重叠测试，不能累加。全图内 SHACL 39.42 秒、ROBOT JVM 2.90 秒、Realize JVM 60.57 秒。预览图只含引用到的目录内容，发布校验包含全目录。浏览器从点击到响应计时，受并行负载和截图影响。除专测拒绝所触发的预期 422 和对应控制台提示外，未发现页面异常、请求错误或所测窗口与面板横向溢出。

### 中期独立复核与历史对照

g 对 5972dc5 独立复跑主体 102 加慢测 3，共 105/105 通过，过敏、分类及性能等价获中期放行。此结论来自协调方转达，不覆盖本次交互改动，仍待 g 终验。

此前实施方[分段数据](../revision/performance.csv)中，P0 第二轮土豆丝新稿、实验室派生各 44.73、53.83 秒，P1 末轮各 4.33、4.72 秒，末轮首次预览仍需 44.04 秒。[500 篇隔离合成负载](../revision/load-final.log)末轮首稿 76.65 秒、随后 6.37 和 6.71 秒。只在中期测过 168 加 332 篇合成稿，本轮未重测该负载。FAST 开关、票据、跨边界、故障拒绝及全图回退见[中期报告](../revision/REPORT.md)与[守卫说明](../revision/PROOF.md)。本轮将素食证据纳入版本校验。

热预览 6 秒目标有样本达标，也有 8.64 秒的超标样本。500 篇热稿 8 秒目标仅有上述合成负载证据。Realize 30 秒和全测 5 分钟目标未达。**全类别 -I 附加对照未完成**。现有结论仅覆盖全图三类直接实例集合与小图额外对照，不能外推到所有类。

## 浏览器取证索引

使用 Chrome 159.0.8154.113，Playwright 桌面 1440×970 和模拟触屏 390×844。截图取当前视口，尺寸和断言见[只读演练](public.log)、[写入演练](integration.log)、[重启与限制](restart.log)、[错误恢复](recovery.log)。写入端口 18751 已停止，8747 保持独立。

|操作|桌面|手机|
|---|---|---|
|分页、鱼汤|[翻页](desktop-pages.png) · [鱼汤](desktop-fish.png)|[翻页](mobile-pages.png) · [鱼汤](mobile-fish.png)|
|条件解析、空结果|[混合过敏](desktop-mixed.png) · [快手素菜](desktop-criteria.png)|[过敏](mobile-mixed.png) · [组合](mobile-criteria.png) · [厨房限制](phone-limits.png)|
|录入和恢复|[计时](preview-wait.png) · [底菜](entered.png)|[失败可恢复](phone-recover.png) · [计时](phone-preview-wait.png)|
|实验室|[可选组](desktop-bases.png) · [底菜](lab.png) · [预览](lab-preview-wait.png) · [改良详情](derived.png)|[可选组](mobile-bases.png) · [底菜](phone-lab.png) · [建议](phone-draft.png) · [计时](phone-lab-preview-wait.png)|
|同餐选菜和锁餐|[多选](desktop-batch.png) · [锁餐](desktop-meal.png)|[多选](phone-batch.png) · [锁餐](phone-meal.png)|
|采购追溯|[展开](desktop-shopping.png) · [导出](desktop-shopping.txt) · [14 餐](fourteen.png) · [14 餐原始导出](fourteen.txt)|[展开](phone-shopping.png) · [导出](phone-shopping.txt)|

## g 复验命令

先确认此工作树和本机依赖路径。第一组仅向 8747 发起只读查询，截图输出到 .tools/final-18752。全图命令需要本机 Java 与 ROBOT。若只想浏览，直接打开文首链接即可。

~~~powershell
Set-Location -LiteralPath 'C:\path\to\recipe-chinese-corpus'
$py = (Resolve-Path '../recipe-v1.4/.venv/Scripts/python.exe').Path
$env:ROBOT_JAR = (Resolve-Path '../recipe-v1.4/.tools/robot.jar').Path
$env:TEMP = $env:TMP = (Resolve-Path .tools).Path
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:P2_DRILL_PORT = '18752'
& $py -m corpus.final_public
& $py -m corpus.verify_timed
~~~

需要完整写入复验时另起空库。脚本限 18751、18752，匹配本目录服务标记，18752 需空闲且无遗留库。每条命令成功后继续。仅在独立库执行录入、厨房修改与重启。试验数据留在 .tools/demo-18752，不覆盖本报告和历史截图。

~~~powershell
if (Test-Path -LiteralPath .tools/demo-18752) { throw '请使用新副本和空临时目录' }
pwsh -NoProfile -File corpus/demo.ps1 start -Port 18752
& $py -m corpus.final_drill enter trial meals
pwsh -NoProfile -File corpus/demo.ps1 restart -Port 18752
& $py -m corpus.final_drill persistent
& $py -m corpus.final_drill recovery
pwsh -NoProfile -File corpus/demo.ps1 stop -Port 18752
~~~

按本轮分组复验。新增用例放在第三组，第一组显式排除。重建仅在独立副本进行，见[来源和复建命令](../SOURCES.md)。发布测试在临时目录重建两遍并核对字节和锁定文件。

~~~powershell
& $py -m pytest -q -p no:cacheprovider --tb=short --durations=8 v13 v14 pantry corpus --ignore=v13/test_negatives.py --ignore=v13/test_roundtrip.py --ignore=corpus/test_final.py
& $py -m pytest -q -p no:cacheprovider --tb=short --durations=4 v13/test_negatives.py v13/test_roundtrip.py
& $py -m pytest -q -p no:cacheprovider --tb=short --durations=6 corpus/test_final.py v13/test_web.py v14/test_week.py v14/test_lab.py v13/test_ingest.py
~~~

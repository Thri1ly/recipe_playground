# 三餐小记 v1.4 · 二期执行报告与终审入口

2026-12-26 · 本机工作树 `.` · 分支 `Thri1ly/recipe-v1.4`。一期公开基线 `1ceda03b943b8dc4e888c92c6c7d23320103d314`，中期通过提交 `2db5d1d23af01363c8a2e8252c8c4c27144eabd8`。本报告随第二段本地提交，运行 `git rev-parse HEAD` 获取交付版本。未推送、部署或开 PR，未读写真实个人库，未访问或控制一期服务。

**[打开四页试用](http://127.0.0.1:8742/#lab)** · [使用与启停](README.md) · [周计划判据和中期实测](REVIEW.md) · [风味证据及出处表](SOURCES.md)

## 试用环境

本机 PowerShell 7，CPython 3.12.13 独立虚拟环境，FastAPI 0.168.5，pytest 9.2.0，Zulu Java 21.0.13.1，ROBOT 1.9.11，Owlready2 0.51 附带 HermiT 1.3.8.1099，Playwright 1.66.1，Chrome 159.0.8154.113。ROBOT JAR 由公开发行页下载，摘要与一期锁定值一致。演练使用独立临时 SQLite 目录，终段主演练端口 8837 已停止。当时的试用服务以 `notebook.ps1 start -Demo -Port 8741` 隐藏后台启动，交付时 PID 45808，核对监听为 127.0.0.1。试用目录 `.tools/demo-8741` 与演练隔离，初次读取 54 篇、空档案、无个人记录，未生成数据库。Chrome 逐页查看食谱库、推荐、14 个默认餐位与两组烤翅搭配，并额外验证手机时长条件变更会立即撤下旧候选，切换辅料和修改用量会重建草案。[干净试用首页](evidence/lab/clean.png)

## 二期交付

- 第三页沿用共享 FastAPI、图谱和 SQLite。按周保存，支持人次、餐次、时长与设备限制，锁定、单换、手选、保锁重排、失效复核与可追溯清单。参见 [中期报告](REVIEW.md)。本轮补齐三项反馈。手机页签同时报可合计与待核数，清单保留不同 IRI 的同名调料并说明配方未确认。多菜增量见[周计划复核](REVIEW.md#多菜增量)。公开食谱份数覆盖从当前图谱计数，本次为 15/54。份数未知或为区间按原方单列。R07 与 R26 的生抽分别保留；单独一份派生菜显示合计 0、待核 8。
- [风味模块](../ontology/recipe_flavor_psv.ttl) 独立于核心和发布图，242 条三元组，5 个公开搭配来源、10 条有出处的配对。按实际非可选投料、步骤和目标联合筛选，不命中时留空。配对、属性、适合技法和来源可从 RDF 逐条复核。[烤鸡翅去腥](evidence/lab/wings.png) 可试姜或柠檬，增甜可试蜂蜜或白砂糖，解腻可试柠檬。清蒸南瓜增甜可试蜂蜜或白砂糖。没有把样例编号写成匹配条件。
- [实验室](lab.py) 从选配到生成草案、预览、提交均由后端重建。底菜与每个候选合成的整稿都运行 [共享风险核查](../v13/risk.py)。同时给出公开与自家结论。档案关闭仍核对忌口和过敏原。派生菜属于新配方，投料完整性、设备适配、总时长、营养和份数均不继承。新稿投料清单尚未核全，当前登记任何忌口或过敏原都可能导致所有改良稿被排除。设备及时间硬条件一经启用，未知即拦截。未启用则不限制。
- 编辑器支持改菜名、切换有证据的辅料、修改用量和下锅位置、选择新增动作。一次试一个搭配。原菜步骤保留，新增步骤按试验建议或用户编辑标出。为防止在步骤中夹带未核查食材，实验室不接受任意新增步骤文本或客户端上传整份替代稿。改良稿行号与底菜原证据分开显示，清单也注明改良稿行号。先核对稿件，再运行 SHACL、OWL 2 DL 和 HermiT 预览，确认时重新校验。
- [存储与版本](../v13/ingest.py) 使用独立 U 编号、原文摘要、内容查重、预览令牌和事务回滚。个人子图用 p:derivedFrom 指向公开或个人底菜，p:baseVersion 保存发布图或个人记录版本，p:derivation 保存底菜原行、出处及试作依据。确认前检验配对、限制、稿件、档案、个人库版本，写锁内再次核对档案与库版本。保存后底菜变更或删除会在详情标注，原证据仍可读。派生版本不能原位改写，可另行派生或删除。
- 接口沿用本机来源和 X-Notebook 令牌。`POST /api/lab/options` 接收 base、goal、tools_ready、minutes。选中的 pair、context、title、amount、before、preparation 发往 `/api/lab/draft` 或 `/api/lab/preview`。`/api/lab/confirm` 另需预览 token、confirmed 及有新实体时的 accept_new。请求不携带底菜原文、RDF、路径或伪造的原始行号。

## 实测与证据

| 分项 | 结果及证据 |
| --- | --- |
| 旧版 121 项 | **复用中期实测，终段未重跑**。在 19af4cb 临时 Git 导出执行旧 rebuild，65 + 56 项及两次快照通过。[日志](evidence/legacy.txt) |
| 一期与周计划 | 本轮实跑 46 项全通过，含一期 33、周计划既有 12、同名配方与份数覆盖新增 1。含真实 SHACL、DL、HermiT 和子进程入库。[日志](evidence/lab/regression.txt) |
| 实验室 | 本轮实跑 13 项全通过。独立风味图真实推理，DL 与一致性通过，不可满足类为空。配对、否定步骤、禁忌、个人覆盖、变更删除、去重及回滚均有断言。单测中事务及错误路径替换校验器，真实派生保存另见浏览器实测。[日志](evidence/lab/lab-tests.txt) |
| 合计 | 已有 166 项中本轮重跑 45 项，复用未变的 121 项，新增 14 项。本轮 59 项实跑，累计 180 项通过。TestClient 有一条 httpx 弃用提醒。 |
| 桌面 Chrome 与真实 API | 1440×980，[牛肉汤双候选](evidence/lab/beef.png)、[忌口拦截](evidence/lab/blocked.png)、[草案](evidence/lab/edit.png)、[三道校验](evidence/lab/preview.png)、[保存后详情](evidence/lab/saved.png)。[实际运行输出](evidence/lab/browser.txt) |
| 手机 Chrome 触摸视口 | 390×844，[入口](evidence/lab/phone.png)、[搭配出处](evidence/lab/phone-options.png)、[编辑器](evidence/lab/phone-edit.png)、[采购行号](evidence/lab/phone-shopping.png)。检查无横向溢出，未使用实体手机。 |

演练通过原入库管线将 [署名食谱转述](beef.txt) 写入全新演练库，底菜 `Uf3c9747da2ed27e36158`。预览与确认各 26296 条三元组。选择增甜后命中胡萝卜和白萝卜。胡萝卜原建议 80 g，改为 70 g，选择在第二步前下锅。切换忌口后无法选用，预览后新增过敏原、篡改用量及重复提交均返回 422。恢复原档案后确认另存 `Uae85cef4644a4546b0f0`，两次校验各 26475 条。重启后逐字段比对底菜详情，除全库 revision 外一致。手机搜索派生菜，加入 2027-01-04 午餐，8 项原方用量全部待核，胡萝卜可追到改良稿 L10。未生成虚构的按人数总量。

**快照限制**。当前开发树直接运行旧 `verify_snapshot.py` 会在 `.gitignore` 报错。逐项核对 260 个清单成员，唯一偏差是一期已增加 4 行忽略规则的该文件，与 1ceda03 逐字节一致。未改历史摘要以消除报错。[核对结果](evidence/lab/snapshot.txt)。未修改发布图、封存评测、原语料、核心本体、审校件或金标。网页引用为只读链接，部分原站可能限制直连，详见 [公开资料核对记录](SOURCES.md)。

## g 独立复验

当前工作树根目录、PowerShell 7，以下自动演练只使用全新端口和隔离目录。选未占用的 8800 以上端口，目录已存在时脚本拒绝覆盖。此流程不需要停止试用服务。等待预览、确认各自完成，实际耗时随机器变化。重启前后使用相同端口，脚本检查 Demo 的进程标记。输出在 `.tools/lab-evidence`，不覆盖已提交证据。

~~~powershell
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$py='.venv/Scripts/python.exe'
$port=8846
& $py -B -m v14.seed_beef $port
if ($LASTEXITCODE -ne 0) { throw '请检查工具或更换新端口' }
pwsh -NoProfile -File notebook.ps1 start -Demo -Port $port
try {
    & $py -B v14/lab_drill.py before --port $port
    if ($LASTEXITCODE -ne 0) { throw '桌面演练失败' }
    pwsh -NoProfile -File notebook.ps1 restart -Demo -Port $port
    & $py -B v14/lab_drill.py after --port $port
    if ($LASTEXITCODE -ne 0) { throw '移动演练失败' }
} finally {
    pwsh -NoProfile -File notebook.ps1 stop -Demo -Port $port
}
~~~

单独检查测试和代码范围。旧重建仅在临时导出中运行。周计划的桌面、移动及旧库演练命令见 [中期报告](REVIEW.md)。不要直接在本开发树运行旧重建。

~~~powershell
git status --short --branch
git rev-parse HEAD
git diff --name-status 1ceda03 HEAD
git diff --exit-code 1ceda03 HEAD -- data v12 tests reports review provenance SHA256SUMS ontology/recipe_core.ttl
& $py -B -m pytest -p no:cacheprovider -q -s v13 v14 --tb=short
& $py -B v14/replay_legacy.py
~~~

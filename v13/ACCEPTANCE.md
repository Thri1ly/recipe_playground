# 三餐小记 · v1.3 一期执行记录

2026-12-26，本机分支 `Thri1ly/recipe-web-mvp`。从公开基线 `19af4cb6a1f973fa3596e04a925d9e686b898ee6` 快进后独立开发。原先的审核状态不变。运行入口 [http://127.0.0.1:8731/](http://127.0.0.1:8731/)，交付时 PID 46048。实时 PID 以 `pwsh -NoProfile -File notebook.ps1 status` 为准。隔离演练 8732 已停，演练库已移除测试食谱并清空厨房。正式库未录入测试数据。

[使用、启停和 Skill 接入](README.md) · [中期复核记录](REVIEW.md) · [录菜 Skill](../skills/recipe-ingest/SKILL.md) · [可复验的鱼汤提取](../skills/recipe-ingest/examples/fish.json) · [浏览器脚本](browser_drill.py)

## 交付与范围

| 提交 | 内容 |
| --- | --- |
| c908924、22ebc20、4f61612 | 分类扩展、只读基线、个人存储、录菜契约、三道校验、CLI、宿主工作流 |
| 5f5d142 | 档案声明与证据核查、分类互斥、同名隔离、真实推理负例、事务替换与删除 |
| 34dff06 | 本地 FastAPI、自然语言与显式筛选、中文桌面和移动端网页、Windows 进程控制 |

正式库首次打开有 54 道公开食谱。21 张实拍图来自 [HowToCook 同一固定提交](https://github.com/Anduin2017/HowToCook/tree/060a7433067336951686c23c9c9c0cf0bc87a32b)，按 [清单](../v12/lock/sample.json) 中 source_path 的 Markdown 相对图像引用选取，有多张时使用最后一张。按 Rxx 命名并本地转为 WebP。[原许可](../data/LICENSE.HowToCook)。无原图的卡片使用装饰性插画。页面不请求外站、字体、分析服务或模型。

## 中期反馈落实情况

- **厨房与风险**。命令 `python -m v13 kitchen` 和 Web 使用相同 [Kitchen 模型](store.py)。[核查逻辑](risk.py) 从直接投料和整菜声明开始，遍历 hasComponent、hasAllergen 和 hasAssessment。详情及推荐的每个结果同时返回 public_conservative 与 personal_override。筛选按原文核查或启用的档案结果执行，不满足、风险冲突与未知均有排除计数。开关控制库存、厨具和声明，关闭后仍按公开证据保留忌口及过敏原限制。
- **声明实测**。R09 烤鸡翅忌口花生，公开证据无法核清料酒与酱油。在演练档案声明两者均已核不含花生后，普通忌口检查通过。改为花生过敏时仍为未知。R07 蚝油的牡蛎汁、R09 酱油的小麦系、R11 罗氏虾、R24 花生酱及 R46 整菜成分声明均能拦截相关风险。正向声明只增加风险，不能撤销公开证据。
- **分类和隔离**。[分类模块](../ontology/recipe_taxonomy_psv.ttl) 的贝类限双壳和腹足类，不含甲壳类。鱼、牛、猪、禽、虾、贝在单一动物原料范围内声明 AllDisjointClasses，复合料不按全词归入单一原料类。个人食谱与基准同名时仅以 alignedDish 引用，使用私有 Dish 承载形态，不把基准形态继承到个人菜，也不把个人分类写入基准。用 R24 同名和 R16 同名样例验证。
- **推荐**。[library.py](library.py) 用本地词表与规则将意图转为可检查的 Conditions，所有显式条件取交集。鱼来自非可选投料上的类别。汤羹独立于粥、汤面和蒸蛋羹。只用明确总时长做时间上限判断。信息不足时保留未知。库存只核对食材名称，厨具优先选完整的可用方案，缺料数量不参与折算。接口预留 IntentParser，未接额外 LLM。
- **入库**。Skill 要求只输出 JSON，不允许模型直接生成 RDF、Turtle 或写数据库。摘录保留来源和行号，公网读取由具备隔离能力的宿主执行，无法保证安全或受限即退回粘贴。本地管线完全不取网址。网页支持原文、字段和高级 JSON 修改，预览和保存均验证完整合图。修改按库版本替换，重复或失败回滚。数据库、草稿、日志与工具目录均忽略。Skill 目录可直接交给宿主，本机压缩包为 `.tools/recipe-ingest.zip`，SHA-256 为 `34dfc14d88065df4644d7734cd8892707f923cd90e4284d0a084e6fdd8f7cabc`。

## 实测

| 检查 | 结果 |
| --- | --- |
| 公开基线隔离复算 | 按中期记录从 Git 导出临时副本执行 v12/rebuild.py，65 + 56 项通过，两次 verify_snapshot 通过，退出 0 |
| 分类闭包 | 1,047 条三元组，ROBOT OWL 2 DL 通过，HermiT 一致，不可满足类为空 |
| 54 篇 + 8 个代表性负例 | 26,553 条，SHACL、DL、HermiT -I 通过。煎鲫鱼属鱼类，鱼香肉丝不属鱼类，另含鱼片粥、鱼片汤面、鲜虾汤、贝壳汤和两项同名样例。FishSoupRecipe 为空 |
| 54 篇 + 真实鱼汤 | 26,343 条，SHACL、DL、HermiT 均通过。唯一 FishSoupRecipe 是 U7110103995849df347fa。R19 三文鱼炊饭只命中鱼，R14、R16、R17 只命中汤 |
| 新测试分组 | test_catalog、test_ingest、test_roundtrip 共 26 项，test_negatives 2 项，test_risk 1 项，test_web 4 项，合计 33 项通过。使用真实 Java 工具验证正常、非法及不一致图，另有模拟校验器中断的回滚测试 |
| 浏览器 | Playwright 驱动 Chrome 159.0.8154.113，桌面 1440×980 和移动触摸视口 390×844。实测搜索、筛选、厨房保存、原文核对、空结果引导、Skill JSON 预览确认、重启、推荐、离线粘贴替换及删除 |
| 本机边界 | 正式监听仅 127.0.0.1:8731，GET / 返回 200。测试拒绝错误 Host、跨站请求、无令牌写入、超限载荷、基线删除，限制静态路径并设置 CSP。脚本验证启动、状态、停止和重启 |

**演练顺序**。初始鱼汤为 0。网页导入 [真实昂刺鱼豆腐汤](../skills/recipe-ingest/examples/fish.md) 的宿主提取 JSON，确认选用昂刺鱼后入库，CLI 新进程可读。重启后“想吃鱼且要喝汤”和“想吃鱼、想喝汤”均仅返回该菜，并给出 L24 投料及 L1 形态证据。网页改用离线粘贴样例，确认替换为鲫鱼豆腐汤后 CLI 只读到一条更新记录，网页删除后为零。随后直接从 CLI 预览并确认真实鱼汤，运行中的 API 无需重启即有 55 篇，回读标题一致。已清理隔离演练记录。

**截图**。 [桌面首页](evidence/desktop.png) · [移动首页](evidence/mobile.png) · [厨房](evidence/kitchen.png) · [两套证据结果](evidence/override.png) · [空结果](evidence/empty.png) · [错误用量拦截](evidence/correction.png) · [鱼汤入图](evidence/saved.png) · [桌面命中](evidence/desktop-hit.png) · [手机命中](evidence/mobile-hit.png)

## g 的复核入口

在本工作树根目录用 PowerShell 7 运行。只读查看时不用停止正式服务，也不要将例子保存到默认库。已备好 .venv 和 .tools/robot.jar。原版 121 项复算须按 [中期记录](REVIEW.md) 的临时副本办法，并确保 v1.2 的 robot.cmd 与同版 JAR 均在 PATH。

~~~powershell
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$py='.venv/Scripts/python.exe'
git diff --name-status 19af4cb HEAD
pwsh -NoProfile -File notebook.ps1 status
(Invoke-RestMethod http://127.0.0.1:8731/api/recipes -NoProxy).rows.Count
& $py -B -m v13 audit --validate | ConvertFrom-Json | Select-Object extension,baseline
& $py -B -m pytest -p no:cacheprovider -q -s v13
~~~

可选复现浏览器演练时，须用独立空白 Demo 库。该命令会改动 Demo 的厨房和个人记录，不影响正式库，截图另写入 `.tools/browser-evidence/`。本机已安装 Chrome 和 Playwright 1.66.1，新环境需额外安装这两项。

~~~powershell
pwsh -NoProfile -File notebook.ps1 start -Demo -Port 8732
& $py -B v13/browser_drill.py before
pwsh -NoProfile -File notebook.ps1 restart -Demo -Port 8732
& $py -B v13/browser_drill.py after
pwsh -NoProfile -File notebook.ps1 stop -Demo -Port 8732
~~~

## 限制

移动端通过真实 Chrome 的触摸视口模拟验证，未连实体手机。宿主提取与 CLI 已验，未修改 Orca 全局配置或实测自动发现。TestClient 的 httpx 依赖有一条弃用提示。安全边界针对浏览器跨站访问和非本机请求，无法防御本机其他进程直接读写个人文件。校验需 Java，等待时间随机器与图规模变化。自然语言解析覆盖有限的中文食材、形态、排除与分钟条件，不认识的条件会显示提示。24 篇原菜未判定形态，个人菜的完整性、营养与总时长默认未知。原有营养显示每批已建模投料的估算与覆盖数。未做周计划、创新、公网发布或外部终审。

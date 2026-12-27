# 从 24 篇食谱到一周晚餐

[项目首页](README.md) · [七轮速查](docs/wiki/History.md) · [复验方法](docs/wiki/Development.md)

**v1.0.0 是三餐小记首次正式发行。** 项目曾按研究和开发任务使用 v1.1 P3、v1.2、v1.3、v1.4 等内部编号，代码目录仍沿用这些名字。下列七轮按 GitHub 上公开分支的祖先关系划分。每一轮的起点都是上一轮终点，按顺序新增 7、6、12、3、3、4、43 个提交。分支名称表示交付节点，实际范围以提交为准。

本文引用当轮实测。历史报告中的本地短哈希、演示服务和包路径仅作当时的记录。下方链接锁定公开提交，性能数字只在各自实验内比较。

## 背景 · 把原文变成可核对的证据

[初始 main · 7f7836a](https://github.com/Thri1ly/recipe_playground/commit/7f7836a87d2eb58609ebb4eb5c894482f58f274e)　[24 篇评估](https://github.com/Thri1ly/recipe_playground/blob/7f7836a87d2eb58609ebb4eb5c894482f58f274e/reports/evaluation_report.md)　[审校方法与署名](README-P3.md)

从 HowToCook 锁定 24 篇，另设 4 篇试建范围。围绕投料、厨具、步骤前置关系和食谱分类设置六组能力问题。像「配料到底写没写花生」这样的问题，需要保留原文、规范词、证据行和未知状态。试建和全量测试各 65 项通过，指定 AI 审校者 g 的结果单列。原计划第 8.2 节仍为 **PARTIAL**，人工金标未冻结。这是七轮之前的起点。

## 01 · 同一道菜可以有不同证据

`Thri1ly/recipe-v1.2`　[19af4cb](https://github.com/Thri1ly/recipe_playground/commit/19af4cb6a1f973fa3596e04a925d9e686b898ee6)　[54 篇实测](https://github.com/Thri1ly/recipe_playground/blob/19af4cb6a1f973fa3596e04a925d9e686b898ee6/v12/report.md)　[评分协议](https://github.com/Thri1ly/recipe_playground/blob/19af4cb6a1f973fa3596e04a925d9e686b898ee6/PLAN_v1.2.md)

24 篇很难同时覆盖同菜异法和少见器具。保留原样本作回归，新增 20 篇开发样本和 10 篇留出样本。先锁定自动预测，再记录校订、设备替代、成分证据和 USDA 折算，区分菜品和具体做法。

**例子与结果**　要求纯素并排除花生、虾时，54 篇中 66.7% 可明确判为符合或冲突。再排除葱姜蒜后为 75.9%。两项均低于 85% 目标。只有 5 篇能折算全部建模投料，「明确总时长不超过 20 分钟且可证纯素」为 0 篇。旧 65 项、新 56 项工程检查通过，可判定率并不衡量判断准确率。

## 02 · 让个人食谱进入手账

`Thri1ly/recipe-web-mvp`　[1ceda03](https://github.com/Thri1ly/recipe_playground/commit/1ceda03b943b8dc4e888c92c6c7d23320103d314)　[网页验收](https://github.com/Thri1ly/recipe_playground/blob/1ceda03b943b8dc4e888c92c6c7d23320103d314/v13/ACCEPTANCE.md)　[录菜契约](https://github.com/Thri1ly/recipe_playground/blob/1ceda03b943b8dc4e888c92c6c7d23320103d314/v13/contract.py)

用户需要查自己的菜、记厨房库存，同时保持公开评估可复算。v1.3 加入本机网页、命令行与宿主录菜流程。原文先解析成有行号的草稿，暂存合图通过校验后才能确认写入个人 SQLite。库存、厨具和忌口独立保存。

**例子与结果**　54 篇加 8 个负例时，鱼香肉丝不算鱼，鱼片汤面也没有造成鱼汤误命中。另加真实鱼汤后只识别出这一份。分组新测试 33 项通过。自家标签可补充部分普通忌口证据，未知过敏原仍然拦截。当轮鱼汤需要另录，第四轮才进入公开库。

## 03 · 从单菜到一桌菜，再缩短录入等待

`recipe-inference-perf`　[0a72655](https://github.com/Thri1ly/recipe_playground/commit/0a726550448b4d998d227602379804504c64a022)　[周计划与实验室](https://github.com/Thri1ly/recipe_playground/blob/0a726550448b4d998d227602379804504c64a022/v14/ACCEPTANCE.md)　[目录](https://github.com/Thri1ly/recipe_playground/blob/0a726550448b4d998d227602379804504c64a022/pantry/REPORT.md)　[计时与回退](https://github.com/Thri1ly/recipe_playground/blob/0a726550448b4d998d227602379804504c64a022/reports/perf2/README.md)

这一段先交付 v1.4 的多菜排餐、锁餐、按来源采购、风味改良和 1,707 项食材目录，再优化验证。试着给烤鸡翅加蜂蜜，底菜和新增辅料各有出处。复用只读视图和同进程预览结果，缩短写锁时间。仅在满足条件时分离命名类分类，遇嵌套顶属性回退全图。

**例子与结果**　54 篇阶段，Windows x64、16 逻辑处理器、Python 3.12.13、Java 21、小型个人库，网页默认不开实例分类。原版与第二阶段各 3 次热服务新稿预览中位数为 41.29 秒和 10.94 秒。随后修复嵌套顶属性，定向回归 26 项通过，未重测上述耗时。该数字不代表当前 168 篇版本。

## 04 · 让四个页面使用同一批中餐

`recipe-chinese-corpus`　[ee8914c](https://github.com/Thri1ly/recipe_playground/commit/ee8914c01fe55e97453eac01fb4536c1f01198a2)　[扩库终验](https://github.com/Thri1ly/recipe_playground/blob/ee8914c01fe55e97453eac01fb4536c1f01198a2/corpus/final/REPORT.md)　[来源](https://github.com/Thri1ly/recipe_playground/blob/ee8914c01fe55e97453eac01fb4536c1f01198a2/corpus/SOURCES.md)　[验证边界](https://github.com/Thri1ly/recipe_playground/blob/ee8914c01fe55e97453eac01fb4536c1f01198a2/corpus/revision/PROOF.md)

原库在汤品和日常搭配上选择有限。新增 114 篇带出处和行号的摘要，四页共用 168 篇、164 个菜品。多选排餐整批提交，采购能展开逐菜来源。同步处理过敏措辞、直接实例分类和增量校验边界。

**例子与结果**　「鱼汤」搜到昂刺鱼豆腐汤、鲫鱼豆腐汤、奶白鱼汤和宋嫂鱼羹。全图复核的鱼、汤、鱼汤直接实例分别为 7、15、4。「花生过敏 想吃鱼」返回 0，涉及冲突和清单不完整，不能由此断言所有鱼菜都含花生。当时增补菜还没有现行营养映射。

## 05 · 两个人，七天午晚餐

`Thri1ly/recipe-balanced-week`　[28526ba](https://github.com/Thri1ly/recipe_playground/commit/28526ba7035c4462af186e5bb10486a40b864abd)　[配图提交](https://github.com/Thri1ly/recipe_playground/commit/9f51370c20020312d5d6659d11c3874aa8acd8a3)　[周计划实测](https://github.com/Thri1ly/recipe_playground/blob/28526ba7035c4462af186e5bb10486a40b864abd/v14/final/REPORT.md)　[56 道次](https://github.com/Thri1ly/recipe_playground/blob/28526ba7035c4462af186e5bb10486a40b864abd/v14/final/menu/week.csv)

逐菜选取很难兼顾汤品轮换、主料角色和整桌份量。这轮先为 147 篇补 AI 示意图，保留 21 张原图。随后按蛋白、蔬菜、互补和汤联合选菜，加入合餐折算与 USDA 投料映射。

**例子与结果**　空白档案、两人、2026-12-28 当周首次生成，午晚 14 餐都有三菜一汤，56 个不同菜品，14 种汤无重复。114 篇增补菜中，557/1,106 条投料可估。工作日每谱上限设为 10 分钟时，工作日找不到合规汤，系统保留缺位。搭配规则无法保证排满或营养达标。

## 06 · 从本餐采购走到灶台

`Thri1ly/recipe-smart-prep`　[b1cd886](https://github.com/Thri1ly/recipe_playground/commit/b1cd88664eeac19862b709d921a5596677c9ebde)　[采购验收](https://github.com/Thri1ly/recipe_playground/blob/b1cd88664eeac19862b709d921a5596677c9ebde/v14/meal-shopping/REPORT.md)　[备菜终验](https://github.com/Thri1ly/recipe_playground/blob/b1cd88664eeac19862b709d921a5596677c9ebde/v14/prep/final/REPORT.md)

一周总量回答不了「今晚要拿多少」。从本餐各道菜的贡献重算采购量，勾选后才加入厨房。备菜结合原文前置步骤、食材初态、灶数和等待时间，区分可执行、待核与阻断，按餐记录进度。

**例子与结果**　样表周一午餐用油 10 ml，全周 50 ml。周二晚餐四道菜共 15 个原步骤，40 分钟窗口短于已知下限 46.5 分钟。明确生拌木耳的方案被阻断。备菜终验去重后 114 项通过。处理知识只覆盖当时 1,397 次投料中的 395 次，库存仅记名称，不能推断实际余量。

## 07 · 统一重复实现，复查旧库与交付成本

`Thri1ly/recipe-lean3`　[3adf473](https://github.com/Thri1ly/recipe_playground/commit/3adf473162f444d502aebbb241976aea0807bbce)　[首轮](https://github.com/Thri1ly/recipe_playground/blob/3adf473162f444d502aebbb241976aea0807bbce/lean/REPORT.md)　[第二轮](https://github.com/Thri1ly/recipe_playground/blob/3adf473162f444d502aebbb241976aea0807bbce/lean/ROUND2.md)　[第三轮](https://github.com/Thri1ly/recipe_playground/blob/3adf473162f444d502aebbb241976aea0807bbce/lean/ROUND3.md)　[最终核算](https://github.com/Thri1ly/recipe_playground/blob/3adf473162f444d502aebbb241976aea0807bbce/lean/DELIVERY.md)

多代构建和演练共存，同一投料有多条读取路径。合并证据读取、检索索引、营养与采购换算，复用浏览器演练和基准工具。保留旧库进度保护、独立重算和回退。逐项核实旧审计相差的 17 条三元组来自个人模式图加载阶段不同。

**例子与结果**　第三轮同机各 3 次，独立进程、空白临时 SQLite、168 篇、固定三份稿件、`PYTHONHASHSEED=7`、快速路径开启。新稿冷预览中位数从 43.84 秒降至 18.78 秒。最终交付另有 57 项定向测试通过，未重跑全部历史长测。按原计数再加 4 行 CMD，工程从 13,396 到 13,377 行，**未达到减半目标**。离线运行包的子集不参与替代比较，正式源码发行不附本机私有包。

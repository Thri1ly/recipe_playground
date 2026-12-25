# 食谱本体 v1.1 · 四篇试建 · PARTIAL

**待独立人工逐项复核、裁决并冻结。** 本报告的查询比较依据为构图前依据原文编写的草案。相符只说明实现与这份草案一致。评估退出码 2。

语料为 HowToCook 的 4 篇食谱，共 34 条投料、27 个步骤、26 条直接依赖。快手 1 篇，纯素 1 篇，广义蛋奶素 1 篇，含肉 1 篇，快手纯素 0 篇。

pytest 通过 65，失败 0，跳过 0，错误 0。共 0 项与旧草案的查询差异（按漏报、多报、值变更和重复键计）。运行时间 46.16 秒。

**用户指定 AI 审校已完成对照，尚未完成人工冻结。** g 的协调者此前看过执行报告。按其披露，新上下文代理先标原文（A），再查系统和草案并输出格式对齐表（B）。以下按 B 表逐列核对，A 表中的角色分歧另列。

以三方键并集计，修订前系统与 g 的 B 表一致 25/25 行，本轮一致 25/25 行。不同任务行数不可解释为样本准确率。

**复核提示**　g 正文表 3e 的试建未知格为 11，按逐格证据与 JSON 为 12。分母差异见第 3.2 节。

**结论边界**　g 的 AI 分母仅供工程分析。正式食材规范化覆盖率、直接依赖覆盖率和未知误判率均为 N/A。


| 检查 | 结果 |
| --- | --- |
| 独立人工审校 | PENDING |
| DL core | PASS |
| DL extension | PASS |
| DL full | PASS |
| SHACL | PASS |
| HermiT core | PASS |
| HermiT extension | PASS |
| HermiT full | PASS |
| CQ 比对 | DRAFT_MATCH |
| pytest | PASS |

### 两种审校口径与基线变化


| 口径 | 状态 | 依据 |
| --- | --- | --- |
| PLAN §8.2 | PARTIAL | 沿用独立真人裁决及冻结条件 |
| 用户指定的 AI 审校 | AI_REFERENCE_COMPARED | g 已完成两阶段 AI 审校，非真人盲审。原始标注、格式对齐表与修订前后系统分列 |

以 2026-12-25 首次交付为基线。发布副本保留首次交付的两套 summary.json 和 cq_diff.json，完整归档仅本地留存。DRAFT_MATCH 表示与草案一致，PENDING 表示仍待裁决。


| 项目 | 原值 | 本轮 |
| --- | --- | --- |
| pytest 通过 | 43 | 65 |
| CQ 比对 | PASS | DRAFT_MATCH |
| 总状态 | PARTIAL | PARTIAL |
| 相对基线的实际行对称差 | — | 0 |

新增测试覆盖人数上下界成对、正值、顺序、单值互斥、备选设备未核全、只知动物上位来源及草案状态。未核全的非炒锅方案不能排除替代方案。仅知动物来源足以排除纯素，不能据此推得含肉或蛋奶素。

### 四项工程诊断

下列比率描述图中证据的充分程度，均不参与验收门禁。来源按不同 IRI 计，分子为已知植物、真菌、水矿物或动物上位及细类的食材。主分母含直接成分和分谱复合料，同名不同产品分计。另列不含复合料、仅直接投料、按事件加权三种观察方式，便于核算。


| 指标 | 分子 | 分母 | 比率 |
| --- | --- | --- | --- |
| 来源确定率 · 全部食材节点 | 19 | 31 | 61.29% |
| 扣除复合料的来源确定率 | 19 | 21 | 90.48% |
| 直接投料食材去重后来源确定率 | 18 | 30 | 60.00% |
| 按投料事件计的来源确定率 | 20 | 34 | 58.82% |
| 扣除复合料的投料事件来源确定率 | 20 | 24 | 83.33% |
| 复合料完整解析率 | 0 | 10 | 0.00% |
| Exact 或 Range 可计算率 | 34 | 34 | 100.00% |
| CQ1A 可判定率 | 4 | 4 | 100.00% |
| CQ1B 可判定率 | 4 | 4 | 100.00% |
| CQ3 可判定率 | 1 | 4 | 25.00% |

复合料须清单非空且闭合、直接成分来源均明确，分母为全部复合料节点。可计算用量按通过约束的 Exact 与 Range 事件数除以所有已选投料次数，不跨单位相加。可判定率按 Y 或 N 的食谱数除以本轮全部食谱数，确定冲突即使另有缺口仍可判为 N。

CQ3 未知拆分为泛称锅 Pot 3 篇（R06、R18、R24），未指明主热设备 0 篇（∅），其他 0 篇。未指明包括只写辅助器具或火源的记录。

### 证据未知却放行的内部核对

CQ1 查投料未核全、目标状态缺失或未知、纯素与含动物均无证明。CQ3 查无可证合格方案且锅型、主热设备或备选未核全。将这些记录与实际 Y 求交，仅报计数。该检查与查询共享证据，无法据此估计独立误判率。


| 筛查 | Y | N | U | 有证据缺口 | 缺口仍放行 | 放行编号 |
| --- | --- | --- | --- | --- | --- | --- |
| cq1a | 1 | 3 | 0 | 3 | 0 | ∅ |
| cq1b | 1 | 3 | 0 | 3 | 0 | ∅ |
| cq3 | 1 | 0 | 3 | 3 | 0 | ∅ |

### 待独立冻结的正式指标

以下指标没有独立冻结分母，暂记 N/A。草案、程序校正、AI 对照和图中已有记录均不能代替独立金标。


| 指标 | 分子 | 独立冻结分母 | 当前结果 |
| --- | --- | --- | --- |
| 食材规范化覆盖率 | 定位和规范名均匹配的事件 | 应映射的全部直接投料事件 | N/A |
| 依赖覆盖率 | 匹配的必要直接边 | 按谱去重的必要直接边全集 | N/A |
| 未知误判率（CQ1a、1b、3 分列） | 金标 U 被判 Y 的篇数 | 每个问题各自的金标 U 篇数 | N/A、N/A、N/A |

纯素允许植物、真菌、矿物与水。广义蛋奶素另允许蛋奶，包含纯素。含肉涵盖畜禽、水产组织与明确提取物。其他动物来源不自动归入含肉，也不允许作素食。未能证明纯素不等于证实含动物。**筛查只反映本语料中的配料证据，无法保证实际成品安全。**

文件路径相对于项目根目录。章节可按编号检索，证据号可跳到文末原文。

## 1 · 输入与复核范围

提交 `060a7433067336951686c23c9c9c0cf0bc87a32b`。Git 原始字节按 SHA-256 校验，候选表见 data/candidates.csv。四层按相对路径排序后定向选择，各六篇，无替换。试建仅取每层一篇。


| 编号 | 菜谱 | 分层 | 试建 | 选择理由 | 投料 | 步骤 |
| --- | --- | --- | --- | --- | --- | --- |
| [R06](#E06) | 西葫芦炒鸡蛋 | vegetable_dish | 是 | 分两次投油、鸡蛋与并行备料 | 6 | 9 |
| [R08](#E08) | 洋葱炒猪肉 | meat_dish | 是 | 炒锅、酱油和猪肉 | 10 | 6 |
| [R18](#E18) | 银耳莲子粥 | soup | 是 | 菌类、浸泡、两次冰糖 | 7 | 7 |
| [R24](#E24) | 麻辣减脂荞麦面 | staple | 是 | 花生酱、奶和复合底料 | 11 | 5 |

## 2 · 推理与数据检查

核心、扩展导入闭包和合并图均保留 Turtle，先转 N-Triples 验证同构，再交给隔离的 Owlready2 World。扩展通过 XML Catalog 本地映射，另将核心展开并去除导入头后离线推理。真实查询仅使用合并图。


| 图 | ROBOT-DL | 退出 | DL秒 | 同构 | 一致 | 不可满足类 | 新增三元组 | 推理秒 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| core | PASS | 0 | 0.891 | True | True | 0 | 17 | 0.984 |
| extension | PASS | 0 | 0.953 | True | True | 0 | 17 | 0.953 |
| full | PASS | 0 | 1.031 | True | True | 0 | 185 | 3.36 |

核心 37 个类、63 个属性。合并图 3520 条三元组。推理前 SHACL 违规 0 项，耗时 0.97 秒。核心生成 0.11 秒，实例构建 0.406 秒，pytest 34.281 秒。类可满足性排除 owl:Nothing。

基线无目标类别断言。HermiT 调用 sync_reasoner(infer_property_values=True)，类型读取直接结果及其推得的上位类型。辅助 NonVeganRecipe 为 R06、R08、R24。仅关系可通过路径补齐。对应 full.hermit.log、full.added.ttl、relations.json 和 path.added.ttl。


| 关系 | 应有 | 显式 | 接口新增 | 查询层补齐 | 残缺 | 多余 |
| --- | --- | --- | --- | --- | --- | --- |
| usesIngredient | 32 | 0 | 32 | 0 | 0 | 0 |
| usedInRecipe | 32 | 0 | 32 | 0 | 0 | 0 |
| precedes | 73 | 0 | 47 | 26 | 0 | 0 |
| dependsOn | 73 | 0 | 47 | 26 | 0 | 0 |
| directlyPrecedes | 26 | 26 | 0 | 0 | 0 | 0 |
| directlyDependsOn | 26 | 0 | 0 | 26 | 0 | 0 |
| hasStep | 27 | 27 | 0 | 0 | 0 | 0 |
| stepOfRecipe | 27 | 0 | 0 | 27 | 0 | 0 |
| hasIngredientUsage | 34 | 34 | 0 | 0 | 0 | 0 |
| usageOfRecipe | 34 | 0 | 0 | 34 | 0 | 0 |
| requiresEquipment | 9 | 9 | 0 | 0 | 0 | 0 |
| usedByPlan | 9 | 0 | 0 | 9 | 0 | 0 |

### 2.1 · 不确定性与抽取差异

用量表达为 Exact 29，Range 5。未硬换算容器或合并不同计量。


| 字段 | 数量 |
| --- | --- |
| totalTimeMinutes | 1 |
| estimatedTimeMinutes | 3 |
| timeRange | 0 |
| timeUnknown | 3 |
| difficultyUnknown | 0 |
| servingUnknown | 2 |
| candidate | 0 |
| 来源未知的食材节点 | 2 |
| 组成未核全 | 10 |
| 未闭合食谱 | 0 |
| 对象×目标未知 | 59 |

时间缺口包含区间和估计，不能与其相加。自动快照只按计算段常见格式捕获单一数量，步骤按操作段解析。校正由执行代理对照原文标注，尚无人工校正快照。下表前后值均可从 automatic.json、corrections.json 和 evidence.json 重建。自动阶段未推成分和依赖，后两列列出校正新增。


| 食谱 | 自动量 | 校正量 | 自动单位 | 校正单位 | 成分 | 依赖 |
| --- | --- | --- | --- | --- | --- | --- |
| [R06](#E06) | 4 | 6 | g、个 | g、ml、个 | ∅ | 9 |
| [R08](#E08) | 0 | 10 | ∅ | g、ml、瓣、颗 | ∅ | 7 |
| [R18](#E18) | 3 | 7 | g | g、ml | ∅ | 6 |
| [R24](#E24) | 11 | 11 | g、ml、片 | g、ml、片 | 花生酱→花生 | 4 |

## 3 · 六组查询实测

Y 为符合，N 为确认不符合，U 为无法确定。集合以去重 ID 表示，数值按十进制规范化。原始行保存在 cq*.rows.json，CQ1 和 CQ3 通过 queries.py 对明细按对象或方案归组，比较结果见 cq_diff.json。


| 查询 | 比对状态 | 实际 | 预期 | 漏报 | 多报 | 变更 | 重键 | 草案重键 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cq1a | DRAFT_MATCH | 4 | 4 | 0 | 0 | 0 | 0 | 0 |
| cq1b | DRAFT_MATCH | 4 | 4 | 0 | 0 | 0 | 0 | 0 |
| cq2 | DRAFT_MATCH | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| cq3 | DRAFT_MATCH | 4 | 4 | 0 | 0 | 0 | 0 | 0 |
| cq4 | DRAFT_MATCH | 5 | 5 | 0 | 0 | 0 | 0 | 0 |
| cq5 | DRAFT_MATCH | 3 | 3 | 0 | 0 | 0 | 0 | 0 |
| cq6 | DRAFT_MATCH | 4 | 4 | 0 | 0 | 0 | 0 | 0 |

### CQ1A · 纯素与排除项

目标 花生、虾。虾包括淡海水虾、虾仁、虾皮及直接提取物，贝类与海鲜泛称不推为虾。冲突优先，符合须有 OWL 纯素证据并逐项目标已核实排除。

符合 R18。未知 ∅。


| 食谱 | 判定 | 理由 | 命中项 | 证据 |
| --- | --- | --- | --- | --- |
| R06 | N | 冲突 | 鸡蛋 | [E06](#E06) |
| R08 | N | 冲突 | 猪肉 | [E08](#E08) |
| R18 | Y | 证据完整 | — | [E18](#E18) |
| R24 | N | 冲突 | 全脂牛奶,花生酱 | [E24](#E24) |

### CQ1B · 纯素与排除项

目标 花生、虾、葱（含洋葱）、姜、蒜。虾包括淡海水虾、虾仁、虾皮及直接提取物，贝类与海鲜泛称不推为虾。冲突优先，符合须有 OWL 纯素证据并逐项目标已核实排除。

符合 R18。未知 ∅。


| 食谱 | 判定 | 理由 | 命中项 | 证据 |
| --- | --- | --- | --- | --- |
| R06 | N | 冲突 | 鸡蛋 | [E06](#E06) |
| R08 | N | 冲突 | 洋葱,猪肉,蒜 | [E08](#E08) |
| R18 | Y | 证据完整 | — | [E18](#E18) |
| R24 | N | 冲突 | 全脂牛奶,花生酱 | [E24](#E24) |

### 逐目标证据

下表只核配料目标，未加入纯素条件。＋为存在，−为已核实排除，？为未知。证据节点、未决候选及缺口见 target_coverage.csv，配方未披露时不从空白反推排除。


| 编号 | 花生 | 虾 | 葱 | 姜 | 蒜 |
| --- | --- | --- | --- | --- | --- |
| [R06](#E06) | ？ | ？ | ？ | ？ | ？ |
| [R08](#E08) | ？ | ？ | ＋ | ？ | ＋ |
| [R18](#E18) | − | − | − | − | − |
| [R24](#E24) | ＋ | ？ | ？ | ？ | ？ |

### CQ2 · 总时间 ≤20 分钟且星级 ≤2

只接受原文无矛盾的单一完成时间。含约、预计的值、区间或仅局部计时均排除。小时转分钟乘 60，未按步骤时长猜总量。


| 食谱 | 分钟 | 星级 | 来源 |
| --- | --- | --- | --- |
| R06 | 15 | 2 | R06:5 |


| 食谱 | 估计分钟 | 范围或缺口 | 行号 |
| --- | --- | --- | --- |
| [R08](#E08) | 15.0 | 原文近似 | R08:3 |
| [R18](#E18) | 210.0 | 原文近似 | R18:5 |
| [R24](#E24) | 20.0 | 原文近似 | R24:3 |

### CQ3 · 仅炒锅

合格方案的热设备集合须严格等于 {Wok}，刀、碗等辅助工具不计。含糊的锅不推为炒锅，方案不完整且没有合格项时未知。符合 R08。未知 R06、R18、R24。


| 食谱 | 方案 | 判定 | 主热设备 | 原文工具及行号 |
| --- | --- | --- | --- | --- |
| R06 | R06_P1 | U | — | Pot:34 Bowl:33 Spatula:35 |
| R08 | R08_P1 | Y | Wok | Wok:41 |
| R18 | R18_P1 | U | — | Pot:32 Lid:33 Spoon:36 |
| R24 | R24_P1 | U | — | Pot:13 Basin:13 |

### CQ4 · 必要前置

查询 R18_S06，仅依据有证据的依赖。

直接前置 R18_S05。

仅间接前置 R18_S01、R18_S02、R18_S03、R18_S04。

全部前置 R18_S01、R18_S02、R18_S03、R18_S04、R18_S05。


| 食谱 | 步骤 | 关系 | 前置动作 |
| --- | --- | --- | --- |
| R18 | R18_S01 | indirect | 1. 把银耳、莲子用清水浸泡 2 个小时，红枣浸泡 10 - 20 分钟，枸杞洗净，备用 |
| R18 | R18_S02 | indirect | 2. 在锅中倒入 600ml 水，烧开后依次放入银耳、莲子、红枣 |
| R18 | R18_S03 | indirect | 3. 等待水再次烧开后，盖上锅盖，转至中火继续熬 |
| R18 | R18_S04 | indirect | 4. 熬到大约 1 小时后，放入 5g - 10g 冰糖和 5g - 6g 枸杞，转至小火熬 |
| R18 | R18_S05 | direct | 5. 小火继续熬 30 分钟，此时银耳开始呈现粘稠状态 |

### CQ5 · 食用油 I01

先沿 usedInRecipe 反查，再限制投料自身引用 I01。泛称油、猪油和酱料成分不计。


| 食谱 | 事件 | 角色 | 类型 | 数值 | 下界 | 上界 | 单位 | 原文 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R06 | R06_U34 | 辅料 | Range | — | 5 | 10 | ml | 4. 热锅，锅内放入 5ml - 10ml 食用油 |
| R06 | R06_U36 | 辅料 | Range | — | 5 | 10 | ml | 6. 锅内放入 5ml - 10ml 食用油，倒入西红柿，炒至变软 |
| R08 | R08_U28 | 辅料 | Exact | 15 | — | — | ml | - 食用油 (15ml) |

### CQ6 · OWL 自动分类

交集已断言核对。明确快手的配方含蛋、存在未决配料或来源缺口，故快手纯素为空。未达到两篇覆盖目标，另用合成阳性样例验证。


| 类别 | 篇数 | 全部编号 |
| --- | --- | --- |
| QuickRecipe | 1 | R06 |
| VeganRecipe | 1 | R18 |
| VegetarianRecipe | 1 | R18 |
| MeatRecipe | 1 | R08 |
| QuickVeganRecipe | 0 | ∅ |

## 3.1 · 三方逐键对照

两次系统输出分别取自 P3 前归档和本轮查询。按固定参数、列序、事件 ID 与步骤 ID 比较，重复键单独检查。表中为每组在三方键并集内的逐列相同行数。CQ1 分为 a、b 两组参数。


| 查询 | 主键 | 旧系统/g | 本轮/g | 本轮/草案 | 草案/g |
| --- | --- | --- | --- | --- | --- |
| cq1a | id | 4/4 | 4/4 | 4/4 | 4/4 |
| cq1b | id | 4/4 | 4/4 | 4/4 | 4/4 |
| cq2 | id | 1/1 | 1/1 | 1/1 | 1/1 |
| cq3 | id,plan | 4/4 | 4/4 | 4/4 | 4/4 |
| cq4 | id,step | 5/5 | 5/5 | 5/5 | 5/5 |
| cq5 | id,usage | 3/3 | 3/3 | 3/3 | 3/3 |
| cq6 | id,class | 4/4 | 4/4 | 4/4 | 4/4 |

试建三方无逐列差异。

### 审校身份、完整性和粒度

g 披露身份为 AI，strict_human_blind 为 false，版本 1.1。复核元数据中 9 个文件的字节数和摘要、A 阶段双摘要、两套参数、24 篇标题、路径、类别、试建标志和 SHA-256。逐条按行号取非空行并以斜线连接，108 条 evidence.csv 引文一致。该检查能验证当前文件，无法证明阅读顺序。独立记录 raw_text 中有 17 条含拼接、注释或规范化，未视为逐字引文。

空表包与 g 的 blank_audit.json 摘要一致。元数据 SHA-256 为 083d5b97f4a25d5d7a43a5e93b54b6c1efa3260114dc98a485ca8059ce3715c6。三方逐键明细见 three_way.json，证据、版本及行号见 ai_evidence.json。

**角色差异**　g 的 A 阶段将本范围 3 条食用油记为 seasoning，B 阶段统一为辅料并改用完整原文行。事件、数量和单位一致。不能将 B 表相同解释为独立标注的每一列完全一致。

## 3.2 · 采用 AI 分母的复算

以 A 阶段 raw_ingredients、explicit_necessary_dependencies、各篇三态和目标格为独立输入。旧系统来自 reports/iterations/pre_p3/baseline.zip。g 自报针对旧系统。表中每格为分子/分母与百分比，十进制四舍五入到百分数小数点后两位。零分母写 N/A。

### 试建 4 篇


| 指标 | g自报 | 旧系统复算 | 本轮复算 |
| --- | --- | --- | --- |
| 食材 · 严格按标记 | 未单报 | 34/34 · 100.00% | 34/34 · 100.00% |
| 食材 · 计入味素与米的口径 | 34/34 · 100.00% | 34/34 · 100.00% | 34/34 · 100.00% |
| 所有原词→投料 | 未单报 | 34/34 · 100.00% | 34/34 · 100.00% |
| 原词→投料或候选 | 未单报 | 34/34 · 100.00% | 34/34 · 100.00% |
| 直接边覆盖 | 24/26 · 92.31% | 24/26 · 92.31% | 26/26 · 100.00% |
| 传递可达覆盖 | 26/26 · 100.00% | 26/26 · 100.00% | 26/26 · 100.00% |
| 直接边精确率 | 24/24 · 100.00% | 24/24 · 100.00% | 26/26 · 100.00% |
| CQ1a U→Y | 0/0 · N/A | 0/0 · N/A | 0/0 · N/A |
| CQ1b U→Y | 0/0 · N/A | 0/0 · N/A | 0/0 · N/A |
| CQ3 U→Y | 0/3 · 0.00% | 0/3 · 0.00% | 0/3 · 0.00% |
| 筛查合计 U→Y | 0/3 · 0.00% | 0/3 · 0.00% | 0/3 · 0.00% |
| 目标未知→核实排除 | 0/12 · 0.00% | 0/12 · 0.00% | 0/12 · 0.00% |

以上 g 自报列按 adjudication.json 明确分数及 README 全集覆盖项记录。分数或百分比复算不符项为 ∅。未单报表示没有明确分数。原词全集的两项比率还按 JSON 中提供的比率字段另行核验，详见 raw_rates。候选只证明系统有所记录，不能视为实际投料。

**审校材料内部差异**　g 的 adjudication.md 表 3e 与 adjudication.json 对试建及其余 20 篇的未知格分配不同。按 A 阶段的逐目标状态重新计数，总数不变，分组采用可逐格复算的 JSON 数值。两种分组的分子都为零，百分比不能揭示此差异。


| 范围 | g正文 | g结构化 | A逐格复算 | 未知格分布 |
| --- | --- | --- | --- | --- |
| pilot_4 | 0/11 | 0/12 · 0.00% | 0/12 · 0.00% | R06×5、R08×3、R18×0、R24×4 |

### 分母与未匹配原因

优先匹配同一食谱、证据行和规范词。粒度差异使用显式别名表、同谱唯一同料或总量对多次事件，每个 g 条目至多计一次。匹配证明食材映射，不保证角色和数量一致。

依赖以有向步骤对精确匹配；传递可达另由查询图 precedes 验证。阶段 A 参照不因本轮修订而删边。


| 阶段 | 仅g直接边 | 仅系统直接边 | g边不可达 |
| --- | --- | --- | --- |
| 旧系统 | R08_S01→R08_S04、R08_S03→R08_S05 | ∅ | ∅ |
| 本轮 | ∅ | ∅ | ∅ |

R08 第 40 行准备的洋葱和调味料由第 43 行使用，第 42 行盛起的肉在第 44 行回锅。两条产物依赖原先仅间接可达，本轮补为直接边。

三项诊断的事件、候选、依赖、可达性、未知编号和目标格详见 ai_metrics.json。review/g/ 下的 review_meta.json、independent_review.json、evidence.csv、expected_g.json、expected_pilot_g.json、adjudication.json、blank_audit.json 为只读输入，gold_patch_suggestion.json 只供复核，未执行补丁。

## 4 · 与旧草案的分层指标

按食谱比较正集。P 为精确率，R 为召回率，F1 取 2TP/(2TP+FP+FN)，分母为零记 N/A。三态可判定率为 (总数−未知)/总数，末列为草案未知且实际符合。其余查询只比返回集，不将 OWL 未推得当成负例。


| 分组 | 任务 | 总数 | TP | FP | FN | P | R | F1 | 未知 | 可判定率 | 草案U实测Y数 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 试建 | cq1a | 4 | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 | 0 | 1.0 | 0 |
| 试建 | cq1b | 4 | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 | 0 | 1.0 | 0 |
| 试建 | cq2 | 4 | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 | — | — | — |
| 试建 | cq3 | 4 | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 | 3 | 0.25 | 0 |
| 试建 | QuickRecipe | 4 | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 | — | — | — |
| 试建 | VeganRecipe | 4 | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 | — | — | — |
| 试建 | VegetarianRecipe | 4 | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 | — | — | — |
| 试建 | MeatRecipe | 4 | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 | — | — | — |
| 试建 | QuickVeganRecipe | 4 | 0 | 0 | 0 | N/A | N/A | N/A | — | — | — |

## 5 · 隔离回归与迭代

合成图命名空间 urn:fixture:recipe#，由 tests/fixtures/build.py 每次新建，未加入语料。测试名中 Q、V、T、M、X 对应快手、纯素、蛋奶素、含肉、快手纯素，末位是排除花生判定。下表为真实 pytest 记录，构建类读取当前数据，其余为隔离样例和状态逻辑测试。


| 范围 | 用例 | 状态 |
| --- | --- | --- |
| 构建 | test_annotations | PASSED |
| 构建 | test_baseline | PASSED |
| 隔离 | test_fixture_valid | PASSED |
| 隔离 | test_reject[steps] | PASSED |
| 隔离 | test_reject[stars] | PASSED |
| 隔离 | test_reject[negative] | PASSED |
| 隔离 | test_reject[range] | PASSED |
| 隔离 | test_reject[mixed] | PASSED |
| 隔离 | test_reject[noUsage] | PASSED |
| 隔离 | test_reject[noRef] | PASSED |
| 隔离 | test_reject[self] | PASSED |
| 隔离 | test_reject[two] | PASSED |
| 隔离 | test_reject[three] | PASSED |
| 隔离 | test_reject[cross] | PASSED |
| 隔离 | test_reject[duplicate] | PASSED |
| 隔离 | test_reject[unproved] | PASSED |
| 隔离 | test_reject[conflict] | PASSED |
| 隔离 | test_diet[unknown-Q-U] | PASSED |
| 隔离 | test_diet[chicken-QM-N] | PASSED |
| 隔离 | test_diet[peanut-QVTX-N] | PASSED |
| 隔离 | test_diet[whole-QVTX-Y] | PASSED |
| 隔离 | test_diet[egg-QT-N] | PASSED |
| 隔离 | test_diet[mushroom-QVTX-Y] | PASSED |
| 隔离 | test_diet[nested-Q-U] | PASSED |
| 隔离 | test_diet[nestedMeat-QM-N] | PASSED |
| 隔离 | test_diet[partialPeanut-Q-N] | PASSED |
| 隔离 | test_diet[unverified-QVTX-U] | PASSED |
| 隔离 | test_diet[pending-Q-U] | PASSED |
| 隔离 | test_diet[open-Q-U] | PASSED |
| 隔离 | test_wrong_enum | PASSED |
| 隔离 | test_inconsistency_and_recovery | PASSED |
| 隔离 | test_time | PASSED |
| 隔离 | test_equipment[knife-Y] | PASSED |
| 隔离 | test_equipment[and-N] | PASSED |
| 隔离 | test_equipment[or-Y] | PASSED |
| 隔离 | test_equipment[unknown-U] | PASSED |
| 隔离 | test_paths_reverse_empty | PASSED |
| 隔离 | test_missing_robot | PASSED |
| 隔离 | test_dl_negative | PASSED |
| 构建 | test_queries | PASSED |
| 构建 | test_source_coverage | PASSED |
| 隔离 | test_range_pass | PASSED |
| 隔离 | test_missing_quantity_path | PASSED |
| 隔离 | test_serving_bounds[pair] | PASSED |
| 隔离 | test_serving_bounds[equal] | PASSED |
| 隔离 | test_serving_bounds[withReason] | PASSED |
| 隔离 | test_serving_bounds[onlyMin] | PASSED |
| 隔离 | test_serving_bounds[onlyMax] | PASSED |
| 隔离 | test_serving_bounds[reverse] | PASSED |
| 隔离 | test_serving_bounds[zeroMin] | PASSED |
| 隔离 | test_serving_bounds[zeroMax] | PASSED |
| 隔离 | test_serving_bounds[negativeMin] | PASSED |
| 隔离 | test_serving_bounds[negativeMax] | PASSED |
| 隔离 | test_serving_bounds[andSize] | PASSED |
| 隔离 | test_unverified_alternatives | PASSED |
| 隔离 | test_only_animal_superclass | PASSED |
| 隔离 | test_draft_status | PASSED |
| 构建 | test_diagnostics | PASSED |
| 隔离 | test_optional_alliums[added-N] | PASSED |
| 隔离 | test_optional_alliums[pending-U] | PASSED |
| 隔离 | test_optional_alliums[omitted-U] | PASSED |
| 构建 | test_ai_reference_integrity | PASSED |
| 构建 | test_source_specific_boundaries | PASSED |
| 隔离 | test_restatement_and_equal_doses[1] | PASSED |
| 隔离 | test_restatement_and_equal_doses[2] | PASSED |

隔离用例将同一次 15 ml 投油分别记在材料和步骤中，按事件标识只返回一次。增加第二次同量投入后返回两次。该检查验证图上的事件计数，原文事件边界由逐行复核确定。贯穿样例用 18 分钟、2 星和菌菇加盐。酱料未披露时判断未知，仅有快手；有鸡肉提取物时确认不符且含肉；完整植物配方即使含花生也属于纯素，但排花生筛查不符；完整并排除花生时符合。三种已知时间边界、估算与缺失、炒锅共用与替代、并行汇合、长环、强制含蛋为纯素导致不一致及去掉断言后恢复均在上表分组检查。

非法传递属性非自反声明触发 ROBOT 退出 1，目标违规为 `Use of non-simple property in irreflexive property axiom <http://example.org/ontology/recipe#precedes> [IrreflexiveObjectProperty(<http://example.org/ontology/recipe#precedes>) in OntologyID(OntologyIRI(<http://example.org/ontology/recipe>) VersionIRI(<null>))]`。模拟缺少 ROBOT 的 SKIP 是用例内部预期，实际环境已安装。

Windows 下先解析 robot.cmd 绝对路径；区间上限使用 RDFLib 方括号访问以避开同名字符串方法；Owlready2 用二进制流离线加载，避免 Windows 驱动器路径解析错误。各项已复测。最初将不同谱的未知来源食用油拆成不同标识，核查后将共用词项 I01 固定，仍保持来源未知。详见 docs/06_iteration_log.md。

## 6 · 待审校事项

独立审校者只接收 review/blank.zip，依据 RULES.md、index.csv、source/ 和 parameters*.json 独立填写空表，完成后才可查看草案、输出或本报告。后续核对材料包括 tests/gold/review.json、tests/gold/evidence.csv、tests/gold/checklist.csv、reports/cq_diff.json 和 reports/adjudication_queue.csv。用户指定 AI 复核单独存放在 review/g/，不会改写原草案。保留历史，裁决后以新版本登记摘要，再按同一提交重建。重点核对食用油来源、白糖植物口径、腊肠成分、可选项、时间冲突、设备泛称及分步总量。下列核对依据按食谱列出，证据明细见附录。


| 食谱 | 未决 | 原文与处理 |
| --- | --- | --- |
| [R06](#E06) | - | 番茄虽可选但31与36行实用；油按34及36分次，前批蛋盛出后复用锅 |
| [R08](#E08) | - | 调味表油15ml与操作1大匙按同次保留两种原文，不重复计算；原锅复用；40行的洋葱与调味料供43行使用，42行盛起的肉供44行使用 |
| [R18](#E18) | - | 31和34明确选枸杞；浸泡用水另作过程介质，冰糖分次投 |
| [R24](#E24) | - | 依45行用醋；50行确认花生酱和牛奶，未披露完整配方；49行另加建议不属于基准 |

## 7 · 环境与重建

运行开始 2026-12-26 00:28:33 +0800。

Windows-10-10.0.19045-SP0，Python 3.12.13，ROBOT version 1.9.11，HermiT 1.3.8.1099，openjdk version "21.0.13.1" 2026-11-17 LTS。

依赖 Markdown 3.11.5，Pygments 2.21.1，colorama 0.4.6，html5rdf 1.2.1，iniconfig 2.3.1，owlready2 0.51，owlrl 7.6.2，packaging 26.4，pip 26.3.1，pluggy 1.7.0，prettytable 3.19.0，pyparsing 3.3.4，pyshacl 0.40.2，pytest 9.2.0，rdflib 7.6.0，wcwidth 0.9.6。

使用项目隔离环境及下载并校验的本地 ROBOT。下列 PowerShell 在项目根目录运行。每次评估按 0、1、2 表示 PASS、FAIL、PARTIAL，查看 summary.json 和 pytest.stdout。

~~~powershell
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:PYTHONUTF8 = '1'
$env:PATH = "$PWD\.tools;$PWD\.venv\Scripts;$env:PATH"
if (!(Test-Path .venv\Scripts\python.exe)) {
  uv venv --python 3.12.13 --seed .venv
  if ($LASTEXITCODE) { throw 'venv' }
}
python -m pip install -r requirements.txt
if ($LASTEXITCODE) { throw 'dependencies' }
java -version
if ($LASTEXITCODE) { throw 'Java required for full evaluation' }
New-Item .tools -ItemType Directory -Force | Out-Null
if (!(Test-Path .tools\robot.jar)) {
  curl.exe -fLsS --retry 3 https://github.com/ontodev/robot/releases/download/v1.9.11/robot.jar -o .tools/robot.jar
}
if ((Get-FileHash .tools\robot.jar).Hash -ne '53cd275c8e4c0dad1fc2c1c34174876795cd7d6b6926e1444adcbb0cb3c7ab26') {throw 'ROBOT digest mismatch'}
  '@java -Xmx3g -jar "%~dp0robot.jar" %*' | Set-Content -Encoding ascii .tools/robot.cmd
robot validate-profile --help
if ($LASTEXITCODE) {throw 'ROBOT preflight'}
function Invoke-RecipeStage([string]$File, [string[]]$Flags) {
  python "scripts/$File.py" @Flags
  if ($LASTEXITCODE -ne 0) { throw $File }
}
Invoke-RecipeStage 00_sample_corpus
Invoke-RecipeStage 01_extract_terms
foreach ($phase in 'pilot','full') {
  $flags = @()
  if ($phase -eq 'pilot') {$flags = @('--pilot')}
  Invoke-RecipeStage 02_build_tbox $flags
  Invoke-RecipeStage 03_build_abox $flags
  python scripts/04_run_evaluation.py @flags
  $rc = $LASTEXITCODE
  if ($rc -notin @(0,2)) {throw "Evaluation failed in $phase"}
}
exit $rc
~~~

版本和摘要见当前报告目录的 environment.json、G3.json、G5_build.json 及共用的 reports/G0.json。诊断和基线差异见 diagnostics.json。原文与字段由 data/corpus_manifest.json、data/evidence.json、data/review_queue.csv 定位。六份查询与逐列比较分别位于 tests/queries/ 和 cq_diff.json。试建的数据和本体位于 reports/pilot/data 及 reports/pilot/ontology。

## 8 · 原文索引与投料核查

附录仅摘录建模相关原文，保留锁定行号。每个编号链接均指向本报告内部。计量按原文保留，约数只作定性记录。

<a id="E06"></a>

### E06 · R06 西葫芦炒鸡蛋

`dishes/vegetable_dish/西葫芦炒鸡蛋/西葫芦炒鸡蛋.md`

SHA-256 `84c063778e12767e012fe968536af526e75645750b33e20df7aa9f05246c5302`


| 事件 | 食材 | 角色 | 类型 | 规范量 | 单位 | 步骤 |
| --- | --- | --- | --- | --- | --- | --- |
| R06_U23 | 西葫芦 | 主料 | Exact | 500 | g | 2,7 |
| R06_U24 | 西红柿 | 主料 | Exact | 100 | g | 1,6 |
| R06_U25 | 鸡蛋 | 主料 | Exact | 3 | 个 | 3,5,8 |
| R06_U34 | 食用油 | 辅料 | Range | 5–10 | ml | 4 |
| R06_U36 | 食用油 | 辅料 | Range | 5–10 | ml | 6 |
| R06_U27 | 盐 | 调料 | Exact | 6 | g | 7 |

直接边（前步>后步） `1>6 2>7 3>5 4>5 5>6 6>7 5>8 7>8 8>9`

~~~text
01  # 西葫芦炒鸡蛋的做法
05  西葫芦炒鸡蛋是一道清爽可口的家常快手菜，西葫芦软嫩多汁、鸡蛋鲜香松软，加入西红柿后更添酸甜风味，十分下饭。鸡蛋提供优质蛋白质和卵磷脂，西葫芦含有丰富的维生素 C 和膳食纤维，搭配食用营养均衡。制作过程简单，对新手非常友好，从备料到出锅一般初学者只需 15 分钟即可完成。
07  预估烹饪难度：★★
11  ## 必备原料和工具
13  - 西葫芦
14  - 鸡蛋
15  - 西红柿（可选）
16  - 食用盐
17  - 食用油
19  ## 计算
21  按照 2 人的份量：
23  - 西葫芦 500g
24  - 西红柿 100g
25  - 鸡蛋 3 个
26  - 食用油 10-20ml
27  - 食用盐 6g
29  ## 操作
31  1. 西红柿洗净，切成小块，备用
32  2. 西葫芦洗净，切成边长约为 4cm 的菱形，备用
33  3. 打三个鸡蛋到碗里，打散搅匀，备用
34  4. 热锅，锅内放入 5ml - 10ml 食用油
35  5. 倒入鸡蛋，保持翻炒至鸡蛋成固体，用锅铲分成小块后盛到碗里，备用
36  6. 锅内放入 5ml - 10ml 食用油，倒入西红柿，炒至变软
37  7. 倒入西葫芦一起翻炒均匀，放入 6g 食用盐，将火调小然后**等待 4 - 5 分钟**
38  8. 倒入备用的鸡蛋，中火翻炒 15 秒
39  9. 关火，盛盘
41  ## 附加内容
~~~

<a id="E08"></a>

### E08 · R08 洋葱炒猪肉

`dishes/meat_dish/洋葱炒猪肉.md`

SHA-256 `8e1d7319527b7365b2d0af4f283631719e9490b1de929c1106de3ad8c1c2cc0f`


| 事件 | 食材 | 角色 | 类型 | 规范量 | 单位 | 步骤 |
| --- | --- | --- | --- | --- | --- | --- |
| R08_U22 | 洋葱 | 主料 | Exact | 1 | 颗 | 1,4 |
| R08_U23 | 猪肉 | 主料 | Exact | 250 | g | 1,2,3,5 |
| R08_U24 | 蒜 | 调料 | Exact | 3 | 瓣 | 1,3 |
| R08_U28 | 食用油 | 辅料 | Exact | 15 | ml | 2 |
| R08_U29 | 黑胡椒 | 调料 | Exact | 1.25 | g | 1,4 |
| R08_U30 | 酱油 | 调料 | Exact | 30 | ml | 1,4 |
| R08_U31 | 糖 | 调料 | Exact | 15 | g | 1,4 |
| R08_U32 | 麻油 | 调料 | Exact | 5 | ml | 1,4 |
| R08_U33 | 番茄酱 | 调料 | Exact | 15 | ml | 1,4 |
| R08_U34 | 料酒 | 调料 | Exact | 15 | ml | 1,4 |

直接边（前步>后步） `1>2 2>3 3>4 4>5 5>6 1>4 3>5`

~~~text
01  # 洋葱炒猪肉的做法
03  这是一道家常风味小炒，咸中带甜，酱香浓郁，洋葱炒软后滋味温和，搭配嫩滑猪肉片非常下饭。猪肉提供优质蛋白质和 B 族维生素，洋葱含膳食纤维和多种抗氧化物，开胃助消化。操作简单，新手也能轻松上手，预计制作时长仅需 15 分钟。
05  预估烹饪难度：★★★
09  ## 必备原料和工具
11  - 洋葱
12  - 猪肉片
13  - 蕃茄酱
14  - 麻油
16  ## 计算
18  每份：
20  食材
22  - 洋葱 一颗 （是主角，喜欢吃洋葱可以多半颗～一颗）
23  - 猪肉 (250g)
24  - 蒜头 （3 瓣）
26  调味料
28  - 食用油 (15ml)
29  - 黑胡椒 (1.25g)
30  - 酱油 (30ml)
31  - 糖 (15g)
32  - 麻油 (5ml)
33  - 番茄酱 (15ml)
34  - 料酒 (15ml)
36  备注：可以考虑购买[茶匙，大匙](https://www.sohu.com/a/127293243_570657)来精准确定用料的量。
38  ## 操作
40  1. 洋葱切片，猪肉，蒜头拍碎，以及混合上述调味料备用
41  2. 炒锅内倒入 1 大匙食用油（等待 10 秒让油温升高），倒入猪肉
42  3. 炒至变色后下蒜头炒香盛起备用
43  4. 原锅下洋葱翻炒 3~4 分钟后加入调味料炒匀
44  5. 下刚盛起备用的猪肉翻炒至猪肉熟后
45  6. 待猪肉熟后再翻炒 1、2 分钟即可起锅
47  ## 附加内容
49  - 猪肉可选猪肩肉片或是切好的肉丝看个人喜好
51  ### 参考资料
53  - [爱料理](https://icook.tw/)
~~~

<a id="E18"></a>

### E18 · R18 银耳莲子粥

`dishes/soup/银耳莲子粥/银耳莲子粥.md`

SHA-256 `26b2d70247e989e283a21319280f9f2e38bab15b21be2019127717cf6235d404`


| 事件 | 食材 | 角色 | 类型 | 规范量 | 单位 | 步骤 |
| --- | --- | --- | --- | --- | --- | --- |
| R18_U23 | 银耳 | 主料 | Exact | 60 | g | 1,2 |
| R18_U24 | 莲子 | 辅料 | Exact | 20 | g | 1,2 |
| R18_U25 | 红枣 | 辅料 | Exact | 6 | g | 1,2 |
| R18_U26 | 枸杞 | 辅料 | Range | 5–6 | g | 1,4 |
| R18_U32 | 水 | 辅料 | Exact | 600 | ml | 2 |
| R18_U34 | 冰糖 | 调料 | Range | 5–10 | g | 4 |
| R18_U36 | 冰糖 | 调料 | Range | 5–10 | g | 6 |

直接边（前步>后步） `1>2 2>3 3>4 4>5 5>6 6>7`

~~~text
01  # 银耳莲子粥的做法
05  银耳莲子粥清甜润滑，银耳软糯、莲子绵密，是常见的滋补粥品。富含天然胶质、膳食纤维及多种微量元素，有助养心安神。制作需经历浸泡和慢熬，对新手的耐心是个考验，全程大约需要 3.5 小时。
07  预估烹饪难度：★★★★
11  ## 必备原料和工具
13  - 银耳
14  - 去心莲子
15  - 红枣
16  - 枸杞（可选）
17  - 冰糖
19  ## 计算
21  按照 1 人的份量：
23  - 银耳 60g
24  - 去心莲子 20g
25  - 红枣 6g
26  - 枸杞 5-6g
27  - 冰糖 10-20g
29  ## 操作
31  1. 把银耳、莲子用清水浸泡 2 个小时，红枣浸泡 10 - 20 分钟，枸杞洗净，备用
32  2. 在锅中倒入 600ml 水，烧开后依次放入银耳、莲子、红枣
33  3. 等待水再次烧开后，盖上锅盖，转至中火继续熬
34  4. 熬到大约 1 小时后，放入 5g - 10g 冰糖和 5g - 6g 枸杞，转至小火熬
35  5. 小火继续熬 30 分钟，此时银耳开始呈现粘稠状态
36  6. 再次放入 5g - 10g 冰糖，用勺子搅拌 5 - 10 分钟
37  7. 关火，用勺子盛出
39  ## 附加内容
41  - 当银耳呈现粘稠状态时，需要用勺子及时搅拌，防止银耳糊在锅底
~~~

<a id="E24"></a>

### E24 · R24 麻辣减脂荞麦面

`dishes/staple/麻辣减脂荞麦面.md`

SHA-256 `842c2e5a99448688cdbff763e1e56e3908c2d8e28f285396ba0e9541249ee6ce`


| 事件 | 食材 | 角色 | 类型 | 规范量 | 单位 | 步骤 |
| --- | --- | --- | --- | --- | --- | --- |
| R24_U26 | 荞麦面 | 主料 | Exact | 100 | g | 2 |
| R24_U27 | 娃娃菜 | 主料 | Exact | 8 | 片 | 1,2 |
| R24_U28 | 生菜 | 主料 | Exact | 6 | 片 | 1,4 |
| R24_U29 | 火锅底料 | 调料 | Exact | 25 | g | 3 |
| R24_U30 | 花生酱 | 调料 | Exact | 15 | g | 3 |
| R24_U31 | 全脂牛奶 | 主料 | Exact | 150 | ml | 3 |
| R24_U32 | 生抽 | 调料 | Exact | 6 | ml | 3 |
| R24_U33 | 辣椒油 | 调料 | Exact | 10 | ml | 3 |
| R24_U34 | 醋 | 调料 | Exact | 20 | ml | 5 |
| R24_U35 | 花椒油 | 调料 | Exact | 10 | ml | 5 |
| R24_U36 | 水 | 辅料 | Exact | 500 | ml | 2 |

直接边（前步>后步） `1>2 2>3 3>4 4>5`

~~~text
01  # 麻辣减脂荞麦面的做法
03  麻辣汤底融合了火锅底料与花生酱、牛奶，口感浓郁顺滑，带有鲜明麻辣风味。搭配高纤维荞麦面与新鲜蔬菜，低卡饱腹，适合减脂期享用。做法毫无难度，无需厨艺基础，全程约 20 分钟即可端锅开吃。
05  预估烹饪难度：★★
09  ## 必备原料和工具
11  * 调味料：火锅底料、花生酱、全脂牛奶、生抽、辣椒油、醋、花椒油
12  * 原料：半干荞麦面、娃娃菜、生菜
13  * 洗菜盆、直径 18cm 的小锅
22  ## 计算
24  每份：
26  - 半干荞麦面 100g
27  - 娃娃菜 8 片（共 150g）
28  - 生菜 6 片（共 80g）
29  - 火锅底料 25g
30  - 花生酱 15g
31  - 全脂牛奶 150ml
32  - 生抽 6ml
33  - 辣椒油 10ml
34  - 醋 20ml
35  - 花椒油 10ml
36  - 水 500ml
38  ## 操作
40  1. 娃娃菜、生菜洗好，备用
41  2. 锅内倒入 500ml 水，开大火，将荞麦面和娃娃菜放进去，等待水沸腾
42  3. 水沸腾后，转小火，加入火锅底料、花生酱、牛奶、生抽、辣椒油，水开后煮 5 分钟
43  4. 加入生菜，再煮 2 分钟
44  5. 加入醋、花椒油，关火，直接端着小锅开吃。
46  ## 附加内容
48  * 一定要选半干荞麦面，口感最好
49  * 可以随意添加其他东西，比如火锅丸、蛋饺等
50  * 火锅底料、花生酱、牛奶一定要加，口味三大巨头
51  * 如果不能吃酸，可以不加醋
~~~

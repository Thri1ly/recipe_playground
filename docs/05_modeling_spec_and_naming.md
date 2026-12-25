# 建模规格 1.1
命名空间 http://example.org/ontology/recipe# 。类大驼峰、属性小驼峰。Rnn 为清单号，_Snn 按操作条目，_U行号 按投料证据，_P序号 为方案。食材词表代码固定，复合制品按谱拆分。中文和英文标签均必需，类和属性附中文定义。序号不表达依赖，主火源另记。下表同时用作生成输入，父类 - 表示业务根，⊥ 组内两两互斥（A 根、B 食材粒度、C 来源、D 动物、E 设备）。来源未知保留在 Ingredient。分类公式采用 PLAN §6.1，另设 VeganRecipe ⊥ NonVeganRecipe 和 MeatRecipe ⊥ VegetarianRecipe。无实际证据时仅允许未知。
列分别为标识、中文、父类、互斥组、定义。

```classes
Recipe 食谱 - A 可追溯的一份制作说明
Dish 菜品 - A 可由不同配方实现的成品
Ingredient 食材 - A 可投入制作的原料
IngredientUsage 投料记录 - A 具有独立计量与角色的一次投入或共有总量
QuantitySpecification 计量规格 - A 描述一条投料数量的表达
CookingStep 步骤 - A 特定做法内的动作条目
CookingMethod 技法 - A 可在多份说明中复用的处理方法
Equipment 设备 - A 制作中使用的器具
EquipmentPlan 设备方案 - A 同一做法下共同需要的器具组合
Allergen 过敏原 - A 按原料核查的过敏风险目标
Unit 计量单位 - A 用量的尺度或计数基准
Assessment 筛查记录 - A 针对一个对象和目标的证据判断
AtomicIngredient 原子食材 Ingredient B 本版无需拆分组成的单一原料
CompoundIngredient 复合配料 Ingredient B 组成可能包含多项的制品
PlantIngredient 植物原料 AtomicIngredient C 来源明确为植物
FungiIngredient 菌类原料 AtomicIngredient C 来源明确为真菌
MineralOrWaterIngredient 矿物或水 AtomicIngredient C 有证据的水或矿物原料
AnimalIngredient 动物原料 AtomicIngredient C 来源明确为动物
AnimalFleshIngredient 肉及水产 AnimalIngredient D 畜禽水产组织或明确提取物
EggOrDairyIngredient 蛋奶 AnimalIngredient D 蛋和乳及其明确制品
OtherAnimalIngredient 其他动物原料 AnimalIngredient D 动物来源且不属肉蛋奶
HeatCookware 主热设备 Equipment E 承担主体烹制的器具
PrepTool 辅助工具 Equipment E 用于备制或盛放的辅助器具
VeganBase 纯素基础 Ingredient - 植物真菌矿物或水
VegetarianBase 蛋奶素基础 Ingredient - 纯素基础或蛋奶
CompleteCompound 组成完整制品 CompoundIngredient - 有成员且清单经过核实的制品
VeganAllowed 纯素允许 Ingredient - 来源或全部成分满足纯素条件
VegetarianAllowed 蛋奶素允许 Ingredient - 来源或全部成分满足蛋奶素条件
ContainsFlesh 含肉食材 Ingredient - 自身或直接成分属于肉及水产
ContainsAnimal 含动物食材 Ingredient - 自身或直接成分属于动物来源
ListedRecipe 已核清单食谱 Recipe - 有实际投料且清单完整
QuickRecipe 快手食谱 Recipe - 明确总时间在二十分钟内含边界
VeganRecipe 纯素食谱 Recipe - 完整清单全部满足纯素条件
VegetarianRecipe 蛋奶素食谱 Recipe - 完整清单全部满足广义蛋奶素条件
MeatRecipe 含肉食谱 Recipe - 至少使用一项含肉食材
NonVeganRecipe 含动物食谱 Recipe - 至少一项含动物成分
QuickVeganRecipe 快手纯素食谱 Recipe - 同时满足快手与纯素条件
```

属性列为标识、中文、定义域、值域（小写类型属 XSD）、显式基数、逆、定义。1/+/?/* 为恰一、至少一、至多一、任意。~ 为推理或视图关系，所属关系用逆路径检查。CQ1、6 读来源与投料，CQ2、6 读时长，CQ3 读方案，CQ4 读前置，CQ5 读投料规格。输出键和测试见 01。每次核验后仅闭合有证据非空清单；成员枚举与显式路径严格相等。营养模块单向导入，NutritionalProfile 的 calories 为可选 decimal 千卡。

```properties
realizesDish 实现菜品 Recipe Dish ? - 指向做法所制作的菜品
hasIngredientUsage 采用投料 Recipe IngredientUsage + usageOfRecipe 连接实际投入记录
usageOfRecipe 投料归属 IngredientUsage Recipe ~ - 指出投料唯一所属做法
refersToIngredient 具体原料 IngredientUsage Ingredient 1 - 指向投料对应食材
hasQuantity 指定数量 IngredientUsage QuantitySpecification 1 - 关联投料的计量说明
usedAt 用于步骤 IngredientUsage CookingStep * - 关联该投料服务的步骤
usesIngredient 使用食材 Recipe Ingredient ~ usedInRecipe 由投料引用链得到的原料
usedInRecipe 用于食谱 Ingredient Recipe ~ - 指出直接使用该料的做法
hasComponent 直接组成 CompoundIngredient Ingredient * - 只展开一层的配方成员
hasAllergen 含过敏原 Ingredient Allergen * - 直接证据支持的风险项
hasStep 包括步骤 Recipe CookingStep + stepOfRecipe 连接制作动作
stepOfRecipe 步骤归属 CookingStep Recipe ~ - 指出步骤所属做法
usesMethod 应用技法 CookingStep CookingMethod * - 指向动作中的处理方式
directlyPrecedes 直接先于 CookingStep CookingStep * directlyDependsOn 必须先完成的直接关系
directlyDependsOn 直接依赖 CookingStep CookingStep ~ - 指向直接前置动作
precedes 先于 CookingStep CookingStep ~ dependsOn 直接或间接必须先完成
dependsOn 依赖 CookingStep CookingStep ~ - 指向所有必要前置动作
hasEquipmentPlan 设备选项 Recipe EquipmentPlan + - 指向一套设备组合
requiresEquipment 必需器具 EquipmentPlan Equipment * usedByPlan 指向方案要求的工具
usedByPlan 所属方案 Equipment EquipmentPlan ~ - 指出需要此器具的组合
hasUnit 计量标准 QuantitySpecification Unit ? - 指向原文计量尺度
hasAssessment 筛查依据 Ingredient Assessment + - 指向按目标核对的证据
ingredientListComplete 投料完整 Recipe boolean 1 - 实际投料集合是否已核全
componentListComplete 组成完整 CompoundIngredient boolean 1 - 直接成员是否已核全
listBasis 核验依据 Recipe string 1 - 对照清单和操作的核查理由
componentBasis 配方依据 CompoundIngredient string 1 - 直接成分清单的核查依据
candidate 未决选料 Recipe string * - 未能确定是否加入的候选项
sourceId 原文证据 Recipe string 1 - 可定位原文的证据包编号
originStatus 来源状态 Ingredient string 1 - 来源核对的状态
target 筛查目标 Assessment string 1 - 当前核查的对象词项
status 筛查结论 Assessment string 1 - 该目标的三态结果
basis 筛查依据说明 Assessment string 1 - 判定规则与证据编号
role 投料角色 IngredientUsage string 1 - 在本配方中承担的功能
isOptional 可选标记 IngredientUsage boolean 1 - 原文是否允许省略
usageEvidence 投料证据 IngredientUsage string 1 - 投料位置索引
quantityKind 数量类型 QuantitySpecification string 1 - 五类数量表达之一
rawQuantityText 原始计量 QuantitySpecification string ? - 原始投料语句
amount 数值 QuantitySpecification decimal ? - 单一数量的正数值
lower 下限 QuantitySpecification decimal ? - 闭区间起点
upper 上限 QuantitySpecification decimal ? - 闭区间终点
description 定性描述 QuantitySpecification string ? - 非数值用量说明
condition 条件 QuantitySpecification string ? - 用量依赖的变量
expression 表达式 QuantitySpecification string ? - 未折算的用量公式
missingReason 缺量原因 QuantitySpecification string ? - 含位置的缺量解释
difficultyLevel 难度 Recipe integer ? - 一至五星评级
difficultyUnknown 缺难度原因 Recipe string ? - 无可信难度的理由
servingSize 用餐人数 Recipe integer ? - 一份对应的明确人数
servingMin 人数下界 Recipe integer ? - 用餐规模下限
servingMax 人数上界 Recipe integer ? - 用餐规模上限
servingUnknown 人数缺口 Recipe string ? - 无单一人数的理由
totalTimeMinutes 总耗时 Recipe decimal ? - 含等待的明确总分钟
estimatedTimeMinutes 估计耗时 Recipe decimal ? - 仅作候选的分钟估值
timeRange 时长范围 Recipe string ? - 非单值时间依据
timeUnknown 时间缺口 Recipe string ? - 缺少明确总时间的原因
timeSource 时间依据 Recipe string 1 - 耗时语句的位置
stepIndex 步骤顺序 CookingStep integer 1 - 原文中的局部正序号
stepText 动作原文 CookingStep string 1 - 动作及加工状态描述
stepEvidence 步骤证据 CookingStep string 1 - 操作位置索引
edgeEvidence 依赖依据 CookingStep string * - 后继标识及依据
planComplete 方案完整 EquipmentPlan boolean 1 - 必需设备是否核全
compatible 方案相容 EquipmentPlan boolean 1 - 方案适用于基准操作
plansComplete 备选完整 Recipe boolean 1 - 可选方案是否核全
prerequisite 通用前提 EquipmentPlan string * - 与主热设备分列的火源等要求
```

## 人数数据约束（2026-12-26）

SHACL 要求三种记录方式互斥。明确人数填写一个正整数 servingSize。区间须同时填写唯一正整数 servingMin 与 servingMax，下界不大于上界，可另记无单一人数的理由。无人数时只记非空 servingUnknown。

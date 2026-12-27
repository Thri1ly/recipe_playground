# 风味证据与边界

2026-12-26 核对的公开资料。按可访问的搜索索引正文核对，链接用于人工复查。网站可能限流或要求地区访问，牛肉汤底菜原站直连本机返回 403，核对的是索引提供的完整配料、步骤和作者署名。未下载转载整篇正文。页面展示外链，只有点击时浏览器才打开外站。搭配并非营养、去过敏或食品安全保证。

| 编号 | 可核对页面 | 核对位置与本体对应 |
| --- | --- | --- |
| S1 | [ChefCoca · 美味牛肉汤食谱](https://chefcoca.com/zh/blogs/food-service-equipment-resources/delicious-beef-soup-recipes) | 预处理段说明料酒的用途及蔬菜甜味，汤料表列出胡萝卜、白萝卜。P01、P02、P03 用于牛肉炖煮。两种蔬菜单独试配和甜味强弱是本地建议。 |
| S2 | [西班牙橄榄油 · 柠檬烤鸡翅](https://oliveoilspain.cn/shi-pu/ning-meng-kao-ji-chi/) | 腌制及烘烤段用蜂蜜、柠檬，文末说明酸甜层次。P04、P06 把酸香映射为试验目标“解腻”。 |
| S3 | [下厨房 · 烤箱鸡翅](https://m.xiachufang.com/recipe/106061851/) | 原料分组及腌制段区分姜、柠檬和糖的用途。P05、P07、P08。 |
| S4 | [韩国旅游发展局 · 清蒸蜂蜜南瓜](https://chinese.visitkorea.or.kr/svc/contents/contentsView.do?vcontsId=182211) | 蜂蜜与南瓜一起蒸制，转用于南瓜片。P09 仅采用烹饪搭配。 |
| S5 | [百度经验 · 桂花蜂蜜蒸南瓜](https://jingyan.baidu.com/article/11c17a2c43e05eb547e39d2b.html) | 步骤 2–3 给瓜块撒糖后上锅。P10 取其中一种甜料试配。 |
| B1 | [美食天下 · 鸭哥哥CJ《清炖牛肉汤》](https://home.meishichina.com/recipe-150393.html) | [演练摘记](beef.txt) 保留牛肉 500 g、牛蹄筋 400 g、调料、炖锅及操作先后，以自己的话压缩为三步，水单列且不推量。摘记 L2 对应投料，L6 对应炖煮，原站步骤为 1–7。仅作临时个人底菜，不加入公开集或风味规则。 |

[独立 OWL 文件](../ontology/recipe_flavor_psv.ttl) 以 Source、Ingredient、Method、Flavor、Pair 五类表示证据。每个 Pair 必须同时匹配 main、side、uses、supports、cites，辅料自身还需 hasFlavor 和 suitableFor 两条关系。f:note 为证据与取舍摘要，f:trial 和 f:action 是本地试作用量和动作，未宣称来源给出这些数值。程序取首项非可选非水盐油投料作为主料近似，匹配全词及实际步骤中的技法词，排除否定表述和已有投料，不以菜名或食谱编号触发。词表覆盖有限，复杂复句、主料次序和烹饪阶段仍需人工复核。

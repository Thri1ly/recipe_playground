# 家常菜增补卷的来源和使用范围

2026-12-27 至 28 逐页读取正文，登记 232 份。逐菜署名、原页、抓取日期、版本、材料与操作所在字段、类别、许可范围和记录摘要见同目录的 sources.json。用中文菜名关联 recipes.txt，用 code 对照复核表。原页可能更新，重建使用仓内的事实记录，不在线抓取数据。

| 来源 | 篇数 | 内容与使用范围 |
|---|---:|---|
| [香港衞生署星級有營食肆運動](https://restaurant.eatsmart.gov.hk/b5/recipes.aspx) | 30 | 供稿机构见各条 author。© 香港特别行政区政府及各权利人。[版权声明](https://restaurant.eatsmart.gov.hk/b5/content.aspx?content_id=59)。摘记食材、份量和操作事实。 |
| [Omnivore’s Cookbook](https://omnivorescookbook.com/) | 48 | 原作者见各卡 author。© 各原作者。独立记录配方事实。 |
| [AJINOMOTO PARK](https://park.ajinomoto.co.jp/recipe/) | 146 | © 味の素株式会社等。[使用条款](https://www.ajinomoto.co.jp/terms/)。从各 Recipe 卡记录分量、用料与烹调事实。140 份为中華風，另有 3 份韩式、2 份和风、1 份西式。 |
| [福井県开放数据](https://www.pref.fukui.lg.jp/doc/dx-suishin/opendata/list_6.html) | 8 | 福井県 保健予防課、坂井農林総合事務所、奥越農林総合事務所，逐行注明部门与 CSV。[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，已译写、调整步骤划分和用量表示。 |

沿用首卷独立撰写的处理办法。前三组没有随本项目取得原网页内容的开放授权，限于事实数据和独立编写的中文操作说明。未打包原页、原文、媒体或商标图形。阅读、转用原材料请遵守原站条件，仓库许可证不覆盖第三方作品。来源单位未对本项目背书。新增菜使用站内通用插画占位。

[分组和来源复核](source_review.csv)记录网页材料组、原序号、所选分支和上游菜系。味之素 140 份中華風和 Omnivore’s Cookbook 45 份 Chinese（含 1 份兼标 Cantonese）合计 185 份，占新增的 79.7%。这是原站标注的中餐或中式风格，不据此断言传统流派。另 3 份仅标 Asian，香港与福井的 38 份不凭地名判定。英文站 48 份以先前取得的原页缓存核验，独立直连曾返回 403，无法保证日后仍可在线取回。

## 增补说明的依据

- [米量杯](https://park.ajinomoto.co.jp/contents/basic/cookrice/)只用于生米体积。[农林水产省猪肉部位](https://www.maff.go.jp/j/pr/aff/2009/pdf/aff2009_02_poster04.pdf#page=1)区分外脊与小里脊。ロースハム 按制品查配方，肩部肉片单列。
- [厂商问答](https://www.ajinomoto.co.jp/cookdo/safety/qa/)列出有双人装的品种。7 份保留原卡包装人数。另 5 份原卡只写 1 盒，选原卡链接中排首位的普通规格，同名双人装不能替代。净含量取厂商商品页的「内容量」。[麻婆茄子 120 克](https://www.ajinomoto.co.jp/products/detail/?ProductName=cookdo_1)、[四川式麻婆豆腐 106.5 克](https://www.ajinomoto.co.jp/products/detail/?ProductName=cookdo_2)、[青椒肉丝 100 克](https://www.ajinomoto.co.jp/products/detail/?ProductName=cookdo_4)、[四川香味炒肉 100 克](https://www.ajinomoto.co.jp/products/detail/?ProductName=cookdo_9)、[八宝菜 140 克](https://www.ajinomoto.co.jp/products/detail/?ProductName=cookdo_10)。登记取证时的产品编号，换版前核实实物。
- [香港食物安全中心微波烹调指引](https://www.cfs.gov.hk/english/programme/programme_rafs/programme_rafs_ft_01_02_mcfs.html)用于补充转动、静置与检查冷点。[英国政府家庭防火说明](https://www.gov.uk/government/publications/make-your-home-safe-from-fire/fire-safety-in-the-home-accessible-version)用于热油提示。[黑椒豆腐](https://omnivorescookbook.com/black-pepper-tofu/)用夹具夹纸去油，中文步骤另要求断热后原位冷却。
- [花生莲藕排骨汤](https://omnivorescookbook.com/lotus-root-soup-with-pork-ribs/)见原页导读装饰项和蘸汁分组。未选投料留在可选、待核与风险提示中，不计入采购合计或营养。完整修订见[问题清单](corrections.csv)和[动作对照](method_review.csv)。

## 读法

- 每行含菜名、原分量、原站可核的分钟数（横线表示不录入总时长）、投料、顺序步骤。问号标记可选投料。采用来源中一种明确做法，未选的替代方案和纯装饰可省。分次投同名料按次列出，步骤中的“首份”“余量”等与其一一对应。汆烫、冷却和蒸锅用水等不入菜的介质按步骤使用。
- 香港单位保留港两。米量杯每合 180 毫升，日杯为 200 毫升，英美杯沿用来源量杯。配方中的茶匙、汤匙和包装规格保留原单位。三分之一等无法无损表示为十进制的量保留分数文字，采购时单独核量。原站给重量与体积两种依据时取一种。商品调料按原卡品种和规格选用，名称对照见 note。过敏原、盐度和是否即食需另查实物包装。
- 总时间仅作计划参考。腌渍、冷藏、提前解冻等按步骤另核。原卡仅给状态时按状态收尾，未臆定秒数。家禽、蛋、肉和水产熟透，生熟分开，凉菜用可直接食用的原料和饮用水。冷藏、生熟处理和熟制终点有编辑性安全提示，不能只凭卡片计时判断熟度。食安依据见 v14/prep/sources.tsv。
- 摘要为 SHA-256。香港取完整 HTML 字节，福井取 CP932 解码后不含表头的指定数据行（JSON 数组），其余取 Recipe 的 author、name、datePublished、recipeIngredient、recipeInstructions、recipeYield、totalTime、recipeCuisine（缺项为 null）。JSON 均按 Python json.dumps 默认分隔、ensure_ascii=False、对象键排序后 UTF-8 编码。摘要变化需复核网页，不能用新页静默替换旧记录。

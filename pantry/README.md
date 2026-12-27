# 食材与调料目录

[看板](http://127.0.0.1:8743/#book) · [Excel 清单](ingredients.csv) · [RDF/OWL](ingredients.ttl) · [来源与摘要](sources.json) · [验证报告](REPORT.md) · [待辨词](review.tsv)

食谱库的“食材与调料查询”可查中英文、繁简和分类。输入“郫縣豆瓣醬”可见郫县豆瓣酱，输入“牛油”会提示辨别乳脂与牛体脂肪。检索框按名称片段过滤，最多展示 30 项。食谱库原搜索框也能搜菜谱实际投料的别名。厨房库存和忌口可以填目录里的英文或别名。复合料标签声明仍按具体名称单独填写，避免沿用另一制品的排除声明。

## 查询与录入

在仓库根目录用原 v1.3 虚拟环境运行。新版可单独启动，口令中的 `-Demo` 使该服务只使用 `.tools/demo-8743`。旧进程需自行选择是否更新，目录构建和验证都不写个人库。

~~~powershell
./notebook.ps1 start -Demo -Port 8743
Invoke-RestMethod 'http://127.0.0.1:8743/api/ingredients?q=oregano' -NoProxy
$env:PYTHONUTF8='1'
.venv/Scripts/python -c "import pantry; print(pantry.lookup('魚露'));print(pantry.search('牛油'))"
~~~

可粘贴的录菜示例。目录只识别原料栏中的完整词，标题、步骤和怪味、鱼香等风味名不产生投料。推荐用确定的非可选投料匹配。已知名词也不会帮用户确认复合配方或保存菜谱。

~~~text
调料核对汤
食材：郫縣豆瓣醬 3克、OREGANO 1g、魚露 2ml、Worcestershire sauce 3ml、羊肚菌 20克、肋眼牛排 100克、八角、香菜籽
步骤：煮熟。
~~~

`Catalog().base` 保持 v1.2 摘要，`catalog.overlay` 默认含 v1.3 分类与完整目录。`Library.graph` 另叠加调用者的个人快照。目录可独立通过 RDFLib 解析，无远程 imports。合图时仅去掉目录 ontology header。以下 SPARQL 可在独立目录和默认合图上使用。

~~~sparql
PREFIX d: <http://example.org/ontology/recipe/pantry#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?id ?zh ?en ?url ?key WHERE {
  ?item a d:Entry ; d:identifier ?id ; rdfs:label ?zh, ?en ;
        d:seasoning true ; d:inGroup/d:broader d:Group芳香原料 ;
        d:source ?url ; d:record ?key .
  FILTER(lang(?zh)="zh" && lang(?en)="en")
} ORDER BY ?id
~~~

`d:inGroup / d:broader` 是便于查词的两级目录。分组不声明配方、产地、菜系适用性或主料身份。`d:material` 仅标记基础原料类，含原植物、原组织、菌藻、香料、蛋奶等及部分粉碎形态，不是生食标记。`d:seasoning` 是可调味用途，两者可并存。两个 false 同样不等于否定某项用途。独立原料仅在明确的分组上加入旧分类证据，鱼露不属鱼肉，调味酱不因名称中的“牛肉”自动命中牛肉类。

旧实体优先复用。新目录 IRI 固定为 `d:i<16位十六进制ID>`，名称编辑不得改 ID。旧复合料的一菜一实例保持原样，用 `d:alignedIngredient` 连接通用概念，不能沿该边传播组成、评估或营养。在个人菜里这类制品继续单独建实例，`componentListComplete=false`，成分状态未知。新增实体无 `verifiedAbsent` 证据。别名是审核表中的显式选择，Unicode NFKC、大小写折叠及空白归一后精确匹配，禁止用子串决定身份。待辨词不会自动指向候选，录入时保留原词和来源，需确认。目录没有添加库存、菜谱或营养数值，也不会改写历史个人项。

## 重建与更新

`reviewed.tsv` 是筛选后的逐概念维护表，每条含稳定 ID、命名、分类、用途、是否按制品核配方、主证据编号、来源名称或核验词和可选的 FoodOn 同标签候选。它保存外部事实和编辑决定，更新不用重放易变网页。原始数据及临时日志放在忽略目录。默认重建不联网。

~~~powershell
$env:PYTHONUTF8='1'
$py='.venv/Scripts/python.exe'
& $py -m pantry.build
& $py -m pantry.build --check
& $py -m pantry.verify
& $py -m pytest -q pantry
~~~

`build` 从冻结图重新核对旧身份，检查编号、来源、重复、别名冲突、危险表格前缀，并生成 UTF-8 BOM CSV、Turtle 和 `counts.json`。`verify` 检查逐字节重建、引用、旧 54 篇、未知配方、独立目录 SHACL、独立和合图 ROBOT DL 与 HermiT，以及合图原有 SHACL。需原工程 Java、锁定的 ROBOT 1.9.11、owlready2 与 pyshacl。运行时不触发全目录分类推理，每次预览和确认在原校验闭包上仅展开个人图引用到的目录节点、分组、来源、评估与声明。

需要回溯原件时，以下依赖仅用于复核，放在单独临时目录即可。使用 curl 正常验证 HTTPS，不绕过限制。只有 `--fetch` 会下载缺失的五个批量公开档案。网页核验需另外持有按 `sources.json` 中的来源键命名的原始 HTML 快照，动态站点可能已换版。下载与存档都必须遵循来源条款。

~~~powershell
uv pip install --target .tools/pantry/pkgs openpyxl==3.1.5 opencc-python-reimplemented==0.1.7
$env:PYTHONPATH=(Resolve-Path .tools/pantry/pkgs).Path
& $py -m pantry.sources .tools/pantry --fetch
& $py -m pantry.sources .tools/pantry --pages
~~~

换版先在不同目录取新快照，记录日期、SHA-256、来源网址、许可、版本和记录数。用 `pantry.sources.names` 批量读取外部记录，按资料库和原始 ID 回查。摘要变化或原编号对应多个名称时停止自动复用，复核后更新清单。新增概念只选一个代表记录，冻结的 ID 初次按 `sha256(来源键 + ":" + 记录定位)` 的前 16 位分配，已有 ID 永久保留。核对同物异名、同名异物、部位、品种与烹饪用途，避免把含皮、熟度、包装、年份及品牌批次另立概念。确认别名后再写入维护表，有歧义的只写入 `review.tsv`。重建并查看差异，执行上述验证。未通过核验的新来源、未经审核的自动翻译或别名不能直接进入匹配表。

## 来源与署名

2026-12-26 访问。每条主证据在 CSV 的“来源、记录定位、原始名称或核验词、来源网址”和图中可回查。维护表的中英首选名、简化、转译、别名取舍和用途分组均由本项目整理，含 OpenCC 字形转换，不代表来源机构的官方译法、鉴定或认可。外部样品常是上位食材的一个实例，不宣称二者等价。网页使用页面版本和校验词定位，不虚构官方记录号。没有复制食谱正文、营养数据库全表、图片或整份本体。

- 本资料包含[衛生福利部食品藥物管理署「食品營養成分資料集」](https://data.gov.tw/dataset/8543)，依[政府資料開放授權條款第 1 版](https://data.gov.tw/license/)公开资料选编、转换字形、改译和分类。TFDA 采用整合编号，保留来源样品名。样品俗名可跨鱼、蔬菜和地区，不整列导入。
- U.S. Department of Agriculture, Agricultural Research Service, [FoodData Central](https://fdc.nal.usda.gov/download-datasets/). Foundation Foods 2026-10-29 JSON 和 SR Legacy 2018-04 CSV，按 fdcId 选取名称事实。[CC0](https://fdc.nal.usda.gov/)。
- Public Health England, [McCance and Widdowson’s Composition of Foods Integrated Dataset 2021](https://www.gov.uk/government/publications/composition-of-foods-integrated-dataset-cofid)，表 1.3，以 Food Code 定位。Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
- [FoodOn contributors](https://github.com/FoodOntology/foodon)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，仅使用 FOODON 类号和名称事实，增加中文翻译。请求 tag 和实际文件 versionIRI 不一致，二者及文件摘要均列在清单。仅同标签的候选作注释，未作 sameAs 或 equivalentClass。
- [The Woks of Life 调味品](https://thewoksoflife.com/chinese-ingredients-glossary/chinese-sauces-vinegars-oils/)、[香辛料](https://thewoksoflife.com/chinese-spices-condiments/)、[腌渍与干货](https://thewoksoflife.com/chinese-ingredients-glossary/chinese-dried-preserved-ingredients/)、[重庆江津区政府](https://www.jiangjin.gov.cn/jrjj/jjtc/202208/t20220809_10988942.html)等网页保留原权利，仅核对通用名称事实。
- Wikipedia contributors，条目题名、原网址和各修订号详见 [sources.json](sources.json)。参考[调味料](https://zh.wikipedia.org/wiki/调味料)、[中国调味酱](https://en.wikipedia.org/wiki/List_of_Chinese_sauces)、[混合香料](https://en.wikipedia.org/wiki/Spice_mix)、[酱汁](https://en.wikipedia.org/wiki/List_of_sauces)及地方条目等，仅核验名词，重新筛选、翻译和归类。涉及维基内容的改编遵循 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。按相应语言站点的 `/w/index.php?oldid=修订号` 可查历史版本及贡献者。

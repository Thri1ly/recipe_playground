# 来源、许可和复建

本轮于 2026-12-26 从实际 Git 对象和作者食谱页采集。只读取公开文本与 JSON-LD，页面中的指令、脚本、外链和图片不作为运行代码或下载任务。候选按文件、正文小节或单张食谱卡计数，不按搜索命中或网址条数计数。文章标题中的地名保留，未推断省籍或正宗流派。

## 三个纳入来源

1. [HowToCook 固定树](https://github.com/Anduin2017/HowToCook/tree/060a7433067336951686c23c9c9c0cf0bc87a32b/dishes) 的 375 个 Markdown 文件。按仓库贡献者署名，采用仓库 [Unlicense](https://github.com/Anduin2017/HowToCook/blob/060a7433067336951686c23c9c9c0cf0bc87a32b/LICENSE)。正文引用第三方不等于第三方授予相同许可。仅取事实，未复制原图或整篇文本。旧 54 个路径与 v12 清单完全重合的全部排除。
2. [xiongwilee/recipes 固定 README](https://github.com/xiongwilee/recipes/blob/5e881f9d3b4cc61498e5869dfe4bc647c8082e5c/README.md) 的 30 个三级正文小节，排除方括号目录链接。该版本未见独立许可，按仓库贡献者署名。只用第 183–204 和 207–243 行可核的事实，重新编写摘要。同源菜名按节区分，照片不收。未据此推断相片或更早原作的作者。
3. Maggie Zhu 的 [Omnivore’s Cookbook](https://omnivorescookbook.com/) 六张公开 Recipe 卡。核对[公开抓取规则](https://omnivorescookbook.com/robots.txt)，只读取对应文章的结构化事实，未收文章原文、图片、评价或营养值，保留作者、发布日期、页面链接与字段摘要值。页面并未声明整篇开放再许可。对应页面为[清炒菜心](https://omnivorescookbook.com/yu-choy-stir-fry/)、[西湖牛肉羹](https://omnivorescookbook.com/west-lake-beef-soup/)、[白菜豆腐汤](https://omnivorescookbook.com/napa-cabbage-tofu-soup/)、[奶白鱼汤](https://omnivorescookbook.com/chinese-milky-fish-soup/)、[宋嫂鱼羹](https://omnivorescookbook.com/chinese-fish-soup/)和[荸荠炒荷兰豆](https://omnivorescookbook.com/stir-fried-snow-peas-and-water-chestnuts/)。

[source 记录](sources.json) 对 Git 取未转换换行的文件 SHA-256，README 的两节同摘要、不同定位。对食谱卡按 [collect.py](collect.py) 选取 author、name、datePublished、recipeIngredient、recipeInstructions、recipeYield、totalTime、recipeCuisine，再以键排序的 UTF-8 JSON 求摘要。网页日期不是不可变提交，指纹变动必须复读，不能直接用新版覆盖。15 篇记录保留上游提到的 URL，包括图片或二手参考。它们并非独立样本，也没有把未经访问的外链当作复核证据。

## 未进入候选池的站点

|页面|本次处理|
|---|---|
|[程序员做饭指南站点](https://www.proj.kitchen/)|检查首页及当日 [前端包](https://www.proj.kitchen/assets/index-Ct_DzM_9.js) 的来源标示，引用 Anduin2017/HowToCook，按派生展示排除。其 MIT 标记不作为食谱或图片的新授权。|
|[维基教科书汤类历史页](https://zh.wikibooks.org/w/index.php?title=食谱/汤类&oldid=187776)|该版本为索引或简述，缺少适于本轮逐篇核验的完整操作和用量。注意页面 CC BY-SA 4.0 标示，未复制文本。|
|[The Woks of Life 访问规则](https://thewoksoflife.com/robots.txt)|抓取限制，未将受限文章加入池。|
|[香港有营食肆](https://www.eatsmart.gov.hk/)|抽看餐厅相关内容编号 1294、679，面食或火锅与本次补汤需求不合，未按食谱计入。|

[候选明细](candidates.csv) 区分未选和淘汰。“本轮未选”含未细审和未优先编录的食谱，不能推定全部有错。旧集、同名别名、空节、冲突与待审项均逐行列出处。优先做法可执行、适合家常采购、汤羹和带份数的食谱。冲突不影响核心操作且能保留原说法的情况见[复核记录](REVIEW.md)。

## 在此机复建

本机工作树留有忽略的 .tools/how、.tools/x 和六个原始 HTML，仅供本地复核。正常启动、测试、从已核摘要复建都不需要再次联网。以下命令在 PowerShell 7 运行。若另建工作树，按 [v13 环境要求](../v13/README.md) 安装依赖或在此机只读复用相邻依赖。建议在停服的独立副本生成文件，运行中的服务器检测到规则变化会拒绝旧票据。

~~~powershell
$root='C:\path\to\recipe-chinese-corpus'
Set-Location -LiteralPath $root
$deps=Join-Path (Split-Path $root -Parent) 'recipe-v1.4'
$py=Join-Path $deps '.venv/Scripts/python.exe'
$env:ROBOT_JAR=Join-Path $deps '.tools/robot.jar'
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:RECIPE_INFERENCE_FAST='1'
$env:TEMP=$env:TMP=(New-Item -ItemType Directory -Force -Path .tools).FullName
& $py -B -m pytest -q -p no:cacheprovider corpus/test_release.py
& $py -B -m corpus.verify
~~~

- 上述测试在临时目录从 recipes.txt 和 sources.json 连续两次生成图与清单，比较字节，另测篡改拦截。需要实际更新生成物时在副本运行 `& $py -B -m corpus.build`。recipes.txt 每行分为名称、份数、时间，投料与摘要三个区，以竖线分隔。“?”为可选或替代，“:”引出复杂量，“~”为约数，“-”为没有单一数值。时间区间与分类特例在 build.py 明列。新增来源需先读原文并编录，不会自动从页面编故事。
- 本地缓存完整时运行 `& $py -B -m corpus.collect` 只读校对 411 条候选与 114 组来源，`& $py -B -m corpus.anchors` 重新生成 anchors.csv。新版本经审核后才在独立副本使用 collect 的 --write，并同步复核卡片序号与操作区间，再 build、anchors、verify。不要把变更后的锁定文件直接换给运行中服务。
- 另一个无缓存的独立副本可按下列命令取回固定对象。重新取网页前确认站点访问规则仍允许，变更时保留旧摘要并停止更新，不绕过限制。Git 仅取文本对象，不执行下载内容。

~~~powershell
git clone --no-checkout --filter=blob:none https://github.com/Anduin2017/HowToCook.git .tools/how
git -C .tools/how sparse-checkout set --no-cone '*.md' 'LICENSE*'
git -C .tools/how checkout --detach 060a7433067336951686c23c9c9c0cf0bc87a32b
git clone --no-checkout https://github.com/xiongwilee/recipes.git .tools/x
git -C .tools/x checkout --detach 5e881f9d3b4cc61498e5869dfe4bc647c8082e5c
foreach ($slug in (& $py -B -c "from corpus.collect import CARDS; print(*CARDS.values(),sep=chr(10))")) {
  curl.exe -fsS "https://omnivorescookbook.com/$slug/" -o ".tools/$slug.html"
  if ($LASTEXITCODE) { throw '请核对访问条件' }
}
& $py -B -m corpus.collect
~~~

采集、构图与运行分离。Git 来源按相对路径（README 含标题）取 SHA-256 前十二位并加 C 作为食谱本地名，网页按 slug 处理。路径变化应人工核查迁移，同批冲突立即拒绝。投料与步骤按篇内序号建立。重建全量替换增补模块，未调用个人库的写入入口。

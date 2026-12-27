# 三餐小记 · Windows x64 本地试用版

请把整个 ZIP 解压到可写的短路径，保留 .tools 和 .venv 两个目录。无需安装 Python、Java、Git 或联网。首次试用请按下面两步操作。

1. 双击 `1-启动试用.cmd`，等窗口出现 `Uvicorn running on http://127.0.0.1:8760` 后保留该窗口。如窗口退出或显示错误，请勿继续。
2. 双击 `2-打开食谱.url`，也可以自己在浏览器输入 http://127.0.0.1:8760/ 。退出时在启动窗口按 Ctrl+C。再次使用仍打开同一目录，之前的记录会保留。

也可在解压目录用命令提示符或 PowerShell 运行以下任一命令。如端口占用，换一个空闲端口并同步修改地址。

- 前台运行 `.\.venv\Scripts\python.exe -X utf8 -B -m v13.web --port 8760 --kb .tools/demo-8760`，按 Ctrl+C 退出。
- 使用已安装的 PowerShell 7 可执行 `pwsh -NoProfile -File .\notebook.ps1 start -Demo -Port 8760`。把 start 换成 status、stop 或 restart 管理同一实例。
- 录菜 Skill 见 skills/recipe-ingest/SKILL.md，将其中的 python 换为 `.\.venv\Scripts\python.exe -X utf8 -B`，例如 `.\.venv\Scripts\python.exe -X utf8 -B -m v13 schema`。CLI 默认用 user_kb。若要指定同一演示库，把 `--kb .tools/demo-8760` 放在子命令前。

演示数据保存于解压目录下 .tools/demo-8760。不加 -Demo 的 notebook 脚本使用 user_kb。迁移时先停止原进程并备份整个个人库目录，仅在副本上操作。请不要把已运行的目录转给他人。预览和确认需进行本地推理，首次可能需要几分钟。忌口、过敏原和加热要求请以实物包装、原谱和实际情况核对。

## 内容与依赖

含原始 54 篇、首卷 114 篇和家常卷 232 篇。前两组图示见 corpus/previews/index.csv，家常卷使用通用插画占位。原页、署名、许可说明和版本见各菜详情与 corpus/family/SOURCES.md、corpus/family/sources.json。AI 示意图不作为配料证据。原文授权见 data/LICENSE.HowToCook 和 review/blank_v1.2/LICENSE.HowToCook。另见 pantry/sources.json、v14/SOURCES.md、v14/foods.csv 中的 USDA 来源和 v14/prep/sources.tsv。外链仅供人工查阅。

内置 CPython 3.12（.venv/Scripts/LICENSE.txt）及 Python 依赖（Lib/site-packages 下各 dist-info 的许可证和元数据）、OpenJDK 21 运行环境（.tools/java/legal）、ROBOT（[v1.9.11 许可原件](https://github.com/ontodev/robot/blob/v1.9.11/LICENSE.txt) 保存在 lean/LICENSE.ROBOT，另见 .tools/robot.jar 内 META-INF）和 Owlready2 中的 HermiT（owlready2/hermit/readme.txt 及随附许可）。保留各自授权。此包仅供本机试用，无个人库、测试工具或重新采集与构图脚本。完整工程保留重建能力。

## 首卷的三个来源

1. [HowToCook 固定树](https://github.com/Anduin2017/HowToCook/tree/060a7433067336951686c23c9c9c0cf0bc87a32b/dishes) 的 375 个 Markdown 文件。按仓库贡献者署名，采用仓库 [Unlicense](https://github.com/Anduin2017/HowToCook/blob/060a7433067336951686c23c9c9c0cf0bc87a32b/LICENSE)。正文引用第三方不等于第三方授予相同许可。仅取事实，未复制原图或整篇文本。旧 54 个路径与 v12 清单完全重合的全部排除。
2. [xiongwilee/recipes 固定 README](https://github.com/xiongwilee/recipes/blob/5e881f9d3b4cc61498e5869dfe4bc647c8082e5c/README.md) 的 30 个三级正文小节，排除方括号目录链接。该版本未见独立许可，按仓库贡献者署名。只用第 183–204 和 207–243 行可核的事实，重新编写摘要。同源菜名按节区分，照片不收。未据此推断相片或更早原作的作者。
3. Maggie Zhu 的 [Omnivore’s Cookbook](https://omnivorescookbook.com/) 六张公开 Recipe 卡。核对[公开抓取规则](https://omnivorescookbook.com/robots.txt)，只读取对应文章的结构化事实，未收文章原文、图片、评价或营养值，保留作者、发布日期、页面链接与字段摘要值。页面并未声明整篇开放再许可。对应页面为[清炒菜心](https://omnivorescookbook.com/yu-choy-stir-fry/)、[西湖牛肉羹](https://omnivorescookbook.com/west-lake-beef-soup/)、[白菜豆腐汤](https://omnivorescookbook.com/napa-cabbage-tofu-soup/)、[奶白鱼汤](https://omnivorescookbook.com/chinese-milky-fish-soup/)、[宋嫂鱼羹](https://omnivorescookbook.com/chinese-fish-soup/)和[荸荠炒荷兰豆](https://omnivorescookbook.com/stir-fried-snow-peas-and-water-chestnuts/)。

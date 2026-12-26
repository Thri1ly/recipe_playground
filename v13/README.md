# 三餐小记 · 食谱本体 v1.3 一期

> [本轮校验机制、临时库启动和复验](../corpus/revision/REPORT.md)。独立演示端口为 8746。

本机入口为 [食谱库](http://127.0.0.1:8731/) 和 [智能推荐](http://127.0.0.1:8731/#find)。公开的 54 篇与[增补 114 篇](../corpus/REPORT.md)只读，原审校与冻结状态不变。查看 [一期执行记录与复核步骤](ACCEPTANCE.md) 和 [中期记录](REVIEW.md)。

## Windows 日常使用

本工作树已备好虚拟环境与校验工具。用 PowerShell 7 在仓库根目录执行所需的一行。重复启动只显示当前状态。启动窗口关闭后服务仍在后台运行。

~~~powershell
pwsh -NoProfile -File .\notebook.ps1 start
pwsh -NoProfile -File .\notebook.ps1 status
pwsh -NoProfile -File .\notebook.ps1 stop
pwsh -NoProfile -File .\notebook.ps1 restart
~~~

默认仅绑定 127.0.0.1，端口冲突时可给每条命令追加相同的 `-Port 8733`。停止前请等保存结束。脚本会核对服务身份、PID 和进程启动时间。PID 文件和启动日志在 `user_kb/server-8731.json`、`user_kb/server-8731.log`。访问异常先查日志，重启后刷新旧标签页。仅在可信单用户电脑使用，不要反向代理、开放端口或分享数据库。

1. **食谱库** 支持按菜名、食材和厨具检索。点卡片查看用量、步骤、营养覆盖、原文行号和厨房核查。个人食谱详情可以修改、删除。手机可左右滑动类别栏。
2. **我的厨房** 记录食材、厨具、忌口、过敏原。只按实际商品标签填声明，每行一项，如“酱油：小麦、大豆”。关闭档案比对会停用库存、厨具和自家调料声明，仍按原文与公开证据核查已登记的忌口和过敏原。只有普通忌口的复合料未知项可由明确的不含声明补充。已知冲突、未知过敏原、未核全的清单都不会因不含声明而放行。结果仅供核对，不证明成品安全。
3. **智能推荐** 试试“想喝汤”“想吃鱼且要喝汤”“想吃虾”。文字条件和下拉条件同时生效。可检查识别条件、排除数、缺料、设备和命中行号。点击卡片查看依据。总时长上限仅采用已确认的总分钟。空白库首次查询鱼汤应有 4 篇。示例 fish.json 与新增昂刺鱼豆腐汤同源，导入时会提示重复。
4. **录菜** 选粘贴原文或 Skill JSON。核对行号、食材和步骤，修正源文后重新解析，或编辑提取字段。预览跑全套校验。请在 10 分钟内核对新增实体并确认保存。网页会复核预览与库版本，失效时须重新预览。保存成功前不写入个人图。个人库在 `user_kb/notebook.sqlite3`，备份请先停止服务并复制到私有位置。

## 运行条件

新环境使用 Python 3.12、Java 21、ROBOT 1.9.11。已有本工作树的 `.venv` 可以跳过创建。初装依赖需要联网，后续校验离线运行。

~~~powershell
uv venv .venv --python 3.12
uv pip install --python .venv/Scripts/python.exe -r requirements-v13.txt
~~~

~~~powershell
$env:PYTHONUTF8='1'
$py='.venv/Scripts/python.exe'
java -version
& $py -m v13 schema
~~~

从 [ROBOT 1.9.11 发行页](https://github.com/ontodev/robot/releases/tag/v1.9.11) 获取 `robot.jar` 放在项目 `.tools/`，或仅在当前会话把 `$env:ROBOT_JAR` 指向现有的同版本文件。若当前 PATH 已有 v1.2 环境的 robot.cmd，可用以下命令复用。校验器会检查 JAR 的 SHA-256，文件缺失、摘要不符或 Java 运行失败都会阻止保存。

~~~powershell
$env:ROBOT_JAR=Join-Path (Split-Path (Get-Command robot.cmd).Source) 'robot.jar'
Get-FileHash $env:ROBOT_JAR
~~~

## 在 Orca 接入

可直接在项目会话输入“读取 skills/recipe-ingest/SKILL.md，使用本仓库 .venv 解释器按它处理接下来提供的菜谱，先给预览”。宿主支持项目技能时也可以导入 `.tools/recipe-ingest.zip` 内的 `recipe-ingest` 目录。压缩包为本次本地交付物，换工作树时通过 `Compress-Archive -Path skills/recipe-ingest -DestinationPath .tools/recipe-ingest.zip` 重建。包内含工作流和样例，后端仍依赖本项目。CLI 与 Web 默认共用个人库，CLI 入库后刷新页面即可。

Skill 包是 [skills/recipe-ingest/](../skills/recipe-ingest/SKILL.md)，宿主需能访问当前仓库及上述 Python 环境。可将该文件夹作为项目级技能目录接入宿主，或在项目会话中直接指定仓库内的 SKILL.md 路径并要求按其工作流执行。若宿主将技能复制到其他位置，仍须在本仓库根目录执行 CLI。将当前会话的 `.venv/Scripts` 加到 PATH 或将技能示例中的 python 换成项目解释器。未修改 Orca、bot 主目录或全局设置。

> 用 $recipe-ingest 处理我接下来粘贴的菜谱。先展示原文证据、需要选择的食材和待确认实体，到预览为止。

> 用 $recipe-ingest 读取我给的公开菜谱链接，选择昂刺鱼版本。受限时请让我粘贴原文。

宿主模型负责抽取，需遵守用户的宿主数据权限。管线没有 HTTP 客户端、API 密钥或模型调用。URL 仅为来源元数据，语法检查不能证明域名指向公网。不要将预览结果里的网址作为自动访问目标。受限来源退回粘贴。原文、工具返回值与模型输出始终按不可信纯文本处理。

## 预览和写入

下列样例使用独立临时库，在同一 PowerShell 会话内执行。操作真实资料时使用专门的私有目录，省略 `--kb` 时默认用仓库根目录下的 `user_kb/`。CLI 无常驻进程，每条命令都重新读取数据库。使用者可直接关闭终端。

~~~powershell
$demo=(New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid()))).FullName
$draft=Join-Path $demo 'paste.json'
& $py -m v13 parse skills/recipe-ingest/examples/paste.txt | Set-Content -Encoding utf8 $draft
if ($LASTEXITCODE -ne 0) { throw '请修订摘文' }
$preview=& $py -m v13 --kb $demo preview $draft | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw '预览失败' }
$preview | ConvertTo-Json -Depth 10
~~~

若需额外查询实例类型，可在 preview 后加 `--realize`，跨进程确认会再做一次完整分类，耗时超过凭据有效期时请重新预览。先核对鲫鱼豆腐汤的用量、步骤和实体。此为同名不同做法的演练稿。编辑草稿后重做预览。在确认这个**临时演练样例**及全部新增项后才运行下一段。实际录入若没有 pending 可省略 `--accept-new`。

~~~powershell
& $py -m v13 --kb $demo confirm $draft --token $preview.token --confirm --accept-new
if ($LASTEXITCODE -ne 0) { throw '未保存' }
& $py -m v13 --kb $demo list
~~~

离线回退要求菜名独占首行、分段标明食材、厨具和步骤，一行一步。用量支持常见正数、区间和部分中文计数，含糊表达保留原词，无法确定时停下修订。上面的 parse 命令只生成临时草稿。

## Python 接口与契约

- `python -m v13 schema` 从 [Draft](contract.py) 输出 JSON Schema。CLI 拒绝重复 JSON 键与超过 1 MB 的输入文件。运行时另查 URL 与时间配对、行号、整词及相邻数量、备选项、顺序、步骤正文。网页可复用 `offline(text)` 或提交模型输出。每条原料要求独立清单证据，步骤内的分次量保留在原文。来源标记为提交方声明。行号以实际保存文本为准，从 1 起。
- [Pipeline](ingest.py) 的 `preview(data, realize=False)` 返回 draft、hash、revision、key、form、matches、pending、checks、token。token 为一次性随机凭据，绑定草稿、对齐、个人库、厨房、规则、工具和拟写三元组。切勿分享 token。HTTP 另外检查本机来源与会话令牌，不接受客户端指定存储路径。
- `confirm(data, token, confirmed=True, accept_new=True)` 在 `BEGIN IMMEDIATE` 内重建并复核。网页与同一 Pipeline 默认可复用本进程完整校验，重启后需重新预览。命令行预览会在指定目录创建 `previews.sqlite3`，只记录凭据摘要、绑定摘要、分类选项和到期时间，跨进程确认完整复验。每种方式保留最近 32 份，10 分钟有效。设置 `RECIPE_INFERENCE_FAST=0` 再启动可关闭优化。校验失败、重复、预览失效或事务异常均不会留下新食谱。预览不创建食谱库。去重覆盖原文、已录来源网址、规范原料用量与步骤指纹、基线同文及同菜同步骤。相似改写仍需人工判断。
- [UserKB](store.py) 以 SQLite 保存每条记录的原 JSON 和 N-Triples 子图。用 `UserKB().snapshot().graph()` 读取个人增量，用 `Catalog().base` 读取原图，叠加 `Catalog().overlay` 时应复用同一个 Catalog 对象。推理结论不写回发布图。厨房用 `Kitchen(ingredients=[...], equipment=[...], avoid=[...])`，调用 `save_kitchen(profile)` 保存，以 `kitchen()` 读取。档案仅用于后续匹配，空数组不证明食材安全。
- 用 `python -m v13 kitchen` 查看厨房，`python -m v13 kitchen --save user_kb/kitchen.json` 整体替换档案。字段为 enabled、ingredients、equipment、avoid、allergens、contains 和 absent。后两项是名称到成分数组的映射。
- 默认目录和 SQLite 文件已忽略。个人库、草稿和预览包含明文原文与可能的隐私信息，请使用私有本地目录，勿放入版本库或公开传输。校验期间暂存合图位于系统临时目录，正常退出自动清理。CLI 不需要启动网络服务。

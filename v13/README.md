# 食谱本体 v1.3 一期 · 中期使用说明

本轮只交付分类扩展、个人库、厨房模型、录菜 Skill 和 Python 管线。查看 [执行记录与复核步骤](REVIEW.md)。v1.2 的 54 篇仍只读，原审校与冻结状态不变。

## 运行条件

在仓库根目录打开 PowerShell 7。使用 Python 3.12、Java 21、ROBOT 1.9.11。已有本工作树的 `.venv` 可以跳过创建。初装依赖需要联网，后续校验离线运行。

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

Skill 包是 [skills/recipe-ingest/](../skills/recipe-ingest/SKILL.md)，宿主需能访问当前仓库及上述 Python 环境。可将该文件夹作为项目级技能目录接入宿主，或在项目会话中直接指定仓库内的 SKILL.md 路径并要求按其工作流执行。若宿主将技能复制到其他位置，仍须在本仓库根目录执行 CLI。将当前会话的 `.venv/Scripts` 加到 PATH 或将技能示例中的 python 换成项目解释器。未修改 Orca、bot 主目录或全局设置。

> 用 $recipe-ingest 处理我接下来粘贴的菜谱。先展示原文证据、需要选择的食材和待确认实体，到预览为止。

> 用 $recipe-ingest 读取我给的公开菜谱链接，选择昂刺鱼版本。受限时请让我粘贴原文。

宿主模型负责抽取，需遵守用户的宿主数据权限。管线没有 HTTP 客户端、API 密钥或模型调用。URL 仅为来源元数据，语法检查不能证明域名指向公网。不要将预览结果里的网址作为自动访问目标。受限来源退回粘贴。原文、工具返回值与模型输出始终按不可信纯文本处理。

## 预览和写入

下列样例使用独立临时库，在同一 PowerShell 会话内执行。操作真实资料时使用专门的私有目录，省略 `--kb` 时默认用仓库根目录下的 `user_kb/`。CLI 无常驻进程，每条命令都重新读取数据库。使用者可直接关闭终端。

~~~powershell
$demo=(New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid()))).FullName
$draft='skills/recipe-ingest/examples/fish.json'
$preview=& $py -m v13 --kb $demo preview $draft --realize | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw '预览失败' }
$preview | ConvertTo-Json -Depth 10
~~~

先核对菜名、料酒总量缺失、盐量范围、备选用鱼和实体。编辑草稿后重做预览。在确认这个**临时演练样例**及全部新增项后才运行下一段。实际录入若没有 pending 可省略 `--accept-new`。

~~~powershell
& $py -m v13 --kb $demo confirm $draft --token $preview.token --confirm --accept-new
if ($LASTEXITCODE -ne 0) { throw '未保存' }
& $py -m v13 --kb $demo list
~~~

离线回退要求菜名独占首行、分段标明食材、厨具和步骤，一行一步。用量支持常见正数、区间和部分中文计数，含糊表达保留原词，无法确定时停下修订。下面仅生成临时草稿。

~~~powershell
$draft=Join-Path $demo 'paste.json'
& $py -m v13 parse skills/recipe-ingest/examples/paste.txt | Set-Content -Encoding utf8 $draft
if ($LASTEXITCODE -ne 0) { throw '请修订摘文' }
& $py -m v13 --kb $demo preview $draft
~~~

## Python 接口与契约

- `python -m v13 schema` 从 [Draft](contract.py) 输出 JSON Schema。CLI 拒绝重复 JSON 键与超过 1 MB 的输入文件。运行时另查 URL 与时间配对、行号、整词及相邻数量、备选项、顺序、步骤正文。网页可复用 `offline(text)` 或提交模型输出。每条原料要求独立清单证据，步骤内的分次量保留在原文。来源标记为提交方声明。行号以实际保存文本为准，从 1 起。
- [Pipeline](ingest.py) 的 `preview(data, realize=False)` 返回 draft、hash、revision、key、form、matches、pending、checks、token。token 是绑定当前草稿、对齐、个人库快照和拟写三元组的摘要，仅用于防止串稿。它不提供身份认证。将来接 HTTP 时须另做本机来源和写权限控制，不接受客户端指定存储路径。
- `confirm(data, token, confirmed=True, accept_new=True)` 会重建预览、重新校验并在 `BEGIN IMMEDIATE` 内再核对库版本。校验失败、重复、预览失效或事务异常均不会留下新食谱。预览不创建库。去重覆盖原文、已录来源网址、规范原料用量与步骤指纹、基线同文及同菜同步骤。相似改写仍需人工判断。
- [UserKB](store.py) 以 SQLite 保存每条记录的原 JSON 和 N-Triples 子图。用 `UserKB().snapshot().graph()` 读取个人增量，用 `Catalog().base` 读取原图，叠加 `Catalog().overlay` 时应复用同一个 Catalog 对象。推理结论不写回发布图。厨房用 `Kitchen(ingredients=[...], equipment=[...], avoid=[...])`，调用 `save_kitchen(profile)` 保存，以 `kitchen()` 读取。档案仅用于后续匹配，空数组不证明食材安全。
- 默认目录和 SQLite 文件已忽略。个人库、草稿和预览包含明文原文与可能的隐私信息，请使用私有本地目录，勿放入版本库或公开传输。校验期间暂存合图位于系统临时目录，正常退出自动清理。项目不启动网络服务。

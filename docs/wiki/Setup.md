# 安装、启停与排错

[指南首页](Home.md) · [操作案例](Walkthrough.md) · [迁移已有数据](Personal-Data.md)

## 准备 Windows 环境

本版从全新源码副本验证。首次安装要能访问 Python 软件源与 GitHub，运行时可使用随仓库提供的数据和图片，无需模型密钥。其他系统的启动脚本未在本版验证。

| 组件 | 复验环境和用途 |
| --- | --- |
| 64 位 Windows、PowerShell 7 | 使用 `pwsh` 和 `curl.exe`。本次 PowerShell 为 7.6.11 |
| uv、CPython 3.12 | uv 选择或安装解释器，本次用 3.12.13。无需激活虚拟环境 |
| JDK 21 | 确保 `java -version` 能运行，本次为 Zulu 21.0.13.1。部分检查用 Java 源码启动器 |
| ROBOT 1.9.11 | 项目按 SHA-256 核对 JAR。HermiT 由 Owlready2 依赖提供 |
| Git | 克隆、比对和开发时使用。下载源码压缩包也能试用 |

将含有 `corpus/family/lock.json` 的当前源码检出或解压到新的可写目录。[v1.0.0](https://github.com/Thri1ly/recipe_playground/releases/tag/v1.0.0) 保留最初的 168 篇。仓库里的 CMD、URL 快捷方式和 [PORTABLE.md](../../PORTABLE.md) 描述另行构建的便携包。源码请用下面的步骤。

## 一次性安装和首次启动

在根目录打开 PowerShell 7，先确认 `uv --version`、`java -version`、`pwsh --version` 可用。下列命令创建本地环境、安装 [Web 依赖](../../requirements-v13.txt)（含[图处理依赖](../../requirements.txt)），并向系统申请一个可用的回环端口。遇到安装错误先停下排查。

```powershell
uv venv .venv --python 3.12
uv pip install --python .venv/Scripts/python.exe -r requirements-v13.txt
New-Item -ItemType Directory -Force .tools | Out-Null
curl.exe -fLsS --retry 2 https://github.com/ontodev/robot/releases/download/v1.9.11/robot.jar -o .tools/robot.jar
if ((Get-FileHash .tools/robot.jar).Hash -ne '53cd275c8e4c0dad1fc2c1c34174876795cd7d6b6926e1444adcbb0cb3c7ab26') { throw 'ROBOT digest mismatch' }
$port = & .venv/Scripts/python.exe -c "import socket; s=socket.socket(); s.bind(('127.0.0.1',0)); print(s.getsockname()[1])"
pwsh -NoProfile -File .\notebook.ps1 start -Demo -Port $port
```

端口探测后会释放套接字，若启动前已被占用，重新执行最后两行。打开打印的回环地址。记下端口，后续可直接赋给 `$port`。用同一窗口核对服务。

```powershell
$base = "http://127.0.0.1:$port"
(Invoke-WebRequest "$base/" -NoProxy).StatusCode
(Invoke-RestMethod "$base/api/recipes" -NoProxy).rows.Count
pwsh -NoProfile -File .\notebook.ps1 status -Demo -Port $port
```

新库依次可见 `200`、`400` 和服务地址、PID。页签分别是 `#book`、`#find`、`#week`、`#lab`。若只想查食谱，无需重建语料、生成图片或运行评估。

## 日常启停

脚本在后台启动服务，关闭浏览器不会停服。保存完毕再按需选择一行。所有命令都要保持相同的 `-Demo` 和端口。

```powershell
pwsh -NoProfile -File .\notebook.ps1 stop -Demo -Port $port
pwsh -NoProfile -File .\notebook.ps1 start -Demo -Port $port
pwsh -NoProfile -File .\notebook.ps1 restart -Demo -Port $port
```

去掉 `-Demo` 会指向 `user_kb/`，默认端口 8731。正式使用前先读[库位置和备份](Personal-Data.md)。旧报告里的端口和预填资料只描述当时的演示。

## 排错顺序

| 现象 | 检查和处理 |
| --- | --- |
| 找不到 Python、模块或 `Install .venv first` | 在仓库根目录检查 `Test-Path .venv/Scripts/python.exe`。用同一解释器安装 requirements-v13.txt，基础依赖文件不含 Web 服务 |
| `Wrong ROBOT jar` 或 Java 校验失败 | 从 [ROBOT 发行页](https://github.com/ontodev/robot/releases/tag/v1.9.11)重新获取文件。检查 `Get-FileHash .tools/robot.jar` 和 `java -version`。若设置了 `$env:ROBOT_JAR`，它会覆盖源码版的默认路径 |
| 端口占用或拒绝停止 | 核对目录、模式和端口。脚本按状态文件、PID 和启动时间识别实例。不要终止未知进程 |
| 启动失败 | 查看 `Get-Content ".tools/demo-$port/server-$port.log" -Tail 30`。日常模式日志在 `user_kb/`。确认依赖完整和目录可写 |
| 403、保存冲突或预览失效 | 使用打印的 127.0.0.1 地址。重启后刷新页面，重新读取资料并预览。另一个页面改过计划后要重新勾选 |
| 校验很慢或返回 409 | 首次启动 Java 或全图校验需要等待，同时只校验一份草稿。等当前请求结束再试 |
| 找不到个人菜或样例周 | 检查是否换过目录、端口或模式。新库默认没有排餐，先选择周次，再点「安排一周」 |

服务只供本机使用。保留原始日志在私有位置，对外反馈前移除个人原文、会话信息、绝对路径及档案。

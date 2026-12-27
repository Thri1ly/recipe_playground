# 个人库、备份与迁移

[指南首页](Home.md) · [启停与排错](Setup.md) · [存储实现](../../v13/store.py)

## 先定位正在使用的库

| 启动方式 | 数据目录 | 如何再次打开 |
| --- | --- | --- |
| `notebook.ps1 start -Demo -Port …` | 当前源码目录下 `.tools/demo-端口/` | 相同工作目录、模式、端口 |
| `notebook.ps1 start` | `user_kb/` | 同一源码目录，不加 `-Demo`。改端口不会新建日常库 |
| `python -m v13 --kb 目录 list` 或 `python -m v13.web --kb 目录` | 指定目录 | 同一个绝对目录。省略时默认 `user_kb/` |

公开菜谱随源码提供。个人食谱的 JSON 和 RDF 子图、厨房档案、周计划和进度由 `notebook.sqlite3` 保存，可能在首次写入后才出现。CLI 预览另有 `previews.sqlite3`。导出的采购文本和单独保存的草稿不在数据库备份范围内。

服务只适合可信单用户。库、日志、原文、过敏资料与备份都可能含明文隐私。请使用私有目录，不要提交到 Git、上传附件或共享已运行过的项目文件夹。浏览器和命令行不要同时改同一份库。

## 备份，再迁移副本

1. 等待保存完成，退出其他命令行写入。按启动时的目录、端口和模式执行 `stop`，再用 `status` 确认受管实例已停止。前台启动的服务要回到对应窗口停服。
2. 复制整个库目录，保留 SQLite 可能存在的附属文件。把备份放在项目之外，保留原库不动。下面在源码根目录执行，默认备份日常库。备份试用库时先把 `$source` 改为自己的 `".tools/demo-$port"`。
3. 在新机器或新工作目录安装同版依赖。把备份的另一份副本放进**尚不存在**的目标目录。若要用日常启动脚本，目标为新源码根下的 `user_kb`。不要合并两个库目录。

```powershell
$source = 'user_kb'
if (!(Test-Path (Join-Path $source 'notebook.sqlite3'))) { throw '请先确认库位置和保存状态' }
$backup = Join-Path $HOME ("recipe-backup-" + [guid]::NewGuid())
Copy-Item -LiteralPath $source -Destination $backup -Recurse -ErrorAction Stop
(Get-FileHash (Join-Path $source 'notebook.sqlite3')).Hash -eq (Get-FileHash (Join-Path $backup 'notebook.sqlite3')).Hash
```

最后应为 `True`。以下以同机的另一新源码目录为例，保持同一 PowerShell 会话。换机器时让 `$backup` 指向已转移的备份目录。目标存在时停止并另选空目录。

```powershell
$target = Join-Path $PWD 'user_kb'
if (Test-Path -LiteralPath $target) { throw '目标已存在，请保留原库' }
Copy-Item -LiteralPath $backup -Destination $target -Recurse -ErrorAction Stop
$env:PYTHONUTF8 = '1'
& .venv/Scripts/python.exe -B -m v13 --kb $target list
& .venv/Scripts/python.exe -B -m v13 --kb $target kitchen
```

命令会显示个人内容，只在私有终端查看。确认菜名和库存，再用 `pwsh -NoProfile -File .\notebook.ps1 start` 打开，查看原周次、手选与锁餐、待核项和备菜进度。若 8731 已被占用，统一加 `-Port` 指定空闲端口。

## 恢复时遇到差异

- **旧预览**　重新预览后再确认。不要依赖旧会话、PID 文件或上次凭据。
- **旧计划**　重新核对失效菜谱、调整过的投料和任务。新版本会复核现行风险与依赖，不能保证每个旧勾选仍有效。
- **需要回退**　停掉新实例，保留其目录用于比对。回到原版，用尚未改写的备份另建一份副本。避免在同一数据库上来回切换版本。

本版在停止隔离实例后复制试用目录，通过 CLI 从副本读回「蜂蜜·烤鸡翅」和库存「蒜」。历史旧库与重启测试见[迁移记录](../../lean/ROUND2.md)。

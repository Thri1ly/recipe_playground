# 开发、测试与重建

[指南首页](Home.md) · [架构](Architecture.md) · [历史索引](History.md)

## 先确定要复验什么

| 范围 | 入口 | 期望 |
| --- | --- | --- |
| 日常功能 | [安装](Setup.md)和[两人晚餐](Walkthrough.md) | 隔离试用库，HTTP 首页 200、400 篇、5 篇鱼汤 |
| 局部回归 | [快照测试](../../v13/test_lean.py)与[备菜测试](../../v14/prep/test_final.py) | 检查索引隔离、校验失败和备菜边界 |
| 现行数据 | [食材目录](../../pantry/build.py)、[语料](../../corpus/build.py)、[备菜知识](../../v14/prep/build.py) | 从仓库材料复建，核对产物差异 |
| 发布整图 | [校验入口](../../corpus/verify_family.py) | SHACL、DL、一致性和三类直接实例集合 |
| 原研究 | [P3](../../README-P3.md)、[v1.2](../../v12/README.md) | 按各阶段锁定输入与人工审校状态理解 |

## 在新副本工作

使用本版干净检出或解压目录，按安装页准备 `.venv` 和 `.tools/robot.jar`。无需启动 Web。构建会写回文件，旧评估还可能写入路径和原始日志。不要在日常库所在目录做重建。保留精确字节，避免编辑器转换冻结数据的换行符。

```powershell
$env:PYTHONUTF8 = '1'
$env:ROBOT_JAR = (Resolve-Path .tools/robot.jar).Path
$py = '.venv/Scripts/python.exe'
& $py -B -m pytest -q -p no:cacheprovider v13/test_lean.py v14/prep/test_final.py
```

v1.0.0 Windows 源码验证为 **22 项通过**，有 1 条 Starlette TestClient 对 httpx 的弃用提示。这是定向测试。修改其他模块时按影响增补对应测试，例如 [录菜](../../v13/test_ingest.py)、[周计划](../../v14/test_week.py)或[实验室](../../v14/test_lab.py)。历史浏览器演练还需要 Playwright 和适配的 Chrome，详见[周计划报告](../../v14/final/REPORT.md)。

## 按顺序核对发布数据

继续使用上面的窗口。逐行执行，若退出码非零，先排查环境、锁定输入与差异。目录检查直接比较字节，后两项构建会重写派生文件。

```powershell
& $py -B -m pantry.build --check
& $py -B -m corpus.build
& $py -B -m v14.prep.build
& $py -B -m corpus.verify_family
```

在 Git 检出中再执行 `git diff --exit-code -- pantry corpus v14/prep`。解压目录可用 `Get-FileHash` 与一份未改动源码逐项比较。

- 目录核对 `ingredients.csv`、`ingredients.ttl`、`counts.json`。首卷复建 114 篇、28,417 条三元组，家常卷复建 232 篇、56,636 条三元组，`index.csv`、`bindings.csv`、`lock.json`、`recipes.ttl`、`records.json` 与本版一致。
- 备菜产出 176 份档案、2,538 条三元组，`handling.ttl` 和 `cards.tsv` 与本版一致，DL 和 HermiT 检查通过。
- 整图核对 400 篇、396 个菜品、153,540 条三元组。SHACL 和 DL 通过，HermiT 一致，无不可满足类。鱼、汤和鱼汤的直接实例分别为 23、40 和 5。校验脚本比对证据集合、两条 HermiT 路径及鱼汤推荐。

使用 `& $py -B -m pytest -q -p no:cacheprovider v13 v14 corpus pantry` 运行完整套件。17 项对库规模敏感的测试分别加载 v1.0.0 与家常卷数据，均使用当前实现。上轮还运行了 274 项原测试和 20 项家常卷测试。首轮增补 8 项[内容复核测试](../../corpus/family/REVIEW.md)，后续又补了 6 项[来源计数与备菜排程测试](../../corpus/family/DEVICES.md)。本轮[共用锅具与计时复验](../../corpus/family/COOKWARE.md)列出 189 项回归和 1,180 次组合对照。运行 `python -m scripts.cookware_replay` 核对组合总序与时间，运行 `python -m scripts.cookware_drill` 验证双视口的锅具确认、进度与冲突。用 `python -m scripts.family_devices` 回放 400 份单菜并重建逐步清单，用 `python -m scripts.device_drill` 验证桌面和手机视口的设备与灶位。[本版报告](../../corpus/family/REPORT.md)列出两版期望、逐批命令与[逐项结果](../../corpus/family/regression.csv)。可在同一环境执行 `python -m pytest -q corpus/test_family.py` 和 `python -m scripts.family_meals`，另用 `python -m scripts.bench_notebook --family`、`python -m scripts.family_drill` 实测启动、录菜与界面。

## 排查不同年代的结果

**两种全图口径**　`python -m v13 audit --validate` 的基图加覆盖层计 153,607 条，扩展单独检查。`corpus.verify_family` 同时加载个人模式，增加 [17 条模式断言](../../lean/r4-schema-delta.nt)。录菜暂存又只带相关目录条目，不应拿这三个数字互作校验和。

**历史断言**　旧的 `corpus.pin_static` 固定 58,403 条静态事实，`corpus.verify_timed --current` 固定首卷及四篇鱼汤。当前静态图和直接实例请按上表运行 `corpus.verify_family`。该模块不带 `--current` 的语料校验保留「增补菜无营养」的旧断言。旧 [SHA256SUMS](../../SHA256SUMS) 固定的 README.md 和 .gitignore 已与后续开发树不同，[快照脚本](../../verify_snapshot.py)及依赖它的 v12/rebuild.py 整链会受阻。不要为得到通过结果而重写锁值、去掉断言或用 `python -O`。P3 研究结论和人工审校仍按原口径。

**性能比较**　[54 篇阶段](../../reports/perf2/README.md)与[168 篇阶段](../../lean/ROUND3.md)使用不同样本。对比时固定硬件、解释器、Java、语料、临时库、稿件和开关，区分冷启动、热预览、确认至可见。若要检查推理路径，在启动前仅在当前会话设置 `$env:RECIPE_INFERENCE_FAST='0'`，另起隔离实例与默认 `1` 对照。使用[逐轮记录](../../lean/r3-performance.csv)复核中位数，不把不同阶段拼成一条提速曲线。

## 本版还验证了哪些交互

在 Git 导出的源码副本中新建环境，用自动分配的空闲回环端口启动 `-Demo`。通过实际 HTTP 请求核对核心流程，没有复跑全部历史浏览器脚本。

| 操作 | 观察结果 |
| --- | --- |
| 无会话令牌提交推荐请求 | 403 |
| 两人、2026-12-28 起，首次安排午晚餐 | 14 餐、56 道次，营养覆盖 103/465 条投料 |
| 周二晚餐选中蒜并加入厨房 | 重新读取库存得到蒜 |
| 到家 18:50、开饭 19:30 | 15 个原步骤，两道待核，时间下限 2,790 秒，提示冲突 |
| 烤鸡翅加蜂蜜，预览后确认 | 暂存 58,649 条，另存后 169 篇，重放确认返回 422 |
| 停服并复制库目录 | 状态为 Not running，副本读回新增菜和库存 |

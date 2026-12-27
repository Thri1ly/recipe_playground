# 三餐小记 · 食谱本体

**400 篇源码版**　[安装与排错](docs/wiki/Setup.md) · [跟做一顿晚餐](docs/wiki/Walkthrough.md) · [Wiki](docs/wiki/Home.md) · [七次迭代](CHANGELOG.md) · [v1.0.0 发行记录](docs/releases/v1.0.0.md)

一个在自己电脑上运行的中文食谱手账。搜一道菜，试改一份配方，给一家人排好一周的三菜一汤。采购单能追到每道菜的原文，备菜时还能查出哪一步会耽误开饭。

**想做饭**，先试搜「鱼汤」。**想研究知识图谱**，可以沿着卡片上的投料、步骤和行号，查看同一条证据怎样影响检索、忌口筛选与排餐。

[本次增补与实测](corpus/family/REPORT.md) · [232 篇清单](corpus/family/index.csv) · [来源与使用范围](corpus/family/SOURCES.md)

> 400 篇公开食谱对应 396 道菜，检索「鱼汤」可找到 5 篇。同一道菜可以有多种做法。保留 21 张上游图和 147 张 AI 示意图，新增 232 篇使用通用插画占位。请按食谱核实用料和熟度。可查[增补卷来源与分组](corpus/family/source_review.csv)和[复核修订](corpus/family/REVIEW.md)。

## 先跑一个独立试用库

准备 **Windows x64、PowerShell 7、uv 和 JDK 21**（`java` 在 PATH 中）。下载本版源码并解压，在含 `notebook.ps1` 的新目录打开 PowerShell。首次安装需要联网获取 Python 3.12 环境、依赖和 ROBOT 1.9.11。源码不含便携运行环境。

```powershell
uv venv .venv --python 3.12
uv pip install --python .venv/Scripts/python.exe -r requirements-v13.txt
New-Item -ItemType Directory -Force .tools | Out-Null
curl.exe -fLsS --retry 2 https://github.com/ontodev/robot/releases/download/v1.9.11/robot.jar -o .tools/robot.jar
if ((Get-FileHash .tools/robot.jar).Hash -ne '53cd275c8e4c0dad1fc2c1c34174876795cd7d6b6926e1444adcbb0cb3c7ab26') { throw 'ROBOT digest mismatch' }
$port = & .venv/Scripts/python.exe -c "import socket; s=socket.socket(); s.bind(('127.0.0.1',0)); print(s.getsockname()[1])"
pwsh -NoProfile -File .\notebook.ps1 start -Demo -Port $port
```

打开脚本打印的 `http://127.0.0.1:端口/`。在同一窗口可以查看食谱数。用完再执行最后一行停服。

```powershell
(Invoke-RestMethod "http://127.0.0.1:$port/api/recipes" -NoProxy).rows.Count  # 空个人库应为 400

# 试用结束后
pwsh -NoProfile -File .\notebook.ps1 stop -Demo -Port $port
```

记下端口。试用数据按端口保存在 `.tools/demo-端口/`，下次指定同一端口才能接着用。长期使用请读[个人库与迁移](docs/wiki/Personal-Data.md)。仅限可信单用户本机，数据以明文保存。

## 从一张卡片到一桌菜

| 想做什么 | 从哪里开始 | 能核对什么 |
| --- | --- | --- |
| 找一碗鱼汤 | 智能推荐 → 想吃鱼且要喝汤 | 必选食材、菜品形态、排除原因 |
| 给鸡翅加点甜 | 创新实验室 → 烤鸡翅 → 增甜 | 试加蜂蜜的依据，另存后保留原菜 |
| 安排两人的午晚餐 | 周计划 → 安排一周 → 本餐采购清单 | 每笔用量、原方份数、合计与待核项 |
| 18:50 到家，19:30 能开饭吗 | 开始备菜 → 调整时间与灶数 | 示例里凉拌木耳仅泡发就要 45 分钟，需改时间或换菜 |

[完整案例](docs/wiki/Walkthrough.md)包含固定周次、菜单与操作结果。**有数值只表示已知部分**，缺失营养不按零计。过敏、忌口、设备和备菜提示都受证据覆盖限制，不能保证食用安全。

## 仓库地图

| 入口 | 内容 |
| --- | --- |
| [v13](v13/) · [v14](v14/) · [备菜](v14/prep/) | FastAPI、网页、个人库、周计划、采购、实验室与任务编排 |
| [数据](data/) · [本体](ontology/) · [v12](v12/) | 原文与评估基线、OWL 词汇、SHACL 约束、54 篇证据与营养 |
| [增补语料](corpus/) · [食材目录](pantry/) · [录菜接口](skills/recipe-ingest/SKILL.md) | 114 篇首卷与 232 篇家常菜、1,707 个食材与调料概念、宿主录入约定 |
| [脚本](scripts/) · [测试](tests/) · [审校](review/) · [报告](reports/) · [工程复核](lean/) | 构建、查询、回归与分阶段实测。各模块也有自己的测试 |
| [架构](docs/wiki/Architecture.md) · [复验](docs/wiki/Development.md) · [Wiki 同步](docs/WIKI.md) · [来源和许可](docs/wiki/Sources.md) | 图如何合并、怎样核对数字、哪些内容可以追溯到上游 |

v1.0.0 是三餐小记首次正式发行。历史的 v1.1、v1.2、v1.3、v1.4 是项目内部阶段编号，保留在目录和报告中。[P3 原说明](README-P3.md)保留 24 篇基线的审校方法与署名。独立真人金标尚未冻结。

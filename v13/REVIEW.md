# v1.3 Step 1–2 中期复核记录

2026-12-26 · 本地分支 `Thri1ly/recipe-web-mvp` · 公开基线 `19af4cb6a1f973fa3596e04a925d9e686b898ee6`。分类与存储提交 `c908924`，录入管线和演练提交 `22ebc20`。本轮没有改旧图、旧报告、金标或审校件，也没有更新验收状态。

**54 篇中没有以直接投料证据成立的鱼汤。** 发布图 SHA-256 为 `667cdf33cf6af2fe0b9438fd961cd5c3094ab86670df2b2e1110dba0e68ac934`。逐篇按 [sample.json](../v12/lock/sample.json) 核对源文件摘要。沿 `hasIngredientUsage → refersToIngredient` 查原料实例，以 `usageEvidence` 回原文。仅 R19 的 R19_U27 指向 I50 三文鱼，[原文 L27](../data/selected_recipes/dishes/staple/电饭煲三文鱼炊饭/电饭煲三文鱼炊饭.md#L27) 是“三文鱼 300g / 人”。R19 的成品是炊饭。

| 判据 | 直接证据与结论 |
| --- | --- |
| 汤羹 | R14 朱雀汤、R16 西红柿鸡蛋汤、R17 金针菇汤。无鱼类投料。 |
| 含汤的主食 | R24 L3 明示麻辣汤底，成品为荞麦面，归汤面。R13、R15、R18、R39 归粥。 |
| 蛋羹 | R30 L5、R31 L4、R32 L3 涉及凝固蒸蛋类做法。R31 虾皮为虾，不推为鱼。 |
| 尚未分类 | 30 篇有已登记形态，其余 24 篇形态留空。没有补造未知产品成分或营养。 |
| 人工负例 | 鱼香肉丝用猪肉，鱼香肉丝汤用猪肉丝，海鲜汤用虾仁与鲍鱼。另测清蒸鲈鱼、鲫鱼汤面、鱼片粥及仅用鱼露和豆腐的同名鱼汤。 |

## 材料与方法

- [独立分类模块](../ontology/recipe_taxonomy_psv.ttl) 仅导入核心，词表是本期明确列举的全词判据。按 [catalog.py](catalog.py) 把有证据的类别和形态加到独立叠加图。已有食谱按编号及原文行人工标形态，新增稿只用标题作有限形态判断。鱼类判断全程不使用菜名。只有落在选定食谱版本投料中的食材才参与直接匹配。
- [Skill](../skills/recipe-ingest/SKILL.md)、[接入说明](README.md)、[契约](contract.py)、[IRI 和量的映射](build.py)、[校验器](checks.py)、[事务边界](store.py)、[入库入口](ingest.py)、[跨进程试验](test_roundtrip.py)。同标签多 IRI 的单位、器具按 IRI 稳定排序并展示其他候选。配方未核全的复合料按本次食谱单列，不能借另一配方排除忌口。档案与食谱原图分离。
- 核心与扩展按本地闭包展开，只移除分类模块的本体头和导入，校验时禁止剩余导入。SHACL 在合图上应用原核心形状、v1.2 形状和 [个人形状](personal.shacl.ttl)。v1.2 的 Origin、Line 要求实验组、Rxx 编号及营养贡献行，故这两个目标限于原 54 篇及其投料，个人图另核来源及证据。没有把个人菜伪装成留出样本。
- ROBOT 使用 `validate-profile --profile DL` 检查展开图。HermiT 执行 `-k -U -c` 做一致性、不可满足类及类层次检查。`--realize` 再加 `-I` 查个体的直接类型。直接类型输出只列最具体的类，鱼汤不会重复列入父类。确认再跑三道校验，不依赖预览缓存。没有静默跳过校验的选项。

## 真实来源和实测输出摘要

[HowToCook 固定提交的昂刺鱼豆腐汤](https://github.com/Anduin2017/HowToCook/blob/060a7433067336951686c23c9c9c0cf0bc87a32b/dishes/soup/昂刺鱼豆腐汤/昂刺鱼豆腐汤.md) · [许可](../data/LICENSE.HowToCook) · [原始字节副本](../skills/recipe-ingest/examples/fish.md) · [本次宿主提取](../skills/recipe-ingest/examples/fish.json)。2026-12-26T05:58:14Z 读取公开原始 Markdown。Git 对象 `6db1be8816aaa576d3785d67c2e498f9d983bdcf` 与 [v12/screen.json](../v12/screen.json) 记录一致，该篇 selected 为 null。原文 SHA-256 为 `7110103995849df347fa9103e1e648e3309780c6a809a438fa153e0a03815918`。

L24 二选一，演练选择昂刺鱼。L25–31 保留用量与单位，L16 料酒未列独立总量，L35、38 的分次使用不合成为总量。L35–39 保留五个步骤。L3 估时和 L7 估算热量只保留在来源中。料酒、昂刺鱼、昂刺鱼豆腐汤、条、豆腐五项待确认。个人记录 ID 为 `U7110103995849df347fa`，9 项投料，3 个厨具，5 步。演练仅用 pytest 临时目录。

| 范围 | 三元组数 | 实测结果 |
| --- | ---: | --- |
| 核心与独立分类闭包 | 1,032 | DL 通过，HermiT 一致，未发现不可满足类 |
| 54 篇与分类叠加 | 26,062 | SHACL、DL、HermiT 通过。推得 R19 为鱼菜，R14、R16、R17 为汤，无鱼汤 |
| 加个人模型和真实鱼汤 | 26,325 | 预览、确认两次 SHACL、DL、HermiT 均通过。预览唯一 FishSoupRecipe 为上述个人 ID |
| 旧版本隔离重建 | 65 + 56 项 | 两套测试全部通过，首尾快照核验通过，重建退出 0 |
| 新测试 | 26 项 | 26 passed in 123.48s。含真实的非法 SHACL、DL 和不一致 OWL 反例 |

试验在独立 Python 进程执行预览、确认及重启后 list。修改备选鱼、缺少新增实体确认、重复录入均被拦截。模拟确认时校验器不可用、事务中断和库版本竞争，核对个人图及厨房记录未被误写。校验器不可用一项使用模拟故障，成功入库和非法图反例均使用真实工具。

## 只读复核

使用 [运行条件](README.md) 中的环境变量。实测 Python 3.12.13、Java 21、ROBOT 1.9.11、Owlready2 0.51 所附 HermiT 1.3.8.1099。ROBOT JAR 摘要为 `53cd275c8e4c0dad1fc2c1c34174876795cd7d6b6926e1444adcbb0cb3c7ab26`。下列命令不写发布图或个人库。audit 可去掉 `--validate` 快速查看 54 篇逐行证据。测试自动创建独立临时目录。

~~~powershell
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$py='.venv/Scripts/python.exe'
git diff --name-status 19af4cb6a1f973fa3596e04a925d9e686b898ee6 HEAD
git hash-object skills/recipe-ingest/examples/fish.md
$a=& $py -B -m v13 audit --validate | ConvertFrom-Json
$a.records | Where-Object { $_.fish -or $_.soup } | ConvertTo-Json -Depth 6
$a.extension
$a.baseline
& $py -B -m pytest -q -s -p no:cacheprovider v13 --tb=short
~~~

原 121 项通过 `git archive` 导出公开基线到临时目录后运行该版本的 `v12/rebuild.py`，自动执行 `tests/test_ontology.py` 和 `v12/test_release.py`。以下为同一复算过程，要求 robot.cmd 与锁定的 robot.jar 同目录。**不要在发布工作树内直接运行旧 rebuild 或旧测试**，旧入口会重写报告。

~~~powershell
$env:PATH=(Split-Path $env:ROBOT_JAR)+';'+$env:PATH
@'
import subprocess, sys, tempfile, zipfile
from pathlib import Path
with tempfile.TemporaryDirectory() as d:
    archive = Path(d) / "snapshot.zip"
    subprocess.run(["git", "archive", "--format=zip", "-o", archive,
                    "19af4cb6a1f973fa3596e04a925d9e686b898ee6"], check=True)
    zipfile.ZipFile(archive).extractall(d)
    subprocess.run([sys.executable, "-B", "v12/rebuild.py"], cwd=d, check=True)
    print((Path(d) / "v12/out/execution.json").read_text("utf8"))
'@ | & $py -B -
~~~

## 限制

- 未在 Orca 全局安装或测试自动发现。宿主模型在本次会话按原文制作示例 JSON，实际 CLI 处理该文件。没有调用额外模型服务。离线规则只接受明确分段的列表，未测试任意网站解析。URL 和时间是提交方的记录，行号检查无法证明页面真伪或语义准确。
- 原料细分和标题形态词表有限。未知食材保留为待确认的新实体，缺失证据不能证明符合忌口。工具清单是本次操作的明示工具，`planComplete=false` 且 `fitStatus=unknown`，不能据此宣称厨房适配。个人记录暂不建立营养贡献，也不根据步骤合计耗时。
- SHA 摘要不替代身份认证。严格复核会耗时，尚未做并发 Web 服务或用户界面。本轮未做推荐、计划、创新、终审、推送或部署。

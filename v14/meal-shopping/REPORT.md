# 本餐采购与厨房入库验收

从 `2bbfc99` 继续，保留 168 篇公开食谱和原有配图。仅在独立工作树和隔离库验证。未实现智能备菜。

## 试用

1. 打开[本机周计划](http://127.0.0.1:8755/#week)，选择 **2026-12-28**。已为 12 月 21 日和 28 日起的两周各生成 14 餐、56 道次。复核时演示库没有个人菜和库存记录。
2. 周一午餐点“本餐采购清单”。清蒸鲈鱼、蒜苔炒肉末、炒土豆和胡萝卜蒸菜、西湖牛肉羹共 4 组合计、33 条待核。展开食用油来源，可见蒜苔炒肉末 L4 用油 10 ml，全周为 50 ml。同日晚餐另有蛏抱蛋、荸荠炒荷兰豆、凉拌金针菇、山药南瓜炖鸡汤。
3. 勾选食用油和待核的嫩豆腐，底部显示“已选 2 项”。取消或关闭会放弃勾选。点“加入我的厨房”后查看厨房、本餐、全周采购单，再选一次已有项会跳过。手机点“采购单”可导出全周。

[周计划入口](screens/week.png) · [桌面来源](screens/lunch.png) · [手机勾选](screens/phone.png) · [重启后已有状态](screens/recorded.png) · [浏览器日志](browser.log)

## 结果与边界

- 分批运行 49 项不同的 pytest 测试，均通过。覆盖单菜、多菜、手选、锁餐、个人菜替换和删除、部分冲突、份量、异量纲、跨餐同名、伪造与过期勾选、并发、档案保留和库存推荐。Starlette 对 TestClient 使用 httpx 有弃用提示。
- Chrome 159 隔离测试通过，桌面 1440×1000、触屏模拟 390×844。核对取消、仅写所选两种、再次加入新增零种、切周、停用、风险复核和服务重启。另一页换菜后，旧页提交返回 422，库存不变并刷新清单。全周实际下载含 50 组合计、388 条待核、465 条来源，入库前后餐、日、周营养一致。
- 清单按日期和餐次筛选周采购的逐条贡献，同实体同量纲才合计。未知份数、计件等保留原谱。库存按现有规范名去重，只存名称，配方与数量需另核。歧义词提示候选，不代选。开关关闭时只记录，推荐仍停用库存。
- 保存时从有效菜重建允许勾选的行，SQLite 写事务内再核对周计划、档案和个人食谱版本。有冲突须重新勾选。网页整档编辑也携带版本，旧 API 的无版本整档保存仍保留原行为。

## 复验

沿用[基线依赖配置](../balanced/REPORT.md#本机复验命令)，在仓库根目录运行。浏览器脚本自行创建临时库和回环端口。演示可在本工作树用 `.\v14\demo.ps1 -Port 8755` 重启，会沿用 `.tools/balanced-demo-8755`。

```powershell
& $py -m pytest -q -p no:cacheprovider v14/test_week.py corpus/test_final.py::test_atomic_week v13/test_web.py v13/test_risk.py v13/test_catalog.py::test_kitchen v14/test_lab.py::test_profile_race_and_failed_validation v13/test_receipts.py::test_restart_cross_store_and_profile v13/test_receipts.py::test_transaction_recheck_and_rollback corpus/test_food.py
& $py -m v14.verify_shopping (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
```

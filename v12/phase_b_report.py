"""Render measured outcomes, linked to the reviewed rows and tests."""
from phase_b import V, OUT, rows, read, check_register

def section(paragraph,table):
    audit=read(OUT/'audit_b.json')
    assert audit['checksums']==check_register()['checksums']
    tests=set(s.split('::')[-1].split('[')[0] for s in (OUT/'new.txt').read_text().splitlines())
    items=rows('decisions.tsv')
    assert all(x['test'] in tests for x in items)
    paragraph('## 五　g 的阶段 B 与执行方复核')
    paragraph(f"g 于 {audit['sealed']} 封存 B，检查的是 **8ce79fa**。本地提交 aeed5a4 收录七份原件及三份原始外证输入。下表记录 x 的事后处理，测试通过指本地工程回归，仍待 g 对修订版终审。")
    table(['编号','处理','依据','实际修改','通过的测试'],[[x[k] for k in ('id','decision','evidence','change','test')] for x in items])
    paragraph('### 来源核验范围')
    register=rows('evidence_review.tsv')
    searches=sum(x['g_method']=='verified_by_web_search' for x in register[:23])
    paragraph(f"v12/evidence_review.tsv 保留原 59 行主键。g 在 23 个来源中检索核对 {searches} 个，另抽查 N01 的 5 个食品，余下 {22-searches} 个按材料审阅，未直接抓取。g 从旧快照复算了 54 篇。B 的旧数值不含 A 后的 R29、R35 修订。")
    paragraph('x 对 16 个文献或产品链接直接取得 HTTP 200，另 5 个 curl 返回 403，经网页检索读取原网址正文。B06 直连 412，仅查到政府站原 PDF 索引第 1 节，保留条件情景。第 23 项 N01 从 USDA 重新下载 ZIP，重提 26 个食品的四项营养值及 10 个份量记录，与 sr.json 逐字节一致。可达性只描述查验当日。')
    paragraph(f"ZIP SHA-256 为 {read(V/'sr.json')['sha256']}。phase_b.py 独立按份量和每百克字段核对 {audit['recomputed']} 项贡献及 54 个批次，另以 CQ7 核对小计、缺值和边界。数字一致只验证运算，不能证明所选规格、可食比例或原文数量准确。")
    table(['条目','原始来源','施行日','使用边界'],[[x['source'],f"[{x['standard']}]({x['url']})",x['effective'],x['decision']] for x in rows('standards.tsv')])

def rerun(paragraph,table):
    rev=(V/'implementation.txt').read_text('utf8').strip() if (V/'implementation.txt').exists() else '本地实现工作副本'
    audit=read(OUT/'audit_b.json')
    paragraph('### 离线复算与文件索引')
    paragraph(f'实现提交 **{rev}**，随后的结果提交收录本报告和输出。使用含报告的版本，根目录按 v12/README.md 配置 Python、Java、ROBOT，执行 python -B v12/rebuild.py。无需联网、上游检出或旧工作区。单算 A 用 python -B v12/score.py review/g_v1.2/annotations.json，仅核 B 用 python -B v12/phase_b.py。后两项不重建图。')
    table(['用途','相对路径'],[
        ['约定及输入','PLAN_v1.2.md、v12/README.md、v12/lock/、review/blank_v1.2/'],
        ['原始参照和外证','review/g_v1.2/、v12/original_8ce79fa/、v12/before_A.json'],
        ['工作版证据与决定','v12/ 下 sources.tsv、sr.json、standards.tsv、evidence_review.tsv、decisions.tsv'],
        ['原始评分与对照','v12/out/ 下 ai.json、ai_metrics.tsv、ai_errors.tsv、ai_candidates.tsv、ai_recipes.json'],
        ['事后与同版差异','v12/out/ 下 post_A_changes.json、audit_b.json、transitions.json、summary.json'],
        ['验证与证据','v12/out/ 下 execution.json、checks.json、legacy.txt、new.txt、contributions.json、thermal.json'],
        ['交付','v12/report.md、v12/report.html']])
    paragraph('审校输入 SHA-256 如下。运行时对照固定摘要，不写回审校目录或证据表。')
    table(['目录','文件','SHA-256'],[[root,k,h] for root,d in [('review/g_v1.2/',audit['checksums']),('v12/original_8ce79fa/',audit['original'])] for k,h in d.items()])

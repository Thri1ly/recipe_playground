"""Read-only crosscheck against query output and score tables after rebuild."""
from collections import Counter
from html.parser import HTMLParser
from html5rdf import parse
from phase_a import ROOT,V as v,OUT as o,read,rows as table

class SafeTags(HTMLParser):
    def handle_starttag(self,tag,attrs):
        assert tag not in ('script','iframe','img','link','object','embed','video','audio')

def main():
    page=(v/'report.html').read_bytes()
    assert len(page)<512000
    SafeTags().feed(page.decode())
    doc = parse(page.decode(),namespaceHTMLElements=False)
    rows = [[''.join(c.itertext()).strip() for c in tr if c.tag in ('th','td')] for tr in doc.iter('tr')]
    links = [a.attrib['href'] for a in doc.iter('a')]
    md=(v/'report.md').read_text('utf8')
    assert '知识层 B 待审' not in md and 'PARTIAL' in md
    for line in (x for x in md.splitlines() if x.startswith('| ')):
        cells=line.strip('|').strip().split(' | ')
        if '---' not in cells and '](' not in line:
            assert cells in rows,cells
    for r in table(v/'sources.tsv')+table(v/'standards.tsv'):
        assert r['url'] in links and r['url'] in md,r['url']
    for r in table(v/'decisions.tsv'):
        assert list(r.values()) in rows
    metrics=table(o/'ai_metrics.tsv')
    assert len(metrics)==21
    for r in metrics:
        p,g,tp,fp,fn=[int(r[k]) for k in ['predicted','reference','tp','fp','fn']]
        assert p==tp+fp and g==tp+fn
        row=[str(i) for i in (p,g,tp,fp,fn)]+[f'{x:.2%}' for x in (tp/p,tp/g,2*tp/(p+g))]
        assert any(x[1:]==row for x in rows)
    checks=read(o/'checks.json')
    for k in ['base','full','extension-flat']:
        c=checks[k]
        assert c['robotExit']==c['reasonerExit']==0 and not c['unsat'] and not c.get('violations')
        assert [k,str(c['triples']),'0','0','0',str(c.get('violations','仅模式'))] in rows
    base,ext=[read(o/f'{name}.json') for name in ['base','extended']]
    old=read(ROOT/'reports/cq_diff.json')
    for k in ('cq1a','cq1b','cq2','cq3','cq4','cq5','cq6'):
        assert [row for row in base[k] if row[0]<='R24']==old[k]['actual']
    for k in ('cq1a','cq1b'):
        counts=Counter(x[1] for x in ext[k])
        assert sum(counts.values())==54 and f"{1-counts['U']/54:.1%}" in md
    trail={x[0]:x for x in rows if len(x)==6 and x[0].startswith('R') and len(x[0])==3}
    assert len(trail)==54
    for i,_,n,total,*_ in ext['cq7']:
        for idx,k in enumerate(('cq1a','cq1b'),2):
            values=[next(x[1] for x in graph[k] if x[0]==i) for graph in (base,ext)]
            assert trail[i][idx]=='→'.join(values)
        assert trail[i][4]==next(x[2] for x in ext['cq3'] if x[0]==i)
        assert trail[i][5]==n+'/'+total
    assert len(ext['cq3b'])==216 and len(ext['cq7'])==54
    assert not any(t=='QuickVeganRecipe' for i,t in ext['cq6'])
    assert all(s['exit']==0 for s in read(o/'execution.json')['steps'])
    print('PASS',len(page),'bytes',len(rows),'rows',len(links),'links')
if __name__=='__main__':main()

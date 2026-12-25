"""Read-only crosscheck against query output and score tables after rebuild."""
import csv
from html.parser import HTMLParser
from collections import Counter
from score import ROOT,read

class Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows=[]
        self.cell=None
        self.links=[]
    def handle_starttag(self,tag,attrs):
        assert tag not in ('script','iframe','img','link','object','embed','video','audio')
        if tag=='a':
            self.links.append(dict(attrs)['href'])
        if tag=='tr':self.rows.append([])
        if tag in ('th','td'):self.cell=''
    def handle_data(self,data):
        if self.cell is not None:self.cell+=data
    def handle_endtag(self,tag):
        if tag in ('th','td'):
            self.rows[-1].append(self.cell.strip())
            self.cell=None

def main():
    v=ROOT/'v12'
    o=v/'out'
    page=(v/'report.html').read_bytes()
    assert len(page)<512000
    html=Tables()
    html.feed(page.decode())
    md=(v/'report.md').read_text('utf8')
    assert '知识层 B 待审' not in md and 'PARTIAL' in md
    for line in (x for x in md.splitlines() if x.startswith('| ')):
        cells=line.strip('|').strip().split(' | ')
        if '---' not in cells and '](' not in line:
            assert cells in html.rows,cells
    def table(path):
        with path.open(encoding='utf8') as f:return list(csv.DictReader(f,delimiter='\t'))
    for r in table(v/'sources.tsv')+table(v/'standards.tsv'):
        assert r['url'] in html.links and r['url'] in md,r['url']
    for r in table(v/'decisions.tsv'):
        assert list(r.values()) in html.rows
    metrics=table(o/'ai_metrics.tsv')
    assert len(metrics)==21
    for r in metrics:
        p,g,tp,fp,fn=[int(r[k]) for k in ['predicted','reference','tp','fp','fn']]
        assert p==tp+fp and g==tp+fn
        row=[str(i) for i in (p,g,tp,fp,fn)]+[f'{x:.2%}' for x in (tp/p,tp/g,2*tp/(p+g))]
        assert any(x[1:]==row for x in html.rows)
    checks=read(o/'checks.json')
    for k in ['base','full','extension-flat']:
        c=checks[k]
        assert c['robotExit']==c['reasonerExit']==0 and not c['unsat'] and not c.get('violations')
        assert [k,str(c['triples']),'0','0','0',str(c.get('violations','仅模式'))] in html.rows
    base,ext=[read(o/f'{name}.json') for name in ['base','extended']]
    old=read(ROOT/'reports/cq_diff.json')
    for k in ('cq1a','cq1b','cq2','cq3','cq4','cq5','cq6'):
        assert [row for row in base[k] if row[0]<='R24']==old[k]['actual']
    for k in ('cq1a','cq1b'):
        counts=Counter(x[1] for x in ext[k])
        assert sum(counts.values())==54 and f"{1-counts['U']/54:.1%}" in md
    trail={x[0]:x for x in html.rows if len(x)==6 and x[0].startswith('R') and len(x[0])==3}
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
    print('PASS',len(page),'bytes',len(html.rows),'rows',len(html.links),'links')
if __name__=='__main__':main()

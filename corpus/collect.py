"""Recheck upstream Git objects and JSON-LD snapshots without executing source code."""
from pathlib import Path
import csv
import json
import re
import subprocess
from urllib.parse import quote
from hashlib import sha256

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CACHE = ROOT / '.tools'
HOW = '060a7433067336951686c23c9c9c0cf0bc87a32b'
X = '5e881f9d3b4cc61498e5869dfe4bc647c8082e5c'
CARDS = dict(zip('清炒菜心 西湖牛肉羹 白菜豆腐汤 奶白鱼汤 宋嫂鱼羹 荸荠炒荷兰豆'.split(),
                 ('yu-choy-stir-fry west-lake-beef-soup napa-cabbage-tofu-soup chinese-milky-fish-soup '
                  'chinese-fish-soup stir-fried-snow-peas-and-water-chestnuts').split()))
TOOLS = '电压力锅 砂锅 汤锅 炒锅 高压锅 电饭锅 电饭煲 煮锅 蒸锅 烤箱 电饼铛 平底锅 擦丝器 刮皮刀 擀面杖 蒸篦子 筷子 锅铲 过滤网 砧板 菜刀 小碗 大碗'.split()


def git(folder, *args):
    return subprocess.check_output(['git', '-C', CACHE / folder, *args])


def read_csv(file):
    with (HERE/file).open(encoding='utf-8-sig') as stream:
        return list(csv.DictReader(stream))


def export(file, rows):
    with (HERE / file).open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def lock():
    names = {row.split()[0] for row in (HERE/'recipes.txt').read_text().splitlines()}
    old = json.loads((ROOT/'v12/lock/sample.json').read_bytes())['records']
    oldpaths = {r['source_path'] for r in old}
    sources, decisions = {}, []

    def add(title, repo, version, path, raw, category, duplicate=False, span=None):
        who = 'Anduin2017/HowToCook 贡献者' if repo.startswith('Anduin') else 'xiongwilee/recipes 贡献者'
        url = f'https://github.com/{repo}/blob/{version}/{quote(path)}'
        lines = raw.decode('utf-8-sig').splitlines()
        a, b = span or (1, len(lines))
        url += f'#L{a}-L{b}'
        reason = '旧集同源' if duplicate else '纳入' if title in names else '本轮未选'
        if title in sources or title in ('五花肉白菜炖粉条','西红柿炖牛腩'): reason = '同名或别名未重复收录'
        if reason == '本轮未选':
            if title in ('红烧羊排','清炒荷兰豆','青豆羊排煲','西红柿炖牛腩'):
                reason = '空节或步骤不全'
            elif title in ('清蒸生蚝','勾芡香菇汤','蚝油生菜','葱烧海参','小炒肉'):
                reason = '数量或时间冲突待核'
            elif title in ('微波葱姜黑鳕鱼','香煎翘嘴鱼','鸡蛋花','冰粉'):
                reason = '操作风险待审'
        decisions.append(dict(来源=repo,标题=title,分类=category,结论=reason,链接=url))
        if reason != '纳入':
            return
        assert title not in sources
        text = '\n'.join(lines[a-1:b])
        ops = next((i for i in range(a,b+1) if lines[i-1].startswith('## 操作')),a)
        end = next((i-1 for i in range(ops,b+1) if lines[i-1].startswith('## 附加')),b)
        # Exclude serving rhetoric, measured portions and image captions from tool evidence.
        tool_text = '\n'.join(l for l in lines[a-1:end] if not l.lstrip().startswith('!'))
        tool_text = re.sub(r'(?:来上|喝|盛上|水|汤|油|汁)\s*[一二三四五半两\d.]+\s*[大小]?碗','',tool_text)
        tools = [t for t in TOOLS if t in tool_text]
        if not any(t.endswith('锅') for t in tools) and re.search('锅[中里底内]|入锅|热锅|下锅|起锅',tool_text):
            tools.append('锅')
        if not any('碗' in t for t in tools) and ('碗中' in tool_text or '碗底' in tool_text):
            tools.append('碗')
        if not tools and '盘子' in tool_text:
            tools.append('盘子')
        sources[title] = dict(author=who, version=version, url=url, source_path=path if not span else path+'#'+title,
            sha256=sha256(raw).hexdigest(), locator=f'L{a}–{b}，操作 L{ops}–{end}', category=category,
            license='Unlicense' if not span else '未见许可，仅事实',
            tools=tools, references=re.findall(r'https?://[^\s)]+',text))

    paths = git('how','ls-tree','-rz','--name-only',HOW,'dishes').decode().split('\0')
    paths = [p for p in paths if p.endswith('.md')]
    assert oldpaths <= set(paths)
    # Read the objects, not CRLF-translated files. No glob or shell interpolation.
    raw = subprocess.check_output(['git','-C',CACHE/'how','cat-file','--batch'],
                                  input=''.join(f'{HOW}:{p}\n' for p in paths).encode())
    for path in paths:
        header, raw = raw.split(b'\n',1)
        n = int(header.split()[-1])
        add(Path(path).stem,'Anduin2017/HowToCook',HOW,path,raw[:n],path.split('/')[1],path in oldpaths)
        raw = raw[n+1:]
    doc = git('x','show',X+':README.md')
    lines = doc.decode().splitlines()
    starts = [i for i,l in enumerate(lines,1) if l.startswith('### ') and not l.startswith('### [')] + [len(lines)+1]
    for a,b in zip(starts,starts[1:]):
        add(lines[a-1][4:].strip(),'xiongwilee/recipes',X,'README.md',doc,'README',span=(a,b-1))
    for title,slug in CARDS.items():
        html = (CACHE/(slug+'.html')).read_text()
        objs = [json.loads(j) for j in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>',html,re.S)]
        card, = [v for d in objs for v in d.get('@graph',[d]) if 'recipeIngredient' in v]
        fields = {k:card.get(k) for k in ('author','name','datePublished','recipeIngredient','recipeInstructions',
                                          'recipeYield','totalTime','recipeCuisine')}
        blob = json.dumps(fields,ensure_ascii=False,sort_keys=True).encode()
        url = f'https://omnivorescookbook.com/{slug}/'
        decisions.append(dict(来源='Omnivore’s Cookbook',标题=title,分类='Recipe',结论='纳入',链接=url))
        tools = [cn for word,cn in [('skillet','煎锅'),('wok','炒锅'),('steamer','蒸锅'),('pot','锅'),('bowl','碗')]
                 if re.search(r'\b'+word+r'\b',str(fields['recipeInstructions']))]
        sources[title] = dict(author=fields['author']['name'],version=fields['datePublished'],url=url,
            source_path=slug+'/',sha256=sha256(blob).hexdigest(),license='© Omnivore’s Cookbook，仅事实',
            locator='JSON-LD Recipe.recipeIngredient / recipeInstructions / recipeYield / totalTime',
            category='Recipe',tools=tools,references=[],yieldText=fields['recipeYield'][-1],total=fields['totalTime'])
    assert names == sources.keys(), names-sources.keys()
    return sources, decisions


if __name__ == '__main__':
    import sys
    data, pool = lock()
    if '--write' in sys.argv:
        (HERE/'sources.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',newline='\n')
        export('candidates.csv',pool)
    else:
        assert data == json.loads((HERE/'sources.json').read_bytes())
        assert pool == read_csv('candidates.csv')
    print(len(pool),len(data))

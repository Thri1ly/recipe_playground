"""原始预测只用文档、词表和段落规则。"""
import re,sys,datetime
from fractions import Fraction
from score import ROOT,LOCK,PACK,read,write,sha

aliases=dict(食盐='盐',食用盐='盐',大蒜='蒜',蒜瓣='蒜',蒜头='蒜',蒜粒='蒜',番茄='西红柿',饮用水='水',清水='水',纯净水='水',
             蒜末='蒜',姜片='姜',小米椒='小米辣',活虾='虾',纯干燕麦片='燕麦片',底油='油',葱花='葱')
vocab={l.split('\t')[1] for l in (ROOT/'data/ingredients.tsv').read_text('utf8').splitlines()}
vocab.update('''大白菜 芝麻酱 陈醋 熟白芝麻 豆腐 小葱 菜心 土豆 胡萝卜 香葱 炒菜料 肉香味 干辣椒 面粉 干面条 老抽 葱油酱汁 白醋 虾皮 芝麻油 牛奶 燕麦 玉米 奇异果 苹果 菠菜叶 柠檬 果蜜 冰 糯米 桂圆 燕麦片 蔬菜碎叶 冷冻花卷 虾 芝麻 面包片 干辣椒面 花生油 五香粉 草寇 八角 花椒 香叶 白芷 淡奶油 蛋挞皮 鸡蛋液 蛋黄 蛋清 炼乳 奶油 蛋挞液 草莓 果酱 吐司 黄瓜 汤圆 速冻汤圆 植物油 淀粉 辣椒 蒜泥 砂糖 红糖 番茄沙司 豆瓣酱 鸡精 牛肉'''.split())
def pattern(words):return re.compile('|'.join(sorted(words,key=lambda z:(-len(z),z))))
ingredient=pattern(vocab|set(aliases))
tool=pattern('炒锅 蒸锅 电蒸锅 电饭锅 电饭煲 平底锅 烤箱 烤盘 蒸箱 微波炉 空气炸锅 锅盖 锅铲 铁锅 汤锅 奶锅 煮锅 锅 蒸架 碗 刀 筷子 勺子 盘子 碟子 盖子 雪克杯 冰箱 容器 榨汁机 砧板 牙签 早餐杯 打蛋器 筛网 保鲜膜'.split())
units={'毫升':'ml','升':'L','克':'g','千克':'kg','mL':'ml','ML':'ml','G':'g'}
amount=re.compile(r'(约|差不多)?(\d+/\d+|\d+(?:\.\d+)?(?:[-~至～]\d+(?:\.\d+)?)?|[一二两三四五六七八九十半])(kg|ml|mL|ML|G|g|L|毫升|千克|克|升|根|茶匙|汤匙|头|把|叶|个|颗|片|滴|瓣|粒|勺|块|盒|杯)')
def number(s):
    if s in '一二两三四五六七八九十半':
        return str([1,2,2,3,4,5,6,7,8,9,10,0.5]['一二两三四五六七八九十半'.index(s)])
    return '-'.join(f'{float(Fraction(x)):g}' for x in re.split('[-~至～]',s))
def extract(lines):
    out=dict(events=[],equipment=[],steps=[])
    tools=set(); found=set(); phase=''
    for line,text in enumerate(lines,1):
        if text.startswith('## '):
            phase=text[3:].strip()
            continue
        if phase not in ('计算','必备原料和工具','操作'):continue
        s=re.sub(r'\s|\x60|\*\*','',text)
        if not s or s.startswith(('!','#')):continue
        if phase!='计算':
            for t in tool.finditer(s):
                z=t.group()
                if z not in tools and not re.search('不要用|不用|或|出|入|下|开|起|关|回|热',s[max(0,t.start()-3):t.start()]):
                    tools.add(z);out['equipment'].append([line,z])
        if phase=='操作':
            if not re.match(r'^(?:\d+\.|[-*])',s) or s.endswith(('：','？','二选一）')) or re.match(r'^\d+\.(?:开心|享用|完成|Enjoy|此时是)',s):continue
            if re.match(r'^[-*]',s) and not re.search('切|搅拌|淋|放|盖|晃动',s):continue
            out['steps'].append([line])
        elif phase!='计算' or not re.match(r'^(?:[-*]|\d+\.)',s):continue
        pos=0
        for chunk in re.split('[，、；。]',s):
            if '可选' in chunk or '建议' in chunk[:3]:continue
            m=ingredient.search(chunk)
            if not m:continue
            z=aliases.get(m.group(),m.group())
            if z in found:continue
            match=amount.search(chunk[m.end():]) or amount.search(chunk[:m.start()])
            if phase=='操作' and not (match or re.search('加入|倒入|补水|裹上|放入|底油|黄油',chunk)):continue
            if phase=='计算' and not match and len(chunk)>13:continue
            q=u=''
            if match:
                approx,n,unit=match.groups()
                u=units.get(unit,unit)
                q=('~' if approx else '')+number(n)
                if '*份数' in chunk:q='='+q+'*份数'
                if '/per' in chunk:q='='+q+'/per'
            else:
                expr=re.search('适量|少许|若干',chunk)
                if expr:q=expr.group()
            pos+=1;found.add(z);out['events'].append([line,pos,z,q,u])
    return out

def run(group):
    result={}
    for r in read(LOCK/'sample.json')['records']:
        if r['group']!=group:continue
        p=PACK/'source'/f"{r['id']}.md"
        assert sha(p)==r['sha256']
        result[r['id']]=extract(p.read_text('utf-8-sig').splitlines())
    return result

if __name__=='__main__':
    def now():return datetime.datetime.now().astimezone().isoformat()
    def hashes(names):return {n:sha(ROOT/n) for n in names}
    mode=sys.argv[1]
    if mode=='freeze':
        assert not (LOCK/'rules.json').exists()
        write(LOCK/'dev.json',run('dev'))
        write(LOCK/'rules.json',dict(frozen=now(),sha256=hashes(['v12/extract.py','v12/score.py','data/ingredients.tsv','v12/lock/dev.json','v12/lock/sample.json','review/blank_v1.2/README.md','review/blank_v1.2/parameters.json'])))
    else:
        expected=read(LOCK/'rules.json')['sha256']
        assert hashes(expected)==expected
        if mode=='first-hold':
            assert not (LOCK/'hold.json').exists()
            write(LOCK/'hold.json',run('hold'))
            write(LOCK/'first.json',dict(ran=now(),sha256=hashes(['v12/lock/hold.json','v12/lock/rules.json'])))
        else:
            assert mode=='check'
            expected=read(LOCK/'first.json')['sha256']
            assert hashes(expected)==expected
            for group in ['dev','hold']:assert run(group)==read(LOCK/(group+'.json'))

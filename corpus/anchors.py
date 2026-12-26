"""Produce reproducible source pointers, without publishing source prose or photos."""
import csv
import json
import re
from collections import Counter
from .collect import HERE, X, HOW, CARDS, git, export

EQUIV = {
 '蒜':'蒜瓣 大蒜 蒜蓉 蒜头 蒜子 蒜末', '葱':'葱花 香葱 大葱 小葱 葱白',
 '姜':'生姜 姜片 姜末 姜丝', '盐':'食盐 食用盐', '水':'清水 热水 开水 饮用水 冷水',
 '食用油':'油', '油':'食用油', '蚝油':'耗油','糖':'白糖 白砂糖','姜末':'姜 姜沫',
 '大米粉':'米粉', '红辣椒':'红椒','蒜头':'蒜','葱花':'葱','葱白':'葱','大蒜':'蒜','姜片':'姜',
 '蛋清':'鸡蛋清','嫩豆腐':'豆腐','内酯豆腐':'豆腐','小南瓜':'南瓜','小米辣':'小米椒',
 '小米椒':'小米辣','生抽':'酱油', '干木耳':'木耳', '湿木耳':'木耳','米粉':'粉',
 '猪肉':'猪瘦肉','里脊肉':'里脊','香葱':'小葱','老姜':'姜','瘦肉':'肉','动物油':'猪油',
 '熟腊肉':'腊肉','红薯粉丝':'粉丝','鲜香菇':'香菇','白豆腐':'豆腐','熟松子仁':'松子仁',
 '莲藕':'藕','肉末':'肉沫','青辣椒':'辣椒','小葱':'葱','干辣椒面':'辣椒面','料酒':'料/黄酒'
}
# Recipe card array indices are one-based, including alternatives sharing one slot.
CARD_INDEX = {'清炒菜心':'1 2 3 3 4','西湖牛肉羹':'1 2+12 3 4+9 5 6 7 8 10 11 13 S2+4',
 '白菜豆腐汤':'6 8 1 2 3 4 5 7 9 9 10 11','奶白鱼汤':'1 1 2 3 4 5 6 7 8 9',
 '宋嫂鱼羹':'1 2+12 2+12 3+14 4+10 5+9 6 7 8 11 13 15 16 17 18 19 19 20',
 '荸荠炒荷兰豆':'5 4 3 2 1 6'}


def clean(text):
    return re.sub(r'\s|[*#：:=，,]','',text).lower().replace('克','g').replace('毫升','ml').replace('~','-').replace('～','-')


def main():
    sources = json.loads((HERE/'sources.json').read_bytes())
    raw = {}
    for title,src in sources.items():
        if title in CARDS:
            continue
        code,folder = (HOW,'how') if src['version']==HOW else (X,'x')
        path = src['source_path'].split('#')[0]
        lines = git(folder,'show',code+':'+path).decode('utf-8-sig').splitlines()
        a,b = map(int,re.findall(r'\d+',src['locator'])[:2])
        raw[title] = {n:clean(lines[n-1]) for n in range(a,b+1) if not lines[n-1].startswith('!')}
    out=[]
    for r in csv.DictReader((HERE/'bindings.csv').open(encoding='utf-8-sig')):
        n,name,amount = r['菜名'],r['原词'],r['用量']
        if n in CARDS:
            tag='食谱卡序号'
            loc=CARD_INDEX[n].split()[int(r['证据行'])-2]
        else:
            terms = [name,*EQUIV.get(name,'').split()]
            mentions = [i for i,line in raw[n].items() if any(t in line for t in terms)]
            q=clean(amount)
            direct = [i for i in mentions if q and any(t+q in raw[n][i] or q+t in raw[n][i] for t in terms)]
            related = [i for i in mentions if q and q in raw[n][i]]
            tag='量词邻接' if direct else '同一行候选' if related else '词面候选' if mentions else '查全段'
            loc=','.join(map(str,direct or related or mentions)) or sources[n]['locator']
        out.append(dict(编号=r['食谱'],菜名=n,摘要行=r['证据行'],原词=name,原量=amount,定位方式=tag,上游行或序号=loc))
    export('anchors.csv',out)
    print(Counter(r['定位方式'] for r in out))
    print([(r['菜名'],r['原词']) for r in out if r['定位方式']=='查全段'])


if __name__=='__main__':
    main()

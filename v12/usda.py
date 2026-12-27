"""Reproduce the small SR Legacy extract from the official CSV archive."""
import csv,io,zipfile,sys
if __package__:
    from .score import write, sha
else:
    from score import write, sha
from pathlib import Path
names={'柠檬':167746,'草莓':167762,'奇异果':168153,'南瓜':168448,'糯米':168883,
       '蒜':169230,'姜':169231,'西葫芦':169291,'金针菇':169382,'白砂糖':169655,'小米':169702,
       '大白菜':169979,'花菜':169986,'土豆':170026,'胡萝卜':170393,'西红柿':170457,
       '重奶油':170859,'黑胡椒':170931,'加糖炼乳':171275,'鸡蛋':171287,'苹果':171688,'蛋黄':172184,
       '全脂牛奶':172217,'黄油':173430,'盐':173468,'水':174158}
portion_ids=[82567,84480,86685,86689,88376,88379,89192,89195,90045,93847]
def table(archive, name):
    with zipfile.ZipFile(archive) as z:
        path, = [p for p in z.namelist() if p.endswith('/'+name+'.csv')]
        with z.open(path) as stream:
            yield from csv.DictReader(io.TextIOWrapper(stream,encoding='utf8'))

def extract(path):
    foods={int(r['fdc_id']):dict(food=r['description'],nutrients={},portions={}) for r in table(path,'food') if int(r['fdc_id']) in names.values()}
    ids=['1008','1003','1004','1005']
    columns={r['id']:r['name']+' ('+r['unit_name']+')' for r in table(path,'nutrient') if r['id'] in ids}
    for r in table(path,'food_nutrient'):
        i=int(r['fdc_id']);k=r['nutrient_id']
        if i in foods and k in ids:
            assert k not in foods[i]['nutrients'] and r['amount']
            foods[i]['nutrients'][k]=r['amount']
    for r in table(path,'food_portion'):
        if int(r['id']) in portion_ids:
            foods[int(r['fdc_id'])]['portions'][r['id']]={k:r[k] for k in ['amount','modifier','gram_weight']}
    assert all(set(f['nutrients'])==set(ids) for f in foods.values())
    return dict(source='USDA FoodData Central SR Legacy April 2018 / per 100 g',sha256=sha(path),columns=columns,names=names,foods=foods)

if __name__=='__main__':write(Path(sys.argv[2]),extract(Path(sys.argv[1])))

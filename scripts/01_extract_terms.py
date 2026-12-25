from common import *
start=time.monotonic()
groups={'菜品与食谱':'做法 份量 份 人 每人 难度 分钟 小时 可选 预计 大约','过程与技法':'焯水 焯好 切丁 炒 蒸 切 热 煮 洗 熬 烤 烧开 腌制 搅拌 沥干 浸泡 混合 翻拌 冷藏 等待','设备与计量':'炒锅 铁锅 锅 烤箱 电饭煲 蒸锅 煮锅 刀 碗 筷子 盘 锅铲 冰箱 克 毫升 ml g 瓣 片 个 汤匙 滴 根 适量 份数 高度','食材与饮食属性':'花生 花生酱 虾 虾皮 鸡蛋 牛奶 姜 葱 蒜 洋葱 小葱 蒜末 蒜头 蚝油 料酒 番茄 西红柿 生抽 酱油 主料 辅料 调料 食用油 植物油 叶菜 花菜 南瓜 白糖 白砂糖 猪油 芹菜 西葫芦 鸡肉 冬瓜 虫草花 猪肉 鸡翅 罗氏虾 黄油 腊肠 娃娃菜 小米 香油 芝麻油 米 味精 金针菇 银耳 莲子 红枣 枸杞 冰糖 三文鱼 牛油 冬菇 金菇 大米 老干妈 面 蕨根粉 油泼辣子 荞麦面 火锅底料 生菜 辣椒油 花椒油 水 盐 醋 胡椒粉 麻油 生粉 糖 芥末 小米辣 蜂蜜 鸡汤 骨头汤'}
from collections import defaultdict
hits=defaultdict(list)
for r,ls in rows():
 sec='标题与简介'
 for i,l in enumerate(ls,1):
  if l.startswith('## '):sec=l[3:]
  for g,terms in groups.items():
   for w in terms.split()+([r['title']] if g=='菜品与食谱' else []):
    for _ in range(l.count(w)):hits[g,w].append((r['source_path'],i,sec,l))
out=[]
for (g,w),a in sorted(hits.items(),key=lambda x:-len(x[1])):
 out.append((w,len(a),*a[0],g,'保留','来源及风险逐项核查' if g=='食材与饮食属性' else '支持过程、计量和检索',json.dumps([(x[0],x[1]) for x in a],ensure_ascii=False)))
table('docs/02_term_extraction_raw.csv','term frequency path line section example area decision basis positions',out)
stage('G2_terms',start,terms=len(out),occurrences=sum(map(len,hits.values())))

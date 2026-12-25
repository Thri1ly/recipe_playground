"""只读 g 独立资料。输出比较文件，不参与抽取、分类或正式冻结。"""
from queries import *
import zipfile,io
from decimal import ROUND_HALF_UP
G=Path('review/g')
OLD=Path('reports/iterations/pre_p3')
def percent(n,d):
 return str((Decimal(n)*100/d).quantize(Decimal('.01'),rounding=ROUND_HALF_UP))+'%' if d else 'N/A'
def rated(n,d):return {'n':n,'d':d,'pct':percent(n,d)}
def audit():
 guard=load(OLD/'guard.json')
 for p,h in guard.items():assert digest(p)==h,p
 meta=load(G/'review_meta.json');a=load(G/'independent_review.json');b=load(G/'adjudication.json')
 blank=load(G/'blank_audit.json')
 assert blank['overall_status']==meta['blank_audit_status']=='PASS'
 assert digest('review/blank.zip')==blank['integrity_checks']['blank_zip_sha256']
 with zipfile.ZipFile('review/blank.zip') as z:
  for f in z.namelist():assert z.read(f)==(Path('review/blank')/f).read_bytes()
  for line in read('review/blank/SHA256SUMS.txt').splitlines():
   h,f=line.split('  ',1);assert sha(z.read(f))==h
 assert meta['phase_a_locked_hashes']==b['phase_a_integrity_hashes']
 for item in meta['files']:
  p=Path(item['relative_path'])
  assert p.parent==G and p.stat().st_size==item['bytes'] and digest(p)==item['sha256']
 for f,v in meta['phase_a_locked_hashes'].items():assert digest(f)==v['sha256'] and Path(f).stat().st_size==v['bytes']
 mf=load(MF);recipes={r['id']:r for r in mf['records']};texts={k:read(SEL/r['source_path']).splitlines() for k,r in recipes.items()}
 for x in meta,a,b:
  assert x['schema_version']=='1.1' and x['reviewer']=='g' and x['reviewer_kind']=='ai' and x['strict_human_blind'] is False and x['corpus_commit_sha']==mf['commit_sha']
 assert a['rubric_version'].startswith('PLAN.md v1.1')
 assert len(a['recipes'])==len(recipes)==24 and set(recipes)=={r['id'] for r in a['recipes']}
 for r in a['recipes']:
  k=r['id']
  assert all(r[key]==recipes[k][key] for key in ['title','category','source_path','sha256','pilot'])
  assert digest(SEL/r['source_path'])==r['sha256']==digest(Path('review/blank/source')/(k+'.md'))
  for field in ['cq1a','cq1b','cq2','cq3']:
   assert all(1<=i<=len(texts[k]) for i in r[field]['evidence_lines'])
  for u in r['raw_ingredients']:assert 1<=u['line']<=len(texts[k])
  for d in r['explicit_necessary_dependencies']:
   assert all(1<=n<=len(texts[k]) for n in d['evidence_lines'])
  assert set(r['target_coverage'])==set(params['cq1b'])
 refs=defaultdict(list)
 with (G/'evidence.csv').open(encoding='utf-8-sig') as f:
  for i,e in enumerate(csv.DictReader(f),2):
   k=e['recipe_id'];lo=int(e['line_start']);hi=int(e['line_end'])
   assert recipes[k]['source_path']==e['source_path'] and 1<=lo<=hi<=len(texts[k])
   assert e['raw_quote']==' / '.join(l.strip() for l in texts[k][lo-1:hi] if l.strip()),i
   refs[k].append(dict(record=i,**e))
 assert set(refs)==set(recipes)
 for mode,ext in [('full',''),('pilot','_pilot')]:
  sm=a['cq_summary_'+mode];p=load(GOLD/('parameters'+ext+'.json'))
  assert p==sm['parameters']==load(Path('review/blank')/('parameters'+ext+'.json'))
  scope={k for k,r in recipes.items() if not ext or r['pilot']}
  assert sorted(sm['recipe_ids'])==sorted(scope)
  v=load(G/('expected'+ext+'_g.json'))
  assert set(v)==set(p)
  for k,rr in v.items():
   assert all(len(row)==len(cols[k].split()) and row[0] in scope for row in rr)
   assert len({tuple(row[:keys[k]]) for row in rr})==len(rr)
  for k,pos in [('cq1a',1),('cq1b',1),('cq3',2)]:
   assert {row[0]:row[pos] for row in v[k]}==sm[k]['status_by_recipe']=={r['id']:r[k]['status'] for r in a['recipes'] if r['id'] in scope}
  assert sorted(x[0] for x in v['cq2'])==sorted(sm['cq2']['matched_ids'])
  assert [sm['cq4']['recipe_id'],sm['cq4']['target_step']]==p['cq4']
  assert {(x[1],x[2]) for x in v['cq4']}=={(x['step_id'],y) for w,y in [('direct','direct'),('indirect_only','indirect')] for x in sm['cq4'][w]}
  assert sm['cq5']['target_ingredient']==p['cq5']
  assert sorted(x[1] for x in v['cq5'])==sorted(x['usage_id'] for x in sm['cq5']['events'])
  assert {(x[0],x[1]) for x in v['cq6']}=={(i,c) for c in p['cq6'] for i in sm['cq6'][c]}
  for row in v['cq5']:
   assert row[-1]==texts[row[0]][int(row[1].split('_U')[1])-1]
 return a,b,refs,dict(meta=meta,meta_sha256=digest(G/'review_meta.json'),review_files_verified=len(meta['files']),quotes_verified=sum(map(len,refs.values())),blank_sha256=digest('review/blank.zip'),blank_status=blank['overall_status'],parameter_sets_verified=2,commit=mf['commit_sha'],samples_verified=len(recipes),version=a['rubric_version'],baseline_sha256=digest(OLD/'baseline.zip'))

def align(diff,ai,draft):
 out={}
 for k in params:
  maps={}
  for who,rs in [('system',diff[k]['actual']),('draft',draft[k]),('g',ai[k])]:
   m={tuple(r[:keys[k]]):r for r in rs}
   assert len(m)==len(rs) and all(len(r)==len(cols[k].split()) for r in rs)
   maps[who]=m
  union=sorted(set.union(*(set(v) for v in maps.values())))
  out[k]=dict(columns=cols[k].split(),key=cols[k].split()[:keys[k]],rows=[dict(key=u,**{who:m.get(u) for who,m in maps.items()}) for u in union],pairs={})
  for left,right in [('system','draft'),('system','g'),('draft','g')]:
   l=maps[left];r=maps[right]
   out[k]['pairs'][left+'_vs_'+right]=dict(equal=sum(l.get(x)==r.get(x) for x in union),left_only=sorted(l.keys()-r.keys()),right_only=sorted(r.keys()-l.keys()),changed=[dict(key=x,fields=[col for col,i,j in zip(cols[k].split(),l[x],r[x]) if i!=j]) for x in union if x in l and x in r and l[x]!=r[x]])
 return out

# 归一到本项目的原料粒度。只用于复核表连接，绝不写回实例。
ALIASES=dict(叶菜类蔬菜='叶菜',大蒜='蒜',饮用水='水',清水='水',芹菜='香芹',食用盐='盐',姜丝='姜',蒜头='蒜',鸡翅中='鸡翅',黑胡椒粉='黑胡椒',猪肉末='猪肉',米='大米',味素='味精',食盐='盐',去心莲子='莲子',北方大米='大米',半干荞麦面='荞麦面')
ALIASES.update({'香油（芝麻油）':'芝麻香油','江南米/北方大米':'大米'})
def ingredients(r,s):
 rows=[];used=set();unmatched_candidates=set(s['candidates'].split())-{'-'}
 for j,u in enumerate(r['raw_ingredients'],1):
  name=u['canonical_hint'];norm=ALIASES.get(name,name)
  found=[v['id'] for v in s['usage'] if v['ingredient']==norm and v['id'] not in used and int(re.search(r'_U(\d+)',v['id'])[1])==u['line']]
  method='原文行与规范词' if found else ''
  if not found:
   same=[v['id'] for v in s['usage'] if v['ingredient']==norm and v['id'] not in used]
   if len(same)==1 and sum(ALIASES.get(x['canonical_hint'],x['canonical_hint'])==norm for x in r['raw_ingredients'])==1:
    found=same;method='同谱唯一同料异行，材料清单与操作分述'
   elif len(same)>1 and '总' in s['review'] and sum(x['canonical_hint']==name for x in r['raw_ingredients'])==1:
    found=same;method='同谱总量与多步事件聚合，只计一次映射'
  used.update(found)
  candidates=[x for x in unmatched_candidates if x.split(':')[1].startswith(name)]
  unmatched_candidates.difference_update(candidates)
  rows.append(dict(id=r['id'],ordinal=j,line=u['line'],hint=name,normalized=norm,raw=u['raw_text'],flag=u['optional_or_pending'],mapped=found,method=method or ('仅作候选' if candidates else '未匹配'),candidates=sorted(candidates),note=u['note']))
 return rows,sorted({x['id'] for x in s['usage']}-used),sorted(unmatched_candidates)

def measure(scope,rs,records,diff,coverage,graph_):
 events=[];candidate_only={};usage_only={};direct=set();gold={};unresolved=[];cells=[]
 for k in sorted(scope):
  r=rs[k];s=records[k];items,extra,cands=ingredients(r,s)
  events+=items
  if extra:usage_only[k]=extra
  if cands:candidate_only[k]=cands
  for d in r['explicit_necessary_dependencies']:
   edge=(d['from_step_id'],d['to_step_id'])
   assert edge not in gold and all(x.startswith(k+'_S') for x in edge)
   gold[edge]=d
  for f,t in [e.split('>') for e in s['edges'].split()]:direct.add((k+f'_S{int(f):02}',k+f'_S{int(t):02}'))
  for t,v in r['target_coverage'].items():cells.append([k,t,v,coverage[k,t]])
 gs=set(gold)
 assert direct=={(short(x),short(y)) for x,y in graph_.subject_objects(R.directlyPrecedes) if short(x).split('_')[0] in scope}
 reach={(short(x),short(y)) for x,y in graph_.subject_objects(R.precedes) if short(x).split('_')[0] in scope}
 assert direct<=reach
 screens={}
 for q,n in [('cq1a',1),('cq1b',1),('cq3',2)]:
  actual={x[0]:x[n] for x in diff[q]['actual']}
  unknown={i for i in scope if rs[i][q]['status']=='U'}
  false={x for x in unknown if actual[x]=='Y'}
  screens[q]=dict(**rated(len(false),len(unknown)),unknown=sorted(unknown),released=sorted(false))
 screens['combined']=rated(sum(x['n'] for x in screens.values()),sum(x['d'] for x in screens.values()))
 screens['targets']=rated(sum(v=='unknown' and w=='verifiedAbsent' for k,t,v,w in cells),sum(v=='unknown' for k,t,v,w in cells))
 base=[e for e in events if not e['flag']]
 # 敏感性分析：计入正文已选味素和确定投米但米种未定的条目。与原始布尔标签分列。
 expanded=[e for e in events if not e['flag'] or e['hint'] in ('味素','江南米/北方大米')]
 def count(items):return rated(sum(bool(x['mapped']) for x in items),len(items))
 return dict(scope=sorted(scope),strict=count(base),expanded=count(expanded),all_mapped=count(events),accounted=rated(sum(bool(x['mapped'] or x['candidates']) for x in events),len(events)),events=events,usage_only=usage_only,candidate_only=candidate_only,
  direct=rated(len(gs&direct),len(gs)),precision=rated(len(gs&direct),len(direct)),reachable=rated(len(gs&reach),len(gs)),edges=[dict(**d,direct=e in direct,reachable=e in reach) for e,d in sorted(gold.items())],missing_edges=sorted(gs-direct),extra_edges=sorted(direct-gs),unreachable=sorted(gs-reach),screening=screens,target_cells=cells,cell_differences=[v for v in cells if v[2]!=v[3]])

def read_coverage(data):
 return {(r['id'],r['target']):r['status'] for r in csv.DictReader(io.StringIO(data.lstrip('\ufeff')))}

def g_reported(b,scope):
 m=b['diagnostic_metrics_ai_reference']
 i=m['metric_1_ingredient_normalization_coverage'][scope]
 e=m['metric_2_cooking_dependency_coverage'][scope]
 u=m['metric_3_unknown_false_positive_rate']
 t=u['recipe_x_target_'+scope]
 def report(n,d,p):
  return dict(**rated(n,d),published=p)
 data={'expanded':report(i['sys_mapped_matching_g_baseline'],i['g_baseline_actual_events'],i['baseline_normalization_coverage_rate']),
 'direct':report(e['exact_direct_matched'],e['g_necessary_direct_edges'],e['direct_coverage_rate']),
 'reachable':report(e['transitive_covered_of_g'],e['g_necessary_direct_edges'],e['transitive_coverage_rate']),
 'precision':report(e['exact_direct_matched'],e['sys_direct_edges'],e['direct_precision_rate']),
 'targets':report(t['sys_misjudged_verifiedAbsent_count'],t['g_unknown_cells'],t['unknown_false_positive_rate'])}
 if scope=='full_24':
  n,d=re.search(r'候选全集.*?([0-9]+) / ([0-9]+)',read(G/'README.md')).groups()
  data['accounted']=report(int(n),int(d),i['accounted_in_usage_or_candidate_over_all_raw'])
 for k,x in u['screening_cqs_'+scope].items():
  data[k.split('_')[0]]=report(x['sys_false_positive_Y_count'],x['g_unknown_count'],x['unknown_false_positive_rate'])
 for value in data.values():
  pub=value['published']
  value['rounding_match']=value['pct']==('N/A' if pub=='N/A' else f"{Decimal(str(pub))*100:.2f}%")
 return data

def run(diff,g):
 a,b,refs,verified=audit()
 rs={x['id']:x for x in a['recipes']}
 data={x['id']:x for x in load(DATA/'extracted_recipes.json')}
 scope=set(data);ps={k for k,r in rs.items() if r['pilot']}
 assert scope==(ps if pilot else set(rs))
 sm=a['cq_summary_pilot' if pilot else 'cq_summary_full']
 ai=load(G/('expected'+suffix+'_g.json'));draft=load(GOLD/('expected'+suffix+'.json'))
 raw_lines={i:read(SEL/r['source_path']).splitlines() for i,r in rs.items()}
 verified['phase_A_nonliteral']=[dict(id=k,line=x['line'],hint=x['canonical_hint'],raw=x['raw_text'],source=raw_lines[k][x['line']-1]) for k,r in rs.items() for x in r['raw_ingredients'] if x['raw_text'] not in raw_lines[k][x['line']-1]]
 phase_changes=[]
 for event in sm['cq5']['events']:
  row=next(r for r in ai['cq5'] if r[1]==event['usage_id'])
  assert row[3:8]==[event['quantity_type'],*[str(event[k] or '') for k in ['value','lo','hi','unit']]]
  phase_changes.append(dict(usage=row[1],phase_A_role=event['role'],phase_B_role=row[2],phase_A_raw=event['raw'],phase_B_raw=row[-1]))
 with zipfile.ZipFile(OLD/'baseline.zip') as z:
  def previous(file):return z.read(file).decode('utf8')
  prev=json.loads(previous((OUT/'cq_diff.json').as_posix()))
  d0={r['id']:r for r in json.loads(previous((DATA/'extracted_recipes.json').as_posix()))}
  cv0=read_coverage(previous((DATA/'target_coverage.csv').as_posix()))
  h=graph().parse(data=previous((ONT/'recipe_inferred.ttl').as_posix()),format='ttl')
 cv=read_coverage(read(DATA/'target_coverage.csv'))
 assert len(cv)==len(scope)*5
 sets={'pilot_4':ps} if pilot else {'full_24':scope,'pilot_4':ps,'remaining_20':scope-ps}
 scores={key:dict(self_report=g_reported(b,key),pre=measure(ids,rs,d0,prev,cv0,h),current=measure(ids,rs,data,diff,cv,g)) for key,ids in sets.items()}
 # g 正文与结构化材料分开核对，不用总数抵消分组差异。
 line=next(line for line in read(G/'adjudication.md').splitlines() if '**3e.' in line)
 md_pairs=dict(zip(['full_24','pilot_4','remaining_20'],re.findall(r'([0-9]+) / ([0-9]+) = ([0-9.]+%)',line),strict=True))
 for group,s in scores.items():
  n,d,pct=md_pairs[group]
  td=s['pre']['screening']['targets']
  ids=s['pre']['scope']
  dist={i:sum(v=='unknown' for v in rs[i]['target_coverage'].values()) for i in ids}
  assert sum(dist.values())==td['d']
  s['markdown_targets']=dict(file='review/g/adjudication.md §3e',n=int(n),d=int(d),published=pct,rounding_match=pct==percent(int(n),int(d)),pre_counts_equal=(int(n),int(d))==(td['n'],td['d']),phase_A_by_recipe=dist)
  m1=b['diagnostic_metrics_ai_reference']['metric_1_ingredient_normalization_coverage'][group]
  s['raw_rates']={}
  for key,source in [('all_mapped','mapped_in_hasIngredientUsage_over_all_raw'),('accounted','accounted_in_usage_or_candidate_over_all_raw')]:
   pub=m1[source]
   s['raw_rates'][key]=dict(published=pub,rounding_match=s['pre'][key]['pct']==f'{Decimal(str(pub))*100:.2f}%',denominator_match=s['pre'][key]['d']==m1['g_all_raw_mentions_incl_pending'])
  for k,m in s['self_report'].items():
   v=s['pre'][k] if k in s['pre'] else s['pre']['screening'][k]
   m['pre_counts_equal']=(v['n'],v['d'])==(m['n'],m['d'])
 save(OUT/'ai_metrics.json',scores)
 before=align(prev,ai,draft);now=align(diff,ai,draft)
 save(OUT/'three_way.json',dict(identity='g (AI, not human blind)',parameters=params,pre=before,current=now,phase_A_B_oil=phase_changes,auxiliary=dict(ai=sm['cq6']['NonVeganRecipe_aux'],system=sorted(short(x) for x in g.subjects(T,R.NonVeganRecipe)))))
 save(OUT/'ai_evidence.json',dict(audit=verified,quotes={k:refs[k] for k in sorted(scope)},boundary_adjudications=b['boundary_adjudications'],role_notes=phase_changes,alias_table=ALIASES,phase_A_key='independent_review.json/recipes keyed by id',source_lines={i:{str(n):ls[n-1] for n in nums} for i,nums in {'R01':[11,28],'R02':[24,34],'R08':[40,42,43,44],'R12':[5,26,27,28,29,30],'R19':[13,14,27,29,36,37],'R23':[15,16,17,26,41,44,52,57,60]}.items() if i in scope for ls in [read(SEL/rs[i]['source_path']).splitlines()]}))
 return dict(reviewer='g',kind='ai',human_blind=False,scope=len(scope),status='AI_REFERENCE_COMPARED',phase_B_equal_groups=[k for k,v in now.items() if v['pairs']['system_vs_g']['equal']==len(v['rows'])],human_freeze=False)

if __name__=='__main__':print(run(load(OUT/'cq_diff.json'),graph().parse(ONT/'recipe_inferred.ttl')))

import glob,json,os
paths=glob.glob('runs/*.json')+glob.glob('sensitivity/*.json')+glob.glob('aware/*.json')+glob.glob('aware50/*.json')
count=dict(paths=0,year_checks=0,deadline_team_checks=0,carry_checks=0,full_salary_cut_checks=0,full_salary_trade_checks=0,failed_deadline_teams=0)
for p in paths:
 try:x=json.load(open(p))
 except ValueError:continue
 count['paths']+=1
 for n,r in enumerate(x['rows']):
  count['year_checks']+=1
  if n:
   assert r['brought']==x['rows'][n-1]['carry'],(p,r['year'],'carry')
   count['carry_checks']+=6
  for t in r['deadline']:
   count['deadline_team_checks']+=1
   assert not t['legal'] or t['used']<=r['cap'],(p,r['year'],t)
   if not t['legal']:count['failed_deadline_teams']+=1
   assert t['dead']>=r['brought'][t['team']]['cut']+r['brought'][t['team']]['pen'],(p,r['year'],t)
  assert all(n<=50 for n in r['rosters'])
  assert all(d['cut']>=0 and d['pen']>=0 for d in r['carry'])
  if x['id']!='S0-50':
   for c in r['cuts']:
    if c['salary'] is None or c['netRelief'] is None:continue
    assert c['netRelief']==c['salary']-c['deadNow'],(p,r['year'],c)
    count['full_salary_cut_checks']+=1
   for t in r['trades']:
    assert t['sellerRelief']==t['buyerBurden'],(p,r['year'],t)
    count['full_salary_trade_checks']+=1
print(json.dumps(count,indent=2))

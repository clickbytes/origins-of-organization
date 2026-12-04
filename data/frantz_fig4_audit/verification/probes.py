import csv,json,tempfile
from pathlib import Path
from analysis.frantz_fig4_audit import CSV_FIELDS,score
root=Path(tempfile.mkdtemp(prefix='frantz-probes-'))
times=['0.5','1','2','3']; ages=['0.5','6','12','24']
for i,(error,expected) in enumerate([('0.049999999999','accurate'),('0.05','accurate'),('0.050000000001','inconclusive'),('0.13505263157894737','inconclusive'),('0.13505263157894738','persistent_discrepancy')]):
 rows=[dict(age_h=a,time_h=t,log_low='0',log_nominal='',log_high='0',status='mapped',point_ids='p') for a in ages for t in times]
 path=root/f'{i}.csv'
 with path.open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=CSV_FIELDS,lineterminator="\n");w.writeheader();w.writerows(rows)
 lock=root/f'{i}.json';lock.write_text(json.dumps({'score_threshold_log':'0.13505263157894737','predictions':[{'time_h':t,'model_log':error,'reference_12h_log':'0'} for t in times]}))
 out=root/f'out{i}';score(path,lock,out);v=json.loads((out/'report.json').read_text())['verdict'];assert v==expected,(error,v);print(error,v)
for i,change in enumerate(('nan','age','duplicate','bounds','missing')):
 rows=[dict(age_h=a,time_h=t,log_low='0',log_nominal='',log_high='0',status='mapped',point_ids='p') for a in ages for t in times]
 if change=='nan': rows[0]['log_low']='NaN'
 if change=='age': rows[0]['age_h']='99'
 if change=='duplicate': rows[1]=rows[0].copy()
 if change=='bounds': rows[0]['log_low']='1'
 if change=='missing': rows[-1].update(log_low='',log_high='',status='missing')
 path=root/f'bad{i}.csv'
 with path.open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=CSV_FIELDS,lineterminator="\n");w.writeheader();w.writerows(rows)
 try:
  out=root/f'badout{i}';score(path,lock,out)
  assert change=='missing'
  assert json.loads((out/'report.json').read_text())['verdict']=='incomplete_source'
  print(change,'incomplete_source')
 except ValueError as e:
  assert change!='missing';print(change,'rejected:',e)
print('artifacts',root)

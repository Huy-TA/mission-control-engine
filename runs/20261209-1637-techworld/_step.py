import json,sys,time,os
from datetime import datetime
p='runs/20261209-1637-techworld/run.json'; c='runs/20261209-1637-techworld/.step_clock'
d=json.load(open(p,encoding='utf-8')); now=datetime.now().astimezone().isoformat(timespec='seconds')
# usage: _step.py <finish_step|none> <start_step|none> [status] [extra json]
fin,start=sys.argv[1],sys.argv[2]
def S(i): return next(s for s in d['steps'] if s['id']==i)
if os.path.exists(c):
    sid,ep=open(c).read().split(); S(sid)['active_seconds']+=round(time.time()-float(ep)); os.remove(c)
if fin!='none': S(fin)['status']=sys.argv[3] if len(sys.argv)>3 else 'succeeded'; S(fin)['finished_at']=now
if start!='none':
    s=S(start); s['status']='running'; s['started_at']=s['started_at'] or now
    open(c,'w').write("%s %d\n"%(start,int(time.time())))
d['updated_at']=now
if len(sys.argv)>4: d.update(json.loads(sys.argv[4]))
json.dump(d,open(p,'w',encoding='utf-8'),ensure_ascii=False,indent=2)

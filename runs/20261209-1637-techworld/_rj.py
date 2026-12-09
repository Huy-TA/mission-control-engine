import json,sys,time
from datetime import datetime
p='runs/20261209-1637-techworld/run.json'
now=datetime.now().astimezone().isoformat(timespec='seconds')
steps=[("clean","data-quality-cleaning"),("diagnose","kpi-driver-analysis"),("report","analysis-report-html"),("deck","executive-deck-html + executive-deck-pptx")]
d={"run_id":"20261209-1637-techworld","project":"techworld","question":"Refresh theo bản chuẩn 20261207-1543-techworld","trigger":"schedule","mode":"refresh","baseline_run":"20261207-1543-techworld","fire_id":"20261209-163713-techworld","auto_approve":False,"status":"running","created_at":now,"updated_at":now,"steps":[{"id":i,"skill":s,"status":"queued","started_at":None,"finished_at":None,"active_seconds":0} for i,s in steps],"gate":None,"outputs":[],"error":None}
d["steps"][0]["status"]="running"; d["steps"][0]["started_at"]=now
json.dump(d,open(p,'w'),ensure_ascii=False,indent=2)
open('runs/20261209-1637-techworld/.step_clock','w').write("clean %d\n"%int(time.time()))

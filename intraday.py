import json,os,datetime,requests,math
from pathlib import Path
import yfinance as yf
p=Path('docs/data.json'); data=json.loads(p.read_text()); mode=os.getenv('MODE','hourly'); rows=data.get('rows',[]); candidates=Path('docs/candidates.json'); parts=json.loads(candidates.read_text()).get('parts',{}) if candidates.exists() else {}; symbols={r['symbol'] for r in rows if r.get('signal')}; symbols.update(h['symbol'] for h in data.get('history',[])[-30:]);
if mode=='daily' or not symbols: symbols.update(r['symbol'] for part in parts.values() for r in part['rows'])
alerts=data.get('intraday_alerts',{}); snapshots=data.get('intraday',{})
errors=[]; count=0; pumps=[]
for s in sorted(symbols):
 try:
  d=yf.Ticker(s).history(period='1mo',interval='1h',auto_adjust=False); d=d.iloc[:-1]; v=d.Volume; c=d.Close; a=d.iloc[-1]; baseline=v.groupby(d.index.hour).transform(lambda x:x.shift().rolling(10,min_periods=5).mean()); rv=float(v.iloc[-1]/baseline.iloc[-1]); change=float((c.iloc[-1]/c.iloc[-2]-1)*100); stamp=str(d.index[-1]);
  if not (0<=rv<1e6) or not math.isfinite(change) or not math.isfinite(float(a.Close)): continue
  count+=1
  snapshots[s]={'price':float(a.Close),'rvol_hour':rv,'change_hour':change,'timestamp':stamp,'pump':bool(rv>=5 and change>=5 and (datetime.datetime.now(datetime.timezone.utc)-d.index[-1].to_pydatetime()).total_seconds()<10800)}
  if ((rv>=5 and change>=5) or (rv>=3 and -3<=change<=8)) and alerts.get(s)!=stamp and (datetime.datetime.now(datetime.timezone.utc)-d.index[-1].to_pydatetime()).total_seconds()<10800:
   topic=os.getenv('NTFY_TOPIC'); url=os.getenv('APP_URL','').rstrip('/')+'/#'+s
   if topic:
    headers={'Title':'PUMP IN CORSO: verifica' if rv>=5 and change>=5 else 'PRE-PUMP: anomalia oraria'}
    if url.startswith('https://'): headers['Click']=url
    requests.post('https://ntfy.sh/'+topic,data=f'{s}: RVOL orario {rv:.1f}x, variazione {change:.1f}%'.encode(),headers=headers,timeout=15).raise_for_status()
    alerts[s]=stamp
 except Exception as e: errors.append(s+": "+type(e).__name__)
data.update(intraday=snapshots,intraday_alerts=alerts,intraday_status={"updated":datetime.datetime.now(datetime.timezone.utc).isoformat(),"attempted":len(symbols),"success":count,"errors":errors}); p.write_text(json.dumps(data,allow_nan=False))

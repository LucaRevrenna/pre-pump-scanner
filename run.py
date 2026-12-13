import os,json,math,datetime,requests
from pathlib import Path
from engine import scan,DEFAULT
import yfinance as yf
p=Path('docs/data.json'); old=json.loads(p.read_text()) if p.exists() else {}; history=old.get('history',[]); seen={(x['symbol'],x['date']) for x in history}; now=datetime.datetime.now(datetime.timezone.utc).isoformat(); symbols=list(dict.fromkeys(x.strip() for x in (os.getenv('SYMBOLS') or DEFAULT).split(',') if x.strip())); 
mode=os.getenv('MODE','daily'); cp=Path('docs/candidates.json'); candidates=json.loads(cp.read_text()).get('parts',{}) if cp.exists() else {}; ranked=sorted([r for part in candidates.values() for r in part['rows']],key=lambda r:r['rvol'],reverse=True)
if mode=='hourly': symbols=list(dict.fromkeys([r['symbol'] for r in old.get('rows',[]) if r.get('signal')]+[h['symbol'] for h in history[-30:]]))
else: symbols=list(dict.fromkeys([r['symbol'] for r in ranked]+symbols))
rows,errors=scan(symbols); alerts=[]

for r in rows:
 if r['signal'] and r['score']>=65 and (r['symbol'],r['date']) not in seen and (datetime.date.today()-datetime.date.fromisoformat(r['date'])).days<=3:
  h={**r,'proposed':now,'latest':r['price'],'performance':0,'latest_date':r['date'],'stage':'pre-allerta'}; history.append(h); alerts.append((h,'Pre-allerta'))
for h in history:
 
 try:
  d=yf.Ticker(h['symbol']).history(start=h['date'],auto_adjust=False); ref=d[d.index.strftime('%Y-%m-%d')==h['date']]; latest=float(d.Close.iloc[-1]);
  if not math.isfinite(latest) or latest<=0: raise ValueError('Prezzo non valido')
  splits=d.get('Stock Splits'); factor=1
  if splits is not None:
   for s in splits[d.index.strftime('%Y-%m-%d')>h['date']]:
    if s: factor*=float(s)
  # Yahoo usually restates historical prices for splits; original recorded price is adjusted by split factor.
  h['latest']=latest*factor; h['performance']=100*(h['latest']/h['price']-1); h['latest_date']=str(d.index[-1].date()); h['peak']=max(h.get('peak',0),h['performance']); h['trough']=min(h.get('trough',0),h['performance']); h['stale']=False
  stage='rischio' if h['latest']<h['low'] else 'accelerazione' if h['performance']>=20 else 'conferma' if h['latest']>h['entry'] and any(r['symbol']==h['symbol'] and r['rvol']>=3 for r in rows) else 'pre-allerta'
  if stage!=h['stage'] and stage!='pre-allerta': alerts.append((h,stage))
  h['stage']=stage
 except Exception as e: h['stale']=True; errors.append(f"Storico {h['symbol']}: {e}")
def clean(x):
 if isinstance(x,float) and not math.isfinite(x): return None
 if isinstance(x,dict): return {k:clean(v) for k,v in x.items()}
 if isinstance(x,list): return [clean(v) for v in x]
 return x
pending=old.get('pending',[])+[{'symbol':h['symbol'],'date':h['date'],'message':f"{stage}: {h['symbol']} | score {h['score']} | RVOL {h['rvol']:.1f}x"} for h,stage in alerts]; remaining=[]
pending=sorted(pending,key=lambda a:next((r['score'] for r in rows if r['symbol']==a['symbol']),0),reverse=True)
if len(pending)>3:
 pending=[{**pending[0],"message":" | ".join(a["message"] for a in pending[:3])+f" | Altri segnali: {len(pending)-3}"}]
for a in pending:
 try:
  if not os.getenv('NTFY_TOPIC'): remaining.append(a); continue
  url=os.getenv('APP_URL','').rstrip('/')+'/#'+a['symbol']
  headers={'Title':'PRE-PUMP SCANNER'}
  if url.startswith('https://'): headers['Click']=url
  requests.post('https://ntfy.sh/'+os.environ['NTFY_TOPIC'],data=a['message'].encode(),headers=headers,timeout=15).raise_for_status()
 except Exception as e: remaining.append(a); errors.append('Notifica: '+type(e).__name__)
p.write_text(json.dumps(clean({**old,'updated':now,'deep_status':{'updated':now,'attempted':len(symbols),'success':len(rows),'errors':len(errors)},'rows':list({r['symbol']:r for r in old.get('rows',[])+rows}.values()) if mode=='hourly' else rows,'coverage':len({s for x in candidates.values() for s in x.get('covered_symbols',[])}) if all('covered_symbols' in x for x in candidates.values()) else None,'history':history,'excluded':[e for e in errors if ': ESCLUSO:' in e],'errors':[e for e in errors if ': ESCLUSO:' not in e],'pending':remaining}),allow_nan=False))

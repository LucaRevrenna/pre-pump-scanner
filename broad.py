import json, os, datetime, time
from pathlib import Path
import yfinance as yf
from engine import features, DEFAULT
p=Path('docs/candidates.json'); u=Path('docs/universe.json'); symbols=json.loads(u.read_text())['symbols'] if u.exists() else DEFAULT.split(', ')
rows=[]; errors=[]; count=0; covered=[]
# Rotating daily shards to avoid a single huge download.
shard=int(os.getenv('SHARD','0')); total=int(os.getenv('SHARDS','4')); symbols=sorted(set(symbols))[shard::total]
for i in range(0,len(symbols),60):
    batch=symbols[i:i+60]
    try:
        d=yf.download(batch,period='3mo',auto_adjust=False,group_by='ticker',threads=4,progress=False,timeout=15)
        for s in batch:
            try:
                f=features(d[s].dropna(subset=['Close','Volume'])); a=f.iloc[-1]; count+=1; covered.append(s)
                if a.rvol>=1.5 and -10<=a.change<=15 and -30<=a.week<=30 and a.turnover>=100000: rows.append({'symbol':s,'rvol':float(a.rvol)})
            except Exception: pass
    except Exception as e: errors.append(str(e))
    time.sleep(1)
old=json.loads(p.read_text()) if p.exists() else {}; parts=old.get('parts',{}); parts[str(shard)]={'rows':rows,'count':count,'covered_symbols':covered,'attempted':len(symbols),'updated':datetime.datetime.now(datetime.timezone.utc).isoformat(),'errors':errors}; p.write_text(json.dumps({'parts':parts}))

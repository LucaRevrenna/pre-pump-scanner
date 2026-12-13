import pandas as pd
import numpy as np
import yfinance as yf
import requests, os, json
from pathlib import Path
DEFAULT='FAMI, GME, AMC, KOSS, SNDL, BBAI, LUNR, OPEN, PLUG, BNGO, GNS, MULN, TTOO, ATER, NIO, 4DS.AX, DUG.AX, PLS.AX, 9984.T, 700.HK, 9866.HK, 1211.HK, 1COV.DE, VNA.DE, NEL.OL, ITM.L, CWR.L, AFC.L, EOSE, QS, RGTI, QBTS, IONQ, SLS, ATOS, SAVA, ABCL, HUT, BITF, HIVE, HIVE.V, NUMI.TO, ACB.TO, TLRY, TIS.MI, GIG.MI, CY4.MI, SFT.MI, ALHGR.PA, ALNOV.PA, ALATA.PA'
def features(d):
 c=d.Close; v=d.Volume; r=c.pct_change(); obv=(np.sign(c.diff())*v).fillna(0).cumsum(); delta=c.diff(); up=delta.clip(lower=0).rolling(14).mean(); dn=-delta.clip(upper=0).rolling(14).mean()
 return pd.DataFrame({'price':c,'rvol':v/v.shift().rolling(20).mean(),'change':r*100,'week':c.pct_change(5)*100,'turnover':c*v,'obv':obv.diff(5),'rsi':100-100/(1+up/dn.replace(0,np.nan)),'compression':(c.rolling(10).std()/c.rolling(20).std()),'entry':d.High.shift().rolling(10).max(),'low':d.Low.shift().rolling(5).min()})
def mask(f,rv=3,change=12):
 return (f.rvol>=rv)&(f.change.between(-5,change))&(f.week.between(-20,25))&(f.turnover>=100000)&(f.price>0)
def analyze(symbol,rv=3,change=12):
 ticker=yf.Ticker(symbol)
 try: info=ticker.get_info() or {}
 except Exception: info={}
 name=info.get('longName') or info.get('shortName') or symbol
 import re
 kind=str(info.get('quoteType') or '').upper()
 if (kind and kind!='EQUITY') or re.search(r'\b(acquisition corp|acquisition company|blank check|warrant[s]?|preferred|rights|units)\b',name,re.I) or info.get('industry')=='Shell Companies': raise ValueError('ESCLUSO: strumento non pertinente')
 d=ticker.history(period='5y',auto_adjust=False,actions=True)
 if len(d) and str(d.index[-1].date())==str(pd.Timestamp.now(tz=d.index.tz).date()): d=d.iloc[:-1]
 if len(d)<40: raise ValueError('Storico insufficiente')
 # remove windows around splits; raw prices used for actual levels
 f=features(d); split=d.get('Stock Splits',pd.Series(0,index=d.index)).ne(0); bad=split.rolling(21,min_periods=1).max().astype(bool); m=mask(f,rv,change)&~bad
 a=f.iloc[-1]; score=min(25, max(0,a.rvol)*4)+ (20 if -2<=a.change<=8 else 0)+(20 if a.obv>0 else 0)+(20 if a.compression<.8 else 0)+(15 if 40<=a.rsi<=70 else 0)
 samples=[]; last=-100; timing={str(t):[] for t in [10,20,50,100,500,1000]}
 for i in range(21,len(d)-90):
  if not m.iloc[i] or i-last<90 or split.iloc[i+1:i+91].any(): continue
  last=i; base=d.Open.iloc[i+1]; future=d.High.iloc[i+1:i+91]/base-1
  if base<=0: continue
  
  for t in timing:
   ix=np.flatnonzero(future.values>=int(t)/100)
   if len(ix): timing[t].append(int(ix[0]+1))
  hits=np.flatnonzero(future.values>=.5); samples.append((float(future.max()),int(hits[0]+1) if len(hits) else None))
 n=len(samples); probs={str(t):round(100*sum(x[0]>=t/100 for x in samples)/n,1) if n>=30 else None for t in [20,50,100,500,1000]}; times=[x[1] for x in samples if x[1] is not None]
 return dict(classification_verified=kind=="EQUITY" and name!=symbol,name=name,currency=info.get("currency"),exchange=info.get("exchange"),horizon=90,timing={t:float(np.median(v)) if n>=30 and len(v)>=10 else None for t,v in timing.items()},onset_range=[float(x) for x in np.percentile(timing["10"],[25,75])] if n>=30 and len(timing["10"])>=10 else None,symbol=symbol,date=str(d.index[-1].date()),price=float(a.price),rvol=float(a.rvol),change=float(a.change),score=round(score),signal=bool(m.iloc[-1]),entry=float(a.entry),low=float(a.low),n=n,prob=probs,days=float(np.median(times)) if n>=30 and len(times)>=10 else None,obv=bool(a.obv>0),compression=float(a.compression),rsi=float(a.rsi))
def scan(symbols,rv=3,change=12):
 rows=[]; errors=[]
 for s in symbols:
  try: rows.append(analyze(s,rv,change))
  except Exception as e: errors.append(f'{s}: {e}')
 return sorted(rows,key=lambda x:(x['signal'],x['score']),reverse=True),errors

import requests, json, os
from pathlib import Path
from engine import DEFAULT

def refresh():
    p=Path('docs/universe.json'); old=json.loads(p.read_text()) if p.exists() else {}
    symbols=set(old.get('symbols',DEFAULT.split(', '))); errors=[]
    # Official US exchange directories, exclude funds and test issues.
    for name in ['nasdaqlisted','otherlisted']:
        try:
            r=requests.get(f'https://www.nasdaqtrader.com/dynamic/SymDir/{name}.txt',timeout=40); r.raise_for_status()
            import csv,io
            for row in csv.DictReader(io.StringIO(r.text),delimiter='|'):
                s=row.get('Symbol') or row.get('ACT Symbol') or ''
                if s and s.isascii() and s.replace('.','').replace('-','').isalnum() and row.get('ETF')=='N' and row.get('Test Issue')=='N': symbols.add(s.replace('.','-'))
        except Exception as e: errors.append(str(e))
    # Yahoo screener pagination: international small and micro caps, best effort.
    import yfinance as yf
    for region in ['ca','gb','de','fr','it','no','se','au','jp','hk','nl','ch','es']:
        try:
            q=yf.EquityQuery('and',[yf.EquityQuery('eq',['region',region]),yf.EquityQuery('lt',['intradaymarketcap',300000000]),yf.EquityQuery('gt',['intradaymarketcap',1000000])])
            for offset in range(0,2000,250):
                result=yf.screen(q,offset=offset,size=250,sortField='intradaymarketcap',sortAsc=True)
                quotes=result.get('quotes',[]); symbols.update(x['symbol'] for x in quotes if x.get('symbol'))
                if len(quotes)<250: break
        except Exception as e: errors.append(region+': '+str(e))
    symbols.update(x.strip() for x in os.getenv('SYMBOLS','').split(',') if x.strip())
    out={'symbols':sorted(symbols),'errors':errors}; p.write_text(json.dumps(out)); return out
if __name__=='__main__': refresh()

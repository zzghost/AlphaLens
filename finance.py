"""Public economic releases, issuer reports and point-in-time event context."""
import csv
import datetime as dt
import html
import io
import json
import math
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from functools import lru_cache
from urllib.request import Request, urlopen

from desk import NY

FED = 'https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm'
BEA = 'https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics'
BLS = 'https://www.bls.gov/schedule/news_release/bls.ics'
SEC = 'https://www.sec.gov/edgar/search/'
AV = 'https://www.alphavantage.co/documentation/#earnings-calendar'
TAGS = {
    'revenue': ['RevenueFromContractWithCustomerExcludingAssessedTax','Revenues',
                'RevenueFromContractWithCustomerIncludingAssessedTax','SalesRevenueNet'],
    'profit':['NetIncomeLoss'],
    'gross':['GrossProfit'],
    'eps':['EarningsPerShareDiluted']}
YAHOO = dict(revenue='quarterlyTotalRevenue', profit='quarterlyNetIncome',
             gross='quarterlyGrossProfit', eps='quarterlyDilutedEPS')
SEC_LOCK = threading.Lock()


def ical(blob, source):
    data = re.sub(r'\r?\n[ \t]','',blob.decode('utf-8-sig'))
    for block in data.split('BEGIN:VEVENT')[1:]:
        block = block.partition('END:VEVENT')[0]
        title = re.search(r'(?m)^SUMMARY[^:]*:(.+)',block)
        date = re.search(r'(?m)^DTSTART[^:]*:(\d{8}T\d{6}Z?)',block)
        if not title or not date or 'STATUS:CANCELLED' in block:
            continue
        stamp = date[1]
        local = dt.datetime.strptime(stamp.rstrip('Z'),'%Y%m%dT%H%M%S')
        if stamp.endswith('Z'):
            local = local.replace(tzinfo=dt.timezone.utc).astimezone(NY)
        name = title[1].strip().replace(r'\,',',')
        if source=='BLS' and not re.search('consumer price index|employment situation|producer price index',name,re.I):
            continue
        yield [local.strftime('%Y-%m-%d %H:%M'),source,name,BLS if source=='BLS' else BEA]


def fomc(blob):
    sections = re.split(r'(20\d\d) FOMC Meetings',blob.decode('utf-8-sig'))
    for year,body in zip(sections[1::2],sections[2::2]):
        for m,d in re.findall(r'fomc-meeting__month[^>]*>\s*<strong>([^<]+)</strong>.*?fomc-meeting__date[^>]*>([^<]+)',body,re.S):
            nums=re.findall(r'\d+',d)
            if not nums or 'cancel' in d.lower():
                continue
            month = re.split(r'[/\-]',m)[-1].strip()[:3]
            try:
                date=dt.datetime.strptime(f'{year} {month} {nums[-1]}','%Y %b %d')
            except ValueError:
                continue
            yield [date.date().isoformat(),'Fed','FOMC 会议末日 · 计划日期，可能调整',FED]


def earnings(blob,symbols):
    for row in csv.DictReader(io.StringIO(blob.decode('utf-8-sig'))):
        if row['symbol'].replace('.','-') in symbols:
            yield [dt.date.fromisoformat(row['reportDate']).isoformat(),'财报预估',
                   row['symbol']+' · 财期截至 '+row['fiscalDateEnding']+' · 待公司确认',AV]


def calendar(symbols, fetch):
    today=dt.datetime.now(NY).date()
    until=today+dt.timedelta(days=90)
    sources={'Fed':(FED,fomc),'BEA':(BEA,lambda b:ical(b,'BEA')),
             'BLS':(BLS,lambda b:ical(b,'BLS'))}
    if any('_' not in s for s in symbols):
        sources['财报预估']=('https://www.alphavantage.co/query?function=EARNINGS_CALENDAR&horizon=3month&apikey=demo',lambda b:earnings(b,symbols))
    def load(key):
        uri,parse = sources[key]
        try:
            events=[e for e in parse(fetch(uri,21600)) if str(today)<=e[0][:10]<=str(until)]
            return events, None if events else key+' · 窗口内未取得数据'
        except Exception as e:
            return [],key+' · 暂不可用 '+str(getattr(e,'code',''))
    with ThreadPoolExecutor(4) as pool:
        result=list(pool.map(load,sources))
    return dict(events=sorted(e for group,_ in result for e in group),
                warnings=[w for _,w in result if w],symbols=symbols,asof=str(today))


def companyfacts(data):
    """Keep standalone USD fiscal quarters and full years, never YTD as Q4."""
    values={}
    for metric,tags in TAGS.items():
        for tag in tags:
            unit='USD/shares' if metric=='eps' else 'USD'
            for point in data['facts']['us-gaap'].get(tag,{}).get('units',{}).get(unit,[]):
                form=point.get('form','').split('/')[0]
                if form not in ('10-Q','10-K') or not point.get('start'):
                    continue
                length=(dt.date.fromisoformat(point['end'])-dt.date.fromisoformat(point['start'])).days
                period='3M' if 75<=length<=105 else 'FY' if 345<=length<=380 and form=='10-K' else None
                if not period or not math.isfinite(point['val']):
                    continue
                row=values.setdefault((period,point['end']),{})
                if metric not in row or row[metric]['filed']<point['filed']:
                    row[metric]=dict(value=point['val'],filed=point['filed'],tag=tag,accession=point.get('accn',''))
    return package(data.get('entityName',''),values,'SEC Companyfacts',SEC)


def package(entity,values,source,uri):
    rows=[]
    for kind in ('3M','FY'):
        selected=sorted((key for key in values if key[0]==kind),reverse=True)[:5]
        for k in selected:
            facts=values[k]
            row=dict(period=kind,end=k[1],details=facts)
            row.update({m:f['value'] for m,f in facts.items()})
            if row.get('revenue') and 'gross' in row:
                row['margin']=row['gross']/row['revenue']*100
            rows.append(row)
    if not rows:
        raise ValueError('没有可比较的美元 US GAAP 期间数据')
    return dict(entity=entity,source=source,url=uri,rows=rows)


@lru_cache(maxsize=10)
def sec_json(uri,day):
    agent=os.environ.get('ALPHALENS_SEC_USER_AGENT','AlphaLens/0.5 https://github.com/zzghost/AlphaLens')
    with SEC_LOCK:
        time.sleep(.2)
        with urlopen(Request(uri,headers={'User-Agent':agent}),timeout=12) as res:
            return json.loads(res.read(32000000))


def financials(s, fetch):
    if '_' in s:
        raise ValueError('加密现货没有上市公司财务报表')
    today=dt.datetime.now(NY).date()
    try:
        tickers=sec_json('https://www.sec.gov/files/company_tickers.json',today)
        cik=next(int(x['cik_str']) for x in tickers.values() if x['ticker']==s)
        uri=f'https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json'
        out=companyfacts(sec_json(uri,today))
        out.update(url=uri,cik=cik)
        return out
    except Exception as e:
        reason='SEC 未取得数据 '+str(getattr(e,'code',''))+' · 使用 Yahoo 季度数据，未经 SEC 复核'
    end=int(time.time()//86400+1)*86400
    uri=f'https://query1.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/{s}?symbol={s}&type={",".join(YAHOO.values())}&period1={end-3*365*86400}&period2={end}'
    values={}
    try:
        for result in json.loads(fetch(uri,21600))['timeseries']['result']:
            for metric,tag in YAHOO.items():
                for item in result.get(tag,[]):
                    if item.get('currencyCode')=='USD' and item.get('periodType')=='3M':
                        value=item['reportedValue']['raw']
                        if math.isfinite(value):
                            values.setdefault(('3M',item['asOfDate']),{})[metric]=dict(value=value,tag=tag)
        out=package(s,values,'Yahoo Finance',f'https://finance.yahoo.com/quote/{s}/financials/')
    except Exception as e:
        raise ValueError('SEC 和备用源均未取得可用报表，请导入 Companyfacts JSON 或财报正文') from e
    out['warning']=reason
    return out


def movement(s, market, news):
    rows,provider=market(s,'live','1d')
    if len(rows)<21:
        raise ValueError('至少需要 21 根日线')
    a,b=rows[-2:]
    crypto='_' in s
    ref=('ETH_USDT' if s=='BTC_USDT' else 'BTC_USDT') if crypto else ('QQQ' if s=='SPY' else 'SPY')
    change=100*(b[4]/a[4]-1)
    avg=sum(r[5] for r in rows[-21:-1])/20
    def end(t):
        if crypto:
            return t+86400
        return dt.datetime.fromtimestamp(t,NY).replace(hour=16,minute=0,second=0).timestamp()
    close1,close2=end(a[0]),end(b[0])
    v=dict(symbol=s,source=provider,change=change,volume=b[5]/avg if avg else None,
           start=close1,end=close2,ref=ref,events=[],warnings=[])
    try:
        base,src=market(ref,'live','1d')
        prices={r[0]:r[4] for r in base}
        v['reference']=100*(prices[b[0]]/prices[a[0]]-1)
        v.update(spread=change-v['reference'],benchmark_source=src)
    except Exception:
        v['warnings'].append('基准不可用或时间不一致，无法比较')
    try:
        for row in news(s):
            try:
                t=parsedate_to_datetime(row[2]).timestamp()
            except (ValueError,TypeError,OverflowError):
                continue
            if close1<t<=close2:
                v['events'].append(row)
    except Exception:
        v['warnings'].append('新闻源不可用')
    return v


def latest_document(symbol):
    day=dt.datetime.now(NY).date()
    try:
        symbols=sec_json('https://www.sec.gov/files/company_tickers.json',day)
        cik=next(int(x['cik_str']) for x in symbols.values() if x['ticker']==symbol)
        submissions=sec_json(f'https://data.sec.gov/submissions/CIK{cik:010d}.json',day)
        items=submissions['filings']['recent']
        idx=next(i for i,form in enumerate(items['form']) if form in ('10-Q','10-K'))
        acc=items['accessionNumber'][idx].replace('-','')
        name=items['primaryDocument'][idx]
        if not acc.isdigit() or not re.fullmatch(r'[A-Za-z0-9_.-]+\.html?',name):
            raise ValueError('文件名无效')
        uri=f'https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{name}'
        agent=os.environ.get('ALPHALENS_SEC_USER_AGENT','AlphaLens/0.5 https://github.com/zzghost/AlphaLens')
        with SEC_LOCK:
            time.sleep(.2)
            with urlopen(Request(uri,headers={'User-Agent':agent}),timeout=18) as res:
                body=res.read(30000001)
    except Exception as e:
        raise ValueError('未取得 SEC 正文 '+str(getattr(e,'code',''))+'，可手动导入 10-K 或 10-Q HTML') from e
    if len(body)>30000000:
        raise ValueError('文件过大，建议分章节导入')
    date=items['filingDate'][idx]
    return f"{symbol} {items['form'][idx]} {date}",body.decode('utf-8','replace'),uri,date


def fact_text(result):
    names=dict(revenue='Revenue 营收',profit='Net income 净利润',gross='Gross profit 毛利',eps='Diluted EPS 稀释每股收益')
    return '\n'.join(result['entity']+' '+row['end']+' '+row['period']+' '+
                     ' '.join(f"{names[k]} {f['value']} {'USD/share' if k=='eps' else 'USD'} {f['tag']}" for k,f in row['details'].items())
                     for row in result['rows'])

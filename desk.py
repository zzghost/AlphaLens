"""Index membership, headline tagging and local report archive."""
import csv
import datetime as dt
import io
import json
import re
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'desk.db'
NY = ZoneInfo('America/New_York')
LOCK = threading.Lock()
URL = 'https://yfiua.github.io/index-constituents/constituents-{}.csv'


def members(name, fetch):
    if name not in ('nasdaq100', 'sp500'):
        raise ValueError('未知指数')
    raw = fetch(URL.format(name), 86400).decode('utf-8-sig')
    symbols = [r['Symbol'].strip().upper().replace('.', '-') for r in csv.DictReader(io.StringIO(raw))]
    size = 100 if name == 'nasdaq100' else 500
    if (not size-3 <= len(symbols) <= size+10 or len(set(symbols)) != len(symbols)
            or not all(re.fullmatch('[A-Z0-9-]{1,12}', s) for s in symbols)):
        raise ValueError('成分表数量或格式异常，已停止扫描')
    return symbols


def classify(title):
    title = title.split(' - ')[0].lower()
    categories = [
        ('安全与监管', r'\b(hack\w*|breach|lawsuit|sec|regulat\w*|exploit|fraud)\b'),
        ('业绩', r'\b(earnings|guidance|eps|revenue|profit|quarterly)\b'),
        ('宏观', r'\b(inflation|fed|cpi|rates?|payrolls?)\b'),
        ('公司行动', r'\b(merger|acquir\w*|acquisition|dividend|buyback|split)\b'),
        ('评级', r'\b(downgrade\w*|upgrade\w*|price target|rating)\b')]
    category = next((key for key,pat in categories if re.search(pat,title)), '市场')
    up = re.search(r'\b(surge\w*|rise\w*|rally|rallies|beats?|gains?|upgrade\w*)\b',title)
    down = re.search(r'\b(plunge\w*|decline\w*|drops?|falls?|misses|downgrade\w*|loss\w*)\b',title)
    tone = '混合' if up and down else '偏正面' if up else '偏负面' if down else '未判定'
    return [category, tone, '优先核实' if category in ('安全与监管','业绩','宏观') else '一般']


def db_call(sql, params=()):
    with closing(sqlite3.connect(DB,timeout=10)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY, created REAL, kind TEXT, label TEXT, body TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS feedback(record INTEGER PRIMARY KEY, rating TEXT)')
        return db.execute(sql,params).fetchall()


def setting(key, default):
    v = db_call('SELECT value FROM settings WHERE key=?',(key,))
    return json.loads(v[0][0]) if v else default


def configure(key, value):
    db_call('INSERT OR REPLACE INTO settings VALUES(?,?)',(key,json.dumps(value)))


def save(kind, label, body):
    db_call('INSERT INTO records(created,kind,label,body) VALUES(?,?,?,?)',
            (time.time(),kind,label,json.dumps(body,ensure_ascii=False,allow_nan=False)))


def archive(record=None):
    if record:
        rows = db_call('SELECT body FROM records WHERE id=?',(int(record),))
        if not rows:
            raise ValueError('记录不存在')
        return json.loads(rows[0][0])
    return db_call('SELECT id,created,kind,label,rating FROM records LEFT JOIN feedback ON id=record ORDER BY id DESC LIMIT 100')


def feedback(record, rating):
    if rating not in ('有帮助','待核实','有错误','未评价'):
        raise ValueError('未知评价')
    if not db_call("SELECT id FROM records WHERE kind='research' AND id=?",(record,)):
        raise ValueError('未知研究记录')
    db_call('INSERT OR REPLACE INTO feedback VALUES(?,?)',(record,rating))


def metrics():
    rows = db_call("SELECT body,rating FROM records LEFT JOIN feedback ON id=record WHERE kind='research' ORDER BY id DESC LIMIT 100")
    failed = calls = reviewed = useful = fallback = 0
    for raw, rating in rows:
        result = json.loads(raw)['result']
        reviewed += rating in ('有帮助','待核实','有错误')
        useful += rating == '有帮助'
        fallback += any(t[0]=='planner' for t in result['trace'])
        for name,status,_ in result['trace']:
            if name in ('technical','benchmark','news','backtest'):
                calls += 1
                failed += status.startswith('失败')
    return dict(runs=len(rows),failed=failed,calls=calls,reviewed=reviewed,useful=useful,fallback=fallback)


def briefing(scan, news, defaults, scheduled=False):
    with LOCK:
        now = dt.datetime.now(NY)
        if scheduled and not due(now):
            return
        pool = setting('pool', defaults)
        rows = scan(pool,'live','1d')
        ok = [x for x in rows if 'error' not in x]
        for x in ok:
            stamp = x.pop('bars')[-1][0]
            x['date'] = dt.datetime.fromtimestamp(stamp,NY if '_' not in x['symbol'] else dt.timezone.utc).date().isoformat()
            x['old'] = now.timestamp()-stamp > (48 if '_' in x['symbol'] else 96)*3600
        def headlines(x):
            try:
                return news(x['symbol'])[:3]
            except Exception:
                return None
        leaders = [x for x in ok if not x['old']][:5]
        with ThreadPoolExecutor(3) as workers:
            for x,items in zip(leaders,workers.map(headlines,leaders)):
                x['news'] = items
        body = dict(type='brief',created=now.isoformat(),scheduled=scheduled,rows=rows)
        save('brief',now.strftime('%Y-%m-%d %H:%M ET')+(' 自动' if scheduled else ' 手动'),body)
        if scheduled:
            configure('last',now.date().isoformat())
        return body


def due(now):
    return (now.weekday()<5 and 510 <= now.hour*60+now.minute < 570
            and setting('enabled',True) and setting('last','')!=now.date().isoformat())


def scheduler(scan,news,defaults):
    while True:
        try:
            if due(dt.datetime.now(NY)):
                briefing(scan,news,defaults,True)
        except Exception as exc:
            print('Briefing failed:',type(exc).__name__,flush=True)
        time.sleep(60)

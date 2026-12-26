import datetime as dt
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import finance
import library


class FinanceTests(unittest.TestCase):
    def test_periods(self):
        def row(start,form,v,date):
            return dict(start=start,end='2025-12-31',form=form,val=v,filed=date)
        series=[row('2025-01-01','10-K',500,'2026-01-20'),
                row('2025-07-01','10-Q',320,'2026-02-20'),
                row('2025-10-01','10-K',155,'2026-01-20'),
                row('2025-10-01','10-K/A',158,'2026-02-20')]
        v=finance.companyfacts(dict(entityName='Example',facts={'us-gaap':{'Revenues':{'units':{'USD':series}}}}))
        self.assertEqual([(r['period'],r['revenue']) for r in v['rows']],[('3M',158),('FY',500)])
        self.assertIn('158 USD',finance.fact_text(v))

    def test_ics(self):
        t=b'BEGIN:VEVENT\r\nSUMMARY:GDP\\, sec\r\n ond\r\nDTSTART:20270128T133000Z\r\nEND:VEVENT'
        row=next(finance.ical(t,'BEA'))
        self.assertEqual(row[:3],['2027-01-28 08:30','BEA','GDP, second'])

    def test_calendar(self):
        rows=list(finance.earnings(b'symbol,reportDate,fiscalDateEnding\nABC,2027-01-01,2026-12-01',['ABC']))
        self.assertEqual(rows[0][1],'财报预估')

    def test_time_window(self):
        t=1798156800
        bars=[[t-i*86400,1,2,1,1,2] for i in reversed(range(21))]
        def events(s):
            from email.utils import formatdate
            return [['test','',formatdate(d)] for d in (t,t+1,t+86400,t+86401)]
        v=finance.movement('ETH_USDT',lambda *_:(bars,'test'),events)
        self.assertEqual(len(v['events']),2)
        self.assertEqual(v['spread'],0)

    def test_db(self):
        with tempfile.TemporaryDirectory() as d,patch.object(library,'DB',Path(d)/'test.db'):
            raw='<script>secret</script><div>Revenue and operating profit for this quarter improved.</div>'
            body=library.strip_markup(raw)
            key=library.store('ABC','example',body)
            self.assertNotIn('secret',body)
            self.assertEqual(library.retrieve('DEF','营收'),[])
            self.assertEqual(library.retrieve('ABC','营收')[0]['seq'],1)
            self.assertEqual(library.answer('ABC','营收',key,lambda _: 'ok')['answer'],'ok')
            self.assertEqual(library.answer('ABC','zzz',key,lambda _: 'bad')['answer'],'')
            library.store('ABC','example','quarterly gross margin is unchanged from last year.')
            self.assertEqual(library.retrieve('ABC','营收'),[])

    def test_whole_text(self):
        with tempfile.TemporaryDirectory() as d,patch.object(library,'DB',Path(d)/'test.db'):
            key=library.store('XYZ','News','Test body. '*1000)
            prompts=[]
            def model(q):
                prompts.append(q)
                return 'OK'
            self.assertEqual(library.digest('XYZ',key,model)['count'],3)
            self.assertEqual(len(prompts),4)

import datetime as dt
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import desk
import app


class DeskTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db=patch.object(desk,'DB',Path(tmp.name)/'test.db')
        db.start()
        self.addCleanup(db.stop)

    def test_symbols(self):
        body='Symbol,Name\nBRK.B,Example\n'+''.join(f'T{i},A\n' for i in range(100))
        self.assertEqual(desk.members('nasdaq100',lambda *_:body.encode())[0],'BRK-B')
        with self.assertRaises(ValueError):
            desk.members('sp500',lambda *_:body.encode())

    def test_due(self):
        monday=dt.datetime(2026,12,28,8,30,tzinfo=desk.NY)
        self.assertTrue(desk.due(monday))
        self.assertFalse(desk.due(monday-dt.timedelta(minutes=1)))
        self.assertFalse(desk.due(monday+dt.timedelta(hours=1)))
        self.assertFalse(desk.due(monday-dt.timedelta(days=1)))
        desk.configure('last','2026-12-28')
        self.assertFalse(desk.due(monday))
        desk.configure('enabled',False)
        self.assertFalse(desk.due(monday+dt.timedelta(days=1)))

    def test_news_flags(self):
        self.assertEqual(desk.classify('ABC gains then falls on earnings'),['业绩','混合','优先核实'])
        self.assertEqual(desk.classify('Quiet session - SEC')[0],'市场')

    def test_partial_report(self):
        def scan(pool,*args):
            return app.scan(pool,'demo','1d')+[dict(symbol='ERR',error='offline')]
        v=desk.briefing(scan,lambda _:1/0,['SPY'])
        self.assertIsNone(v['rows'][0]['news'])
        self.assertTrue('error' in v['rows'][1])
        self.assertEqual(desk.archive(desk.archive()[0][0]),v)

    def test_feedback(self):
        desk.save('research','Test',dict(result=dict(trace=[['news','失败 · offline',100],['planner','fallback',0]])))
        rid=desk.archive()[0][0]
        desk.feedback(rid,'待核实')
        desk.feedback(rid,'有帮助')
        self.assertEqual(desk.metrics(),dict(runs=1,calls=1,failed=1,fallback=1,reviewed=1,useful=1))
        with self.assertRaises(ValueError):
            desk.feedback(rid,'invalid')

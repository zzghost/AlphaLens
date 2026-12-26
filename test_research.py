import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import app
import research as r


class ResearchTests(unittest.TestCase):
    def test_no_lookahead_and_cost(self):
        rows = [[i,100,100,100,100,1] for i in range(61)]
        rows += [[61,200,210,100,100,1], [62,220,220,220,220,1]]
        observed = []
        def signal(b):
            observed.append(b[-1][0])
            return {'score': 70 if b[-1][0]==60 else 40}
        v = r.simulate(rows,signal,bps=100)
        self.assertEqual(observed,[60,61])
        self.assertEqual([x[2] for x in v['fills']],[200,220])
        self.assertAlmostEqual(v['net'],100*(1.1*.99/1.01-1))
        self.assertAlmostEqual(v['drawdown'],100*(1-.5/1.01))
        self.assertFalse(v['position'])

    def test_idle(self):
        v = r.simulate([[i,1,1,1,1,0] for i in range(62)],app.analyze)
        self.assertEqual(v['net'],0)
        self.assertEqual(v['fills'],[])

    def test_invalid(self):
        for kw in [dict(entry=30),dict(bps=-1),dict(exit_at=105)]:
            with self.assertRaises(ValueError):
                r.simulate([[i,1,1,1,1,0] for i in range(65)],app.analyze,**kw)

    def test_history(self):
        rows = [[i,1,1,1,1,1] for i in range(3)]
        with tempfile.TemporaryDirectory() as d, patch.object(r,'DB',Path(d)/'x.db'):
            r.history('X','1d','DEMO',rows)
            self.assertFalse(r.DB.exists())
            r.history('X','1d','A',rows)
            self.assertEqual(len(r.history('X','1d','A',rows[1:])),3)
            self.assertEqual(len(r.history('X','1d','B',rows[1:])),2)
            self.assertEqual(len(r.history('X','1d','A',rows[:1])),1)

    def test_tool_failure(self):
        v = r.investigate('',dict(news=lambda:1/0,prices=lambda:4))
        self.assertEqual(v['evidence'],{'prices':4})
        self.assertIn('失败',v['trace'][0][1])

    def test_unsafe_action_falls_back(self):
        v = r.investigate('',dict(a=lambda:1,b=lambda:2),lambda *_:'{"tool":"shell"}')
        self.assertEqual(v['evidence'],{'a':1,'b':2})
        self.assertEqual(v['trace'][1][0],'planner')

    def test_planner_selects_and_stops(self):
        responses=iter(['{"tool":"c"}','{"tool":"done"}','ok'])
        v=r.investigate('',dict(a=lambda:1,b=lambda:2,c=lambda:3),lambda *_:next(responses))
        self.assertEqual(v['evidence'],{'a':1,'c':3})
        self.assertEqual(v['note'],'ok')

    def test_offline_report(self):
        b=app.bars('SPY','demo','1d')
        q=dict(mode='demo',entry=70,exit=40,bps=10,source='DEMO',asof=b[-1][0])
        with patch('app.fetch',side_effect=AssertionError):
            v=app.report(q,'SPY','1d')
        self.assertEqual(set(v['evidence']),{'technical','benchmark','backtest'})
        with self.assertRaises(ValueError):
            app.report(dict(q,asof=0),'SPY','1d')

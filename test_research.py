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

    def test_stop_waits_for_open(self):
        rows=[[i,100,100,100,100,10] for i in range(65)]
        rows[61]=[61,100,102,80,90,10]
        rows[62]=[62,73,79,70,71,10]
        v=r.simulate(rows,lambda b:dict(score=90),stop=5,bps=0)
        self.assertEqual(v['fills'][1][2],73)
        self.assertEqual(v['fills'][1][-1],'stop')
        self.assertEqual(v['trades'],1)
        self.assertEqual(v['win_rate'],0)
        self.assertIsNone(v['payoff'])

    def test_profit_and_loss(self):
        rows=[[i,100,110,90,100,10] for i in range(65)]
        rows[61][4]=110
        rows[62][1]=110
        rows[63][4]=90
        rows[64][1]=95
        v=r.simulate(rows,lambda b:dict(score=90),stop=5,take=5,bps=0)
        self.assertEqual(v['fills'][1][-1],'take')
        self.assertEqual(v['win_rate'],50)
        self.assertAlmostEqual(v['payoff'],2)

    def test_holdout_isolation(self):
        rows=app.bars('AMD','demo','1d')
        a=r.validate(rows,app.analyze)
        for row in rows[-20:]:
            row[4]*=1.2
        b=r.validate(rows,app.analyze)
        self.assertEqual(a['validation'],b['validation'])
        self.assertLess(a['validation']['train_end'],a['curve'][0][0])
        self.assertEqual(len(a['curve']),27)

    def test_empty_returns(self):
        rows=[[i,10,10,10,10,0] for i in range(90)]
        v=r.simulate(rows,app.analyze)
        self.assertIsNone(v['sharpe'])
        self.assertIsNone(v['win_rate'])
        with self.assertRaises(ValueError):
            r.validate(rows,app.analyze)

    def test_explicit_topic_bounds_fallback(self):
        tools=dict(technical=lambda:1,benchmark=lambda:2,backtest=lambda:3,news=lambda:4)
        v=r.investigate('仅比较相对基准差值',tools,lambda *_:'{"tool":"backtest"}')
        self.assertEqual(set(v['evidence']),{'technical','benchmark'})

    def test_zero_fills_skip_interpretation(self):
        v=r.investigate('回测',dict(backtest=lambda:dict(fills=0)),lambda *_:'unexpected')
        self.assertIn('空仓',v['note'])
        self.assertEqual(v['trace'][-1][0],'sample_check')

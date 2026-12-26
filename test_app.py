import unittest
from unittest.mock import patch
import app


class TestDesk(unittest.TestCase):
    def test_flat(self):
        r = app.analyze([[i,5,5,5,5,0] for i in range(80)])
        self.assertEqual(r['rsi'],50)
        self.assertEqual(r['signals'],[])

    def test_short(self):
        with self.assertRaises(ValueError):
            app.analyze([])

    def test_breakout(self):
        b = [[i,i,i,i,i,10] for i in range(1,82)]
        b[-1][-1] = 20
        a = app.analyze(b)
        self.assertEqual(a['vol'],2)
        self.assertTrue({'breakout','trend','volume'} <= set(a['signals']))
        self.assertEqual(a['rsi'],100)

    def test_gate(self):
        with patch('app.fetch',return_value=b'[["1","90","9","11","7","8","10","true"]]'):
            self.assertEqual(app.bars('BTC_USDT','live','1h'),[[1,8,11,7,9,10]])

    def test_demo(self):
        with patch('app.fetch',side_effect=AssertionError):
            rows=app.scan(app.UNIVERSE,'demo','1d')
            self.assertTrue(all(0<=r['score']<=100 for r in rows))

    def test_news(self):
        item='<item><title>a</title><link>https://example.com</link></item>'
        with patch('app.fetch',return_value='<rss>'+item*2+'</rss>'):
            self.assertEqual(len(app.news('SPY')),1)

    def test_plan(self):
        with patch('app.generate',return_value='{"market":"美股","filters":["量比>2","突破"]}'):
            self.assertEqual(app.plan('放量突破')['market'],'美股')
        with patch('app.generate',return_value='{"market":"美股","filters":["unknown"]}'):
            with self.assertRaises(ValueError):
                app.plan('invalid')

    def test_benchmark(self):
        row=app.scan(['SPY'],'demo','1d')[0]
        self.assertEqual(row['relative'],0)

    def test_gate_ranking(self):
        import json
        rows=[dict(currency_pair=s,quote_volume=v) for s,v in
              [('X_USDT','9'),('Y_USDT','12'),('A_BTC','33'),('Z_USDT','invalid')]]
        with patch('app.fetch',return_value=json.dumps(rows)):
            self.assertEqual(app.gate_universe(),['Y_USDT','X_USDT'])

"""Manual model smoke test. No network data or portfolios are required."""
import time
import app
import research

CASES = [
    ('找出跑赢基准且量比超过1.2的美股','美股',{'跑赢','量比>1.2'}),
    ('筛选RSI低于30的加密货币','加密货币',{'RSI<30'}),
    ('只看评分至少60的美股','美股',{'评分>=60'}),
    ('全部市场，放量且突破','全部市场',{'放量','突破'}),
]


def main():
    if not app.model_status()['ready']:
        raise SystemExit('Start Ollama and pull '+app.MODEL)
    passed = 0
    for question,market,rules in CASES:
        start=time.monotonic()
        try:
            result=app.plan(question)
            ok=result['market']==market and set(result['filters'])==rules
        except Exception as err:
            ok,result=False,str(err)
        passed+=int(ok)
        print('PASS' if ok else 'FAIL',question,result,round(time.monotonic()-start,2),flush=True)
    tools = dict(technical=lambda:dict(symbol='DEMO',score=55),
                 benchmark=lambda:dict(spread=2.3),
                 backtest=lambda:dict(net=-1.1,drawdown=3.4))
    for question,tool in [('只看历史回测净收益与最大回撤','backtest'),('仅比较最近五根相对基准的差值','benchmark')]:
        v=research.investigate(question,tools,app.generate)
        steps=[name for name,_,_ in v['trace']]
        ok=steps==['technical',tool] and bool(v['note'])
        passed+=int(ok)
        print('PASS' if ok else 'FAIL',question,steps,flush=True)
    print(app.MODEL,passed,'/',len(CASES)+2)
    return int(passed!=len(CASES)+2)


if __name__=='__main__':
    raise SystemExit(main())

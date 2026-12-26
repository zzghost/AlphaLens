# AlphaLens

[简体中文](README.zh-CN.md) · [Quick start](#quick-start) · [Scoring](#how-the-score-works) · [Local AI](#optional-local-ai)

**Which names on my watchlist are beating their benchmark on unusually high volume?**

AlphaLens answers that question for US stocks, ETFs and Gate spot pairs. Scan up to 30 symbols, inspect the candles behind each signal, then check the latest headlines. The dashboard runs on your computer and uses Chinese interface labels.

The core scanner needs only Python and a browser. You can add a local language model to translate a question into visible filters and draft a research brief. The model never assigns the score.

## Quick start

Use Python 3.9 or newer. From the repository root, run:

```sh
python3 app.py
```

Open [127.0.0.1:8765](http://127.0.0.1:8765). On macOS, double-clicking [Start.command](Start.command) also starts the server and opens the dashboard. Keep the terminal open and press Ctrl+C to stop.

The page requests live data on load. For a walkthrough with synthetic candles, switch **联网行情** to **离线演示**. Demo mode disables news and research briefs.

## Workspace

| View | Workflow |
| --- | --- |
| 行情 | Zoom with the wheel or buttons, drag to pan, and inspect candle OHLC and volume with the cursor. MA5, MA20 and MA60 use available history in the chart window. |
| 选股 | Scan the Nasdaq-100 or S&P 500 in batches of 25 without overwriting your watchlist. Pause after a batch or let the scanner stop at rate limits. |
| 研究 | Review news and run the local tool workflow for the selected symbol. Headline topic, priority and tone use English keywords and cannot establish causality. |
| 回测 | Compare a simulated strategy with passive holding. Configure exit rules here before using the research assistant. |
| 简报与记录 | Generate snapshots, review previous research and rate outputs. Quality counts use the last 100 research runs and include tool failures and planner fallbacks. |

Membership lists come from the [yfiua community mirror](https://github.com/yfiua/index-constituents), cached for 24 hours. These lists may lag reconstitutions. They do not provide historical membership. A completed list fetch does not imply all symbols have quotes.

**Morning briefing.** The local server checks once a minute on weekdays from 08:30 until 09:30 New York time. Enabled by default, including market holidays. The service must be running and the computer awake. The archive stores one automatic snapshot per eligible date. It uses completed daily candles, with up to three headlines for each of the five highest scoring eligible symbols. No premarket tick feed or external delivery. The default list is independent from the browser watchlist until you click 使用当前自选池. Uncheck 自动简报 to pause. Manual snapshots always use live sources.

Research questions, results, source links, feedback and briefing settings are stored locally in desk.db. The archive displays the latest 100 entries. Older entries remain on disk. Both databases are excluded from Git. The server and its journal are intended for one user on a trusted computer.

## Try a five-bar momentum screen

1. Open **管理自选池** and enter `SPY NVDA AMD BTC_USDT ETH_USDT`. Select **日线** (daily) or **1 小时** (hourly), then click **扫描自选池**.
2. Enter `跑赢 量比>=1.5`. Spaces mean AND. If there are no matches, try just `跑赢`.
3. Select a row. Check the provider, last candle's opening time, moving averages and return spread before interpreting the score.
4. Open **研究** and click **近 7 日新闻** for up to eight deduplicated headlines with links. Use **打印报告** to print the current view.

**Reading the result.** Suppose a stock gained 4% over five daily bars while SPY gained 1%. Its spread is +3 percentage points. If its latest volume was 1.7 times the previous 20-bar average, it passes both filters. With hourly bars the same query covers five bars, not five trading days.

| Filter | Meaning |
| --- | --- |
| `突破 放量` | Close above the prior 20 highs and volume ratio ≥ 1.5 |
| `趋势 评分>=60` | MA5 > MA10 > MA20 > MA60 and score ≥ 60 |
| `回调` | MA20 > MA60, close above MA20 but below last close, volume ratio < 1 |
| `金叉` | MACD line just crossed above its signal line |
| `超卖` or `RSI<30` | Simple 14-period RSI below 30 |
| `涨幅>2` | Latest close-to-close change above 2% |
| `跑赢` | Positive five-bar spread vs. SPY for US securities or BTC_USDT for crypto |

The benchmark is fetched automatically. If the start or end timestamp is missing from the benchmark, the spread is unavailable and the symbol cannot pass the outperformance filter.

## How the score works

The scanner adds six independent conditions on the latest eligible candle.

| Condition | Points |
| --- | ---: |
| MA5 > MA10 > MA20 > MA60 | 25 |
| Close above the highest high of the preceding 20 bars | 25 |
| Volume ≥ 1.5 × the preceding 20-bar average | 15 |
| MACD (12, 26) above its 9-period signal line | 15 |
| RSI between 45 and 70 inclusive | 10 |
| Close above MA20 | 10 |

The score measures trend conditions. A score of 80 does not mean an 80% chance of profit. Relative strength, headlines and AI output carry no points. A bullish MACD state earns points even after the crossover bar. The weights have no backtested performance guarantee.

## Strategy lab and research assistant

Select a symbol and open **策略实验室**. Defaults are 70 for entry, 40 for exit and 10 basis points of cost per fill. Adjust these before running a simulation. The chart shows net asset value alongside a buy-and-hold reference. Expand the fill log to audit timestamps, prices, costs and previous scores.

- Start with 100 cash. After 61 warm-up bars, score the previous close using up to 180 bars. Enter long at or above the entry threshold or exit at or below the exit threshold, at the next available open.
- All-in fractional units, no leverage. Charge proportional cost on each fill. Value open positions at the final close without a forced exit. The reference buys the same asset at the first eligible open with the same entry cost. Maximum drawdown uses closing equity.
- Simulate up to 500 stored bars. Missing sessions are skipped. No dividend, tax, liquidity or separate spread model. Results are historical illustrations only. Changing thresholds on the same sample risks overfitting.

**研究助手** runs technical analysis, benchmark comparison, a replay and (online only) news retrieval. The default fixed workflow requires no model. Enabling Ollama lets a planner choose the next tool or stop after the first technical snapshot. Each tool can run once. Invalid choices revert to the fixed workflow. Tool failures stay visible alongside successful evidence. No arbitrary commands or user-specified URLs are executed.

Live scans upsert candles into an ignored SQLite file, history.db, beside app.py. Keys include symbol, period, provider and timestamp. This local history includes watchlist and benchmark symbols. Demo candles never enter the database. Close the service before backing up or removing the database.

## Optional local AI

Install [Ollama](https://ollama.com/) and keep its local service running. Download the configured model once:

```sh
ollama pull deepseek-r1:8b
```

- **用自然语言筛选** converts a request such as `找出跑赢基准且量比超过 1.2 的美股` into a market and a list of filters. Python checks the output against an allowlist before the browser applies it. Review the displayed filters for missed conditions.
- **本地 AI 简报** sends the selected symbol's computed metrics and news titles to Ollama at 127.0.0.1:11434. The model does not read the articles. Follow the source links to verify claims.

The workflow has no order placement, broker login or autonomous trading capability. It cannot screen by fundamentals, earnings dates or arbitrary combinations of OR conditions.

## Architecture

```mermaid
flowchart LR
    UI[Browser] --> API[Local Python server]
    API --> Scan[Concurrent watchlist scan]
    Scan --> Feeds[Yahoo Finance / Gate / optional Alpaca]
    Feeds --> Calc[Indicators and benchmark alignment]
    Calc --> UI
    API --> RSS[Google News RSS]
    RSS --> UI
    API --> Model[Optional local Ollama]
    Model --> Check[Validate filter plan]
    Check --> UI
```

[app.py](app.py) implements the HTTP endpoints, data adapters and indicator math. [research.py](research.py) handles persistence, replay, and bounded tool selection. [index.html](index.html) and [desk.js](desk.js) implement navigation, charts and filters. [desk.py](desk.py) handles snapshots, sources and the journal. There is no frontend build step.

### Data quality and privacy

- Yahoo Finance chart access is unofficial and may be throttled. Gate supplies USDT spot candles. Both cache responses in memory for five minutes. Google News RSS caches for fifteen minutes.
- Optional US fallback: set **APCA_API_KEY_ID** and **APCA_API_SECRET_KEY** in the server environment before launch. When Yahoo requests fail, AlphaLens can query Alpaca IEX. IEX volume may differ from consolidated US volume. Keep secrets out of Git.
- Yahoo daily US candles are eligible after 16:15 New York time, even on early-close days. Other bars wait one nominal interval. Providers can lag. At least 61 usable bars are required. Check individual errors when the result count is lower than expected.
- Watchlists persist in browser storage. Symbols go to external data providers and headline searches. Local prompts go to Ollama. Keep the server on loopback.

## Verify locally

```sh
python3 -m unittest -v
```

[Offline tests](test_app.py) exercise price edge cases, Gate candle parsing, breakout and volume rules, benchmark comparison, synthetic data, feed deduplication and model-output validation. Model responses are mocked. Live-provider reliability and trading performance are outside this suite. [Research tests](test_research.py) check fill timing, costs, drawdown, storage isolation and planner behavior.

## Research validation

- **Gate watchlist**: preview the top 30 USDT spot pairs by 24-hour quote volume under 管理自选池. Scan to save the replacement list. Stablecoins and leveraged products may be included.
- **Holdout**: after 61 warm-up bars, score nine entry/exit combinations (60/70/80 × 30/40/50) by net return on the first 70% of eligible bars. Ties favor higher entry then higher exit. Start the final 30% in cash with earlier prices available for signal calculation. The chart shows only this last segment. At least 92 bars are required. Repeated parameter tuning on the same holdout invalidates its independence.
- **Risk controls**: optional stop and take-profit percentages use the closing price relative to entry. Fill at the next available open, even after a gap. Zero disables a rule. These are simulated exits only.
- **Metrics**: win rate and mean win / absolute mean loss use completed round trips after costs. Sharpe is the per-bar arithmetic mean return divided by sample volatility, assuming zero risk-free return. It is not annualized. Undefined ratios display a dash.

### Local inference checks

The default is deepseek-r1:8b. Set ALPHALENS_MODEL before starting the server to use another compatible installed model. The status label checks the local model list. Run python3 evaluate.py for four Chinese filter examples and two tool-routing checks using synthetic evidence. These smoke tests require the local model and do not measure financial accuracy. Model files and the optional machine-local Ollama runtime are excluded from source control.

## Filings and events

Select NVDA, open **财报与事件**, fetch company articles and ask “How does the article compare local and cloud processing?” Review the retrieved passages alongside the answer. You can also import authorized TXT, HTML or SEC Companyfacts JSON files.

- Set `ALPHALENS_SEC_USER_AGENT` to your application name and contact email. SEC metrics separate standalone quarters from fiscal years and skip cumulative periods. If SEC access fails, check the period end on the Yahoo quarterly fallback. Full 10-Q and 10-K downloads still require SEC access.
- The 90-day calendar combines the [Fed](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm), [BEA](https://www.bea.gov/news/schedule), BLS and the [Alpha Vantage](https://www.alphavantage.co/documentation/#earnings-calendar) demo feed. Earnings dates are estimates and coverage may be incomplete. Daily moves are paired with benchmark returns, volume and contemporaneous headlines. Timing alone cannot establish causality.
- Full article feeds cover NVIDIA and AWS blogs for NVDA and AMZN. Documents stay in local `library.db` by symbol. SQLite FTS5 ranks passages with BM25 and limited Chinese-English keyword expansion. Verify local model answers against the excerpts. Use targeted searches for documents over the 30,000-character summary limit.

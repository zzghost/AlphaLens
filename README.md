# AlphaLens · 波段雷达

A local, read-only swing research dashboard for US equities and Gate spot pairs.
Compare a watchlist, inspect candlesticks, and follow the actual news links behind a research brief. Chinese interface. No brokerage credentials or trading endpoints.

## Quick start

With Python 3.9+ and a modern browser:

    python3 app.py

Visit http://127.0.0.1:8765 and keep the process running. On macOS you can also double-click Start.command. Stop the server with Ctrl+C. Run tests with python3 -m unittest -v.

## 使用

- 管理自选池，空格分隔，例如 SPY NVDA AMD BTC_USDT ETH_USDT。最多 30 项，保存在浏览器本地。点击扫描后刷新。离线演示使用独立的合成数据。
- 选择日线或小时线。输入 评分>=50 跑赢 或 RSI<40 等，多个条件按 AND 相交。回调指 MA20 高于 MA60、收盘下跌但仍在 MA20 上方、量比低于 1。跑赢比较最近五根的收益差，美股基准 SPY，加密基准 BTC_USDT。基准首尾时间无法对齐时不生成该信号。
- 点击行查看末根时间、蜡烛图和信号。新闻按标题去重，点击链接核查原文。打印可另存为 PDF。
- 本地 AI 为可选功能。安装 Ollama 后执行 ollama pull qwen2.5:3b 并保持 Ollama 运行。模型单独下载，有磁盘与内存开销。示例：找出跑赢基准且量比超过 1.2 的美股。模型将请求映射到允许的规则，界面展示实际条件，务必检查遗漏。简报基于标题与指标，不能替代全文核实。

## Architecture and limitations

Browser → loopback HTTP server → concurrent market adapters → deterministic indicators → optional local language model. The Python standard library handles all requests. The model has no tools for executing code or placing orders. This is a constrained screening workflow, not an autonomous trader.

Gate spot and Yahoo Finance supply candles. Yahoo chart access is unofficial and can be throttled. If both APCA_API_KEY_ID and APCA_API_SECRET_KEY are configured in the server environment, a failed Yahoo request can use Alpaca IEX instead. Never commit keys. IEX volume differs from consolidated US market volume. Prices are unadjusted for dividends. Gate and Yahoo candles cache for five minutes, Google News RSS for fifteen. Stock and crypto queries leave your computer for the respective providers. Use only as permitted by provider terms. Do not expose this server to a network.

Only candles older than their nominal interval are included. US daily bars may be a session behind, and hourly equity bars may be shortened at session close. News search is best effort. Always check provider, timestamp and source. Scores describe technical conditions, not expected returns. No backtested performance claims.

## Tests

Offline fixtures cover flat prices, short series, volume and breakout calculations, Gate column order, benchmark alignment, deterministic demo inputs, RSS deduplication and model filter validation. Model responses are mocked in tests.

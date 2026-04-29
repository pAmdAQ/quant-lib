CREATE_DAILY_BARS = """CREATE TABLE IF NOT EXISTS daily_bars (
    trade_date  DATE NOT NULL,
    symbol      VARCHAR(10) NOT NULL,
    symbol_name VARCHAR(50),

    open        DOUBLE,
    high        DOUBLE,
    low         DOUBLE,
    close       DOUBLE,
    volume      DOUBLE,
    amount      DOUBLE,

    adj_close   DOUBLE,
    prev_close  DOUBLE,
    change_pct  DOUBLE,
    adj_factor  DOUBLE,

    is_st           BOOLEAN DEFAULT FALSE,
    is_suspended    BOOLEAN DEFAULT FALSE,
    is_limit_up     BOOLEAN DEFAULT FALSE,
    is_limit_down   BOOLEAN DEFAULT FALSE,

    PRIMARY KEY (trade_date, symbol)
)
"""

CREATE_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_bars_date ON daily_bars(trade_date)",
    "CREATE INDEX IF NOT EXISTS idx_bars_symbol ON daily_bars(symbol)",
    "CREATE INDEX IF NOT EXISTS idx_bars_date_symbol ON daily_bars(trade_date, symbol)",
]

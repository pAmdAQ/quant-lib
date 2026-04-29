CREATE_ACCOUNT_STATE = """CREATE TABLE IF NOT EXISTS account_state (
    id          INTEGER PRIMARY KEY DEFAULT 1,
    cash        REAL NOT NULL,
    total_asset REAL NOT NULL
)
"""

CREATE_POSITIONS = """CREATE TABLE IF NOT EXISTS positions (
    symbol         VARCHAR(10) PRIMARY KEY,
    quantity       INTEGER NOT NULL,
    avg_cost       REAL NOT NULL,
    current_price  REAL NOT NULL,
    market_value   REAL NOT NULL,
    weight         REAL NOT NULL DEFAULT 0.0,
    entry_date     DATE NOT NULL
)
"""

CREATE_TRADES = """CREATE TABLE IF NOT EXISTS trades (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    trade_date   DATE NOT NULL,
    symbol       VARCHAR(10) NOT NULL,
    action       VARCHAR(5) NOT NULL,
    price        REAL NOT NULL,
    quantity     INTEGER NOT NULL,
    gross_amount REAL NOT NULL,
    commission   REAL NOT NULL,
    stamp_tax    REAL NOT NULL DEFAULT 0.0,
    net_amount   REAL NOT NULL,
    reason       VARCHAR(50) DEFAULT 'signal'
)
"""

CREATE_DAILY_NAV = """CREATE TABLE IF NOT EXISTS daily_nav (
    nav_date           DATE PRIMARY KEY,
    total_asset        REAL NOT NULL,
    cash               REAL NOT NULL,
    stock_value        REAL NOT NULL,
    daily_return       REAL NOT NULL DEFAULT 0.0,
    cumulative_return  REAL NOT NULL DEFAULT 0.0
)
"""

ALL_CREATE = [CREATE_ACCOUNT_STATE, CREATE_POSITIONS, CREATE_TRADES, CREATE_DAILY_NAV]

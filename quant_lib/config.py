# Portfolio parameters
DEFAULT_INITIAL_CAPITAL: float = 1_000_000.0
DEFAULT_MAX_POSITIONS: int = 20
DEFAULT_MAX_WEIGHT: float = 0.10

# Cost parameters
COMMISSION_RATE: float = 0.00025
MIN_COMMISSION: float = 5.0
STAMP_TAX_RATE: float = 0.0005
SLIPPAGE_RATE: float = 0.0005

# Data paths
DB_PATH: str = "data/market.duckdb"
CACHE_DIR: str = "data/cache"
FACTORS_DIR: str = "factors"
ACCOUNT_DB_PATH: str = "data/account.sqlite"

# Operational parameters
MIN_BARS_FOR_FACTOR: int = 60
MAX_DATA_STALENESS_DAYS: int = 3

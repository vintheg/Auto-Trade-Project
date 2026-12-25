"""Shared exporter contract. Labels describe bounded components or registered bots."""
from prometheus_client import Counter, Gauge, Histogram

DATA_AGE = Gauge("trading_data_age_seconds", "Seconds since latest completed bar", ["feed"])
DECISION = Histogram("trading_decision_latency_seconds", "Time spent making a decision", ["bot"])
API_ERRORS = Counter("trading_api_errors_total", "Upstream request failures", ["service"])
REJECTS = Counter("trading_orders_rejected_total", "Rejected orders", ["bot"])
MISMATCH = Gauge("trading_reconciliation_difference_usd", "Ledger minus broker value", ["symbol"])
DAILY_LOSS = Gauge("trading_daily_loss_usd", "Positive loss since session open", ["bot"])
LOSS_LIMIT = Gauge("trading_daily_loss_limit_usd", "Configured daily loss limit", ["bot"])
KILL = Gauge("trading_kill_switch_enabled", "One when halted", ["bot"])
HEARTBEAT = Gauge("trading_bot_heartbeat_timestamp_seconds", "Unix time of last heartbeat", ["bot"])

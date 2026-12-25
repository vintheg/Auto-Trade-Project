CREATE EXTENSION IF NOT EXISTS timescaledb;
CREATE TABLE data_snapshots (
 id text PRIMARY KEY, feed text NOT NULL, adjustment text NOT NULL,
 bar_minutes int NOT NULL CHECK (bar_minutes = 5), manifest jsonb NOT NULL
);
CREATE TABLE bars (
 snapshot_id text NOT NULL REFERENCES data_snapshots, symbol text NOT NULL,
 ts timestamptz NOT NULL, open numeric NOT NULL, high numeric NOT NULL, low numeric NOT NULL,
 close numeric NOT NULL, volume bigint NOT NULL CHECK (volume >= 0),
 PRIMARY KEY (snapshot_id,symbol,ts),
 CHECK (low > 0 AND low <= least(open,close) AND high >= greatest(open,close))
);
SELECT create_hypertable('bars','ts');
CREATE TABLE data_gaps (
 snapshot_id text REFERENCES data_snapshots, ts timestamptz NOT NULL, reason text NOT NULL,
 PRIMARY KEY(snapshot_id,ts)
);
CREATE TABLE split_manifests (
 id text PRIMARY KEY, protocol jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE bots (id text PRIMARY KEY, hypothesis text NOT NULL);
CREATE TABLE runs (
 id uuid PRIMARY KEY, bot_id text NOT NULL REFERENCES bots, protocol_id text NOT NULL REFERENCES split_manifests,
 snapshot_id text NOT NULL REFERENCES data_snapshots, code_revision text NOT NULL, seed int NOT NULL,
 mlflow_id text, status text NOT NULL, params jsonb NOT NULL, error text
);
CREATE TABLE test_receipts (
 feed text NOT NULL, start_date date NOT NULL, end_date date NOT NULL,
 protocol_id text NOT NULL REFERENCES split_manifests, finalists jsonb NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(feed,start_date,end_date)
);
CREATE TABLE episodes (
 id uuid PRIMARY KEY, run_id uuid NOT NULL REFERENCES runs, split text NOT NULL,
 start_ts timestamptz NOT NULL, end_ts timestamptz NOT NULL, cost_multiplier int NOT NULL CHECK(cost_multiplier IN (1,2)),
 UNIQUE(run_id,split,start_ts,cost_multiplier)
);
CREATE TABLE decisions (
 id uuid PRIMARY KEY, episode_id uuid NOT NULL REFERENCES episodes, signal_close timestamptz NOT NULL,
 observation jsonb NOT NULL, action int NOT NULL CHECK(action BETWEEN 0 AND 5)
);
CREATE TABLE orders (
 id uuid PRIMARY KEY, decision_id uuid NOT NULL REFERENCES decisions, client_order_id text NOT NULL UNIQUE,
 symbol text NOT NULL, signed_qty int NOT NULL CHECK(signed_qty <> 0), status text NOT NULL
);
CREATE TABLE fills (
 order_id uuid NOT NULL REFERENCES orders, ts timestamptz NOT NULL, fill_seq int NOT NULL,
 signed_qty int NOT NULL CHECK(signed_qty <> 0), price numeric NOT NULL CHECK(price > 0),
 reference_open numeric NOT NULL, fee numeric NOT NULL, spread_cost numeric NOT NULL, slippage numeric NOT NULL,
 PRIMARY KEY(order_id,ts,fill_seq)
);
SELECT create_hypertable('fills','ts');
CREATE TABLE positions (
 episode_id uuid NOT NULL REFERENCES episodes, ts timestamptz NOT NULL, symbol text NOT NULL,
 qty int NOT NULL CHECK(qty >= 0), basis numeric NOT NULL, PRIMARY KEY(episode_id,ts,symbol)
);
SELECT create_hypertable('positions','ts');
CREATE TABLE equity_marks (
 episode_id uuid NOT NULL REFERENCES episodes, ts timestamptz NOT NULL, cash numeric NOT NULL,
 equity numeric NOT NULL, realized numeric NOT NULL, unrealized numeric NOT NULL, fees numeric NOT NULL,
 spread_cost numeric NOT NULL, slippage numeric NOT NULL, PRIMARY KEY(episode_id,ts)
);
SELECT create_hypertable('equity_marks','ts');
CREATE TABLE risk_events (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, run_id uuid REFERENCES runs, ts timestamptz NOT NULL,
 kind text NOT NULL, detail jsonb NOT NULL
);
CREATE TABLE reconciliations (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, ts timestamptz NOT NULL, symbol text NOT NULL,
 ledger_qty int NOT NULL, broker_qty int NOT NULL, difference_usd numeric NOT NULL
);

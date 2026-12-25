"""Import frozen development data and its source lineage in one transaction."""
import argparse
import hashlib
import json
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

from .foundation import CONFIG, PROTOCOL_ID, development


def ingest(root: Path) -> str:
    raw = (root / "manifest.json").read_bytes()
    meta = json.loads(raw)
    snapshot = hashlib.sha256(raw).hexdigest()
    with psycopg.connect("") as db:
        db.execute("INSERT INTO split_manifests VALUES (%s,%s,DEFAULT) ON CONFLICT DO NOTHING",
                   (PROTOCOL_ID, Jsonb(CONFIG)))
        row = db.execute("INSERT INTO data_snapshots VALUES (%s,%s,%s,5,%s) ON CONFLICT DO NOTHING RETURNING id",
                         (snapshot, meta["feed"], meta["adjustment"], Jsonb(meta))).fetchone()
        if row is None:
            return snapshot
        for split in ("train", "validation"):
            bars = development(root, split)
            with db.cursor().copy("COPY bars(snapshot_id,symbol,ts,open,high,low,close,volume) FROM STDIN") as cp:
                for symbol in CONFIG["symbols"]:
                    frame = bars.xs(symbol, axis=1, level=1)
                    for t,o,h,low,c,v in frame[["open","high","low","close","volume"]].itertuples():
                        cp.write_row((snapshot,symbol,t,o,h,low,c,int(v)))
        with db.cursor().copy("COPY data_gaps(snapshot_id,ts,reason) FROM STDIN") as cp:
            for day, times in meta["gaps"].items():
                if any(CONFIG[s][0] <= day <= CONFIG[s][1] for s in ("train","validation")):
                    for t in times:
                        cp.write_row((snapshot,t,"incomplete synchronized XNYS session"))
    return snapshot


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("history", type=Path)
    print(ingest(parser.parse_args().history))

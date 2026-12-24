"""Fetch split-adjusted IEX bars. Cache validated panels by date and feed."""
import argparse
from getpass import getpass
from urllib.error import HTTPError
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import exchange_calendars as xc
import pandas as pd
from .core import SYMBOLS


def download(start,end,feed,root,export=None):
    cal = xc.get_calendar("XNYS")
    days = cal.sessions_in_range(start,end)
    if len(days)<50:
        raise ValueError("Need at least 50 scheduled sessions")
    root = Path(root)/f"{days[0].date()}_{days[-1].date()}_{feed}"
    root.mkdir(parents=True,exist_ok=True)
    manifest = root/"manifest.json"
    if manifest.exists():
        load(root,"train")
        return root
    if export is None:
        frame = fetch(cal,days,feed)
    else:
        frame = pd.read_csv(export)
    frame = frame.rename(columns=dict(o="open",h="high",l="low",c="close",v="volume"))
    frame = frame[frame.symbol.isin(SYMBOLS)].copy()
    if set(frame.symbol)!=set(SYMBOLS):
        raise ValueError("History must include all five symbols")
    prices = frame[["open","high","low","close"]]
    if ((prices<=0).any().any() or (frame.volume<0).any() or
        (frame.high<prices.max(axis=1)).any() or (frame.low>prices.min(axis=1)).any()):
        raise ValueError("Invalid OHLCV data")
    frame["t"] = pd.to_datetime(frame["t"],utc=True)
    panel = frame.set_index(["t","symbol"])[["open","high","low","close","volume"]].unstack().sort_index()
    info = dict(source="Alpaca API" if export is None else "User-supplied Alpaca export",feed=feed,adjustment="split",symbols=SYMBOLS,gaps={},splits={})
    for name,subset in zip(("train","validation","test"),(days[:len(days)*6//10],days[len(days)*6//10:len(days)*8//10],days[len(days)*8//10:])):
        blocks = []
        for day in subset:
            idx = pd.date_range(cal.session_open(day),cal.session_close(day),freq="5min",inclusive="left")
            block = panel.reindex(idx)
            missing = block.isna().any(axis=1)
            if missing.any():
                info["gaps"][str(day.date())] = [t.isoformat() for t in idx[missing]]
            else:
                blocks.append(block)
        if not blocks:
            raise ValueError(f"No complete sessions in {name}")
        path = root/(name+".csv")
        pd.concat(blocks).to_csv(path)
        info["splits"][name] = dict(start=str(subset[0].date()),end=str(subset[-1].date()),sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    manifest.write_text(json.dumps(info,indent=2))
    return root


def fetch(cal,days,feed):
    headers = {}
    for name in ("APCA_API_KEY_ID", "APCA_API_SECRET_KEY"):
        value = os.environ.get(name, "").strip()
        if not value or not value.isascii() or any(c.isspace() for c in value):
            raise ValueError(f"Missing or malformed {name}. Retry with --prompt-keys.")
        headers[name.replace("_", "-")] = value
    if len(set(headers.values())) != 2:
        raise ValueError("The Key and Secret entries are identical. Copy each field separately.")
    records = []
    params = dict(symbols=",".join(SYMBOLS),timeframe="5Min",feed=feed,adjustment="split",
                  start=cal.session_open(days[0]).isoformat(),end=cal.session_close(days[-1]).isoformat(),limit=10000)
    while True:
        req = Request("https://data.alpaca.markets/v2/stocks/bars?"+urlencode(params),headers=headers)
        with urlopen(req,timeout=60) as response:
            page = json.load(response)
        for symbol,items in page["bars"].items():
            records.extend(dict(symbol=symbol,**item) for item in items)
        if not page.get("next_page_token"):
            break
        params["page_token"] = page["next_page_token"]
    return pd.DataFrame(records)


def load(root,split):
    path = Path(root)/(split+".csv")
    meta = json.loads((Path(root)/"manifest.json").read_text())
    if hashlib.sha256(path.read_bytes()).hexdigest()!=meta["splits"][split]["sha256"]:
        raise ValueError("Cache checksum mismatch")
    return pd.read_csv(path,header=[0,1],index_col=0,parse_dates=True)


def windows(bars,stride):
    days = bars.index.normalize().unique()
    cal = xc.get_calendar("XNYS")
    i = 0
    while i + 9 < len(days):
        first,last = days[i],days[i+9]
        if len(cal.sessions_in_range(first.date(),last.date()))==10:
            yield bars.index.searchsorted(first), bars.index.searchsorted(last+pd.Timedelta(days=1))-1
            i += stride
        else:
            i += 1


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("start"); p.add_argument("end")
    p.add_argument("--feed",choices=["iex","sip"],default="iex")
    p.add_argument("--export",help="Authorized split-adjusted Alpaca OHLCV CSV with UTC timestamps")
    p.add_argument("--root",default="artifacts/history")
    p.add_argument("--prompt-keys", action="store_true", help="Read both paper credentials privately for this process")
    args = vars(p.parse_args())
    if args.pop("prompt_keys"):
        os.environ["APCA_API_KEY_ID"] = getpass("Paper Key (hidden): ")
        os.environ["APCA_API_SECRET_KEY"] = getpass("Paper Secret (hidden): ")
    try:
        print(download(**args))
    except HTTPError as exc:
        if exc.code != 401:
            raise
        p.exit(1, "Alpaca rejected the credential pair (HTTP 401). Check that Key and Secret come from the same current paper key pair.\n")
    except ValueError as exc:
        p.exit(1, f"{exc}\n")

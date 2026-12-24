"""Download twelve monthly TWSE reports for a retrospective research replay."""
import argparse
import csv
import io
import json
import os
import tempfile
import time
from urllib.request import urlopen

from trading.replay import ROOT, replay

ARCHIVE = ROOT / "runs/twse-history.csv"
ENDPOINT = "https://www.twse.com.tw/rwd/en/afterTrading/STOCK_DAY"


def download(year):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(("date", "open", "close"))
    for month in range(1, 13):
        stamp = f"{year:04}{month:02}01"
        with urlopen(f"{ENDPOINT}?date={stamp}&stockNo=1101&response=json", timeout=25) as response:
            month_data = json.load(response)
        if month_data.get("stat") != "OK" or not month_data.get("data"):
            raise ValueError(f"Missing TWSE report for {stamp}")
        for values in month_data["data"]:
            row = dict(zip(month_data["fields"], values))
            day = row["Date"].replace("/", "-")
            if day[:7] != f"{year:04}-{month:02}":
                raise ValueError(f"Unexpected session {day}")
            if row["Opening Price"] == "--" and row["Closing Price"] == "--":
                print(f"{day}: no quoted open or close; excluded")
                continue
            writer.writerow((day, row["Opening Price"], row["Closing Price"]))
        time.sleep(1)
    raw = out.getvalue().encode()
    result = replay(raw)
    ARCHIVE.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=ARCHIVE.parent, delete=False) as file:
        file.write(raw)
    os.replace(file.name, ARCHIVE)
    print(f"{len(result['sessions'])} sessions saved to {ARCHIVE}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, default=2025)
    download(parser.parse_args().year)

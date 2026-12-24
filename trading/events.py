"""Read issuer disclosures for display alongside the paper account."""
import json
from datetime import datetime, timezone
from urllib.request import urlopen

URL = "https://openapi.twse.com.tw/v1/opendata/t187ap04_L"


def disclosures():
    with urlopen(URL, timeout=15) as response:
        records = json.load(response)
    if not isinstance(records, list):
        raise ValueError("Unexpected TWSE disclosure response")
    rows = []
    for item in records:
        row = {key.strip(): value for key, value in item.items()}
        if row["公司代號"] == "1101":
            day = row["發言日期"]
            clock = str(row["發言時間"]).zfill(6)
            issued = datetime.strptime(str(int(day[:3]) + 1911) + day[3:] + clock, "%Y%m%d%H%M%S")
            rows.append({"Issued (Taipei)": issued.isoformat(" "), "Headline": row["主旨"]})
    return datetime.now(timezone.utc).isoformat(timespec="seconds"), rows

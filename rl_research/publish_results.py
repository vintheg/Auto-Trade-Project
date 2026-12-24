"""Package derived research outputs for the read-only Streamlit dashboard."""
import argparse
import ast
import csv
import json
from pathlib import Path
import shutil
import zipfile


def publish(run, output):
    config = json.loads((run/"config.json").read_text())
    history = Path(config.pop("history"))
    manifest = json.loads((history/"manifest.json").read_text())
    selection = json.loads((run/"selection.json").read_text())
    output.mkdir(parents=True,exist_ok=True)
    meta = dict(config=config,selection=selection,feed=manifest["feed"],symbols=manifest["symbols"],
                splits=manifest["splits"],gaps={d:len(t) for d,t in manifest["gaps"].items()})
    if (run/"survivors.json").exists():
        descriptions = {"auction_pressure":"Select the strongest volume-weighted close location within bar ranges.",
                        "overnight_gate":"Allow SPY exposure in the last session block and hold through the opening bar."}
        for name in config["bots"]:
            source = Path(__file__).parent/f"{name}_v1.py"
            if not source.exists():
                source = source.parent/"archived_proposals"/source.name
            if source.is_file():
                descriptions[name] = ast.get_docstring(ast.parse(source.read_text())) or name
        meta["strategies"] = {name:descriptions[name] for name in config["bots"]}
        meta["roster"] = json.loads((run/"survivors.json").read_text())
        shutil.copyfile(run/"ranking.csv",output/"ranking.csv")
    (output/"study.json").write_text(json.dumps(meta,indent=2))
    for split in ("validation","test"):
        if not (run/f"{split}.csv").exists():
            continue
        shutil.copyfile(run/f"{split}.csv",output/f"{split}.csv")
        for day in sorted((run/split).iterdir()):
            with zipfile.ZipFile(output/f"{split}-{day.name}.zip","w") as archive:
                for ledger in sorted(day.glob("*.json.gz")):
                    archive.write(ledger,ledger.name)
    with (output/"training.csv").open("w") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(["bot","seed","step","loss","rolling_reward","fps"])
        for name in config["bots"]:
            for seed in config["seeds"]:
                for row in csv.DictReader((run/f"{name}-{seed}"/"progress.csv").open()):
                    writer.writerow([name,seed,*[row.get(k,"") for k in
                        ("time/total_timesteps","train/loss","rollout/ep_rew_mean","time/fps")]])
    events = [json.loads(line) for line in (run/"events.jsonl").read_text().splitlines()]
    (output/"events.json").write_text(json.dumps([{k:v for k,v in e.items() if k in
        {"time","phase","status","bot","seed"}} for e in events],indent=2))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    publish(args.run,args.output)

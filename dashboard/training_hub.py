"""Configure portable research jobs; only an explicitly enabled local worker runs them."""
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

import pandas as pd
import streamlit as st


def show(root):
    store=root/"artifacts/hub"
    local=os.environ.get("ALPACA_RESEARCH_WORKER")=="1"
    st.header("Training loop hub")
    st.write("Each study tests rule-based candidates against the frozen previous contender on the same validation windows. The next study starts from the saved contender weights.")
    matched=pd.read_csv(root/"dashboard/forward-study/development.csv")
    with st.expander("Overnight timing experiment",expanded=True):
        factor=st.radio("Control slippage",[1,2],horizontal=True)
        rows=matched[matched.factor==factor]
        st.metric("Median paired advantage",f"{100*rows.increment.median():+.2f} pp")
        st.caption("Four previously explored development windows. Controls use the same number and duration of SPY holdings at the same eligible decision slots.")
        st.dataframe(rows,hide_index=True)
        st.caption("Reserved evaluation: January–June 2026 IEX. The reserved comparison is separate from training and contender selection.")
        if local:
            cache=root/"artifacts/history/2026-01-02_2026-06-30_iex"
            forward=root/"artifacts/forward-2026H1"
            if (forward/"results.csv").exists():
                fresh=pd.read_csv(forward/"results.csv")
                st.dataframe(fresh,hide_index=True)
                primary=fresh[fresh.factor==1]
                st.metric("Reserved median paired advantage",f"{100*primary.increment.median():+.2f} pp")
            elif forward.exists():
                st.info("The one-use evaluation receipt exists. Check the local worker output.")
            elif not (cache/"manifest.json").exists():
                st.caption("The fresh cache is missing. Import it locally with authorized data access.")
                st.code(".venv/bin/python -m rl_research.history 2026-01-02 2026-06-30 --feed iex --prompt-keys")
            elif st.button("Evaluate frozen overnight gate on reserved dates"):
                result=subprocess.run([sys.executable,"-m","rl_research.forward",str(cache)],cwd=root,capture_output=True,text=True)
                if result.returncode:
                    st.error(result.stderr[-1500:])
                else:
                    st.rerun()
    with st.form("hub-settings"):
        bots=st.multiselect("Candidate rules",["overnight_gate","auction_pressure","time_reversal","concentration","changepoint"],
                            default=["overnight_gate","auction_pressure"])
        a,b,c=st.columns(3)
        steps=a.number_input("Decisions per seed",256,100000,2000,256)
        lr=b.number_input("Learning rate",.00001,.1,.0001,format="%.5f")
        gamma=c.number_input("Discount factor",0.,1.,1.,.01)
        limit=st.number_input("Maximum candidate bar range (bps)",1.,10000.,100.)
        st.caption("If the proposed instrument’s completed high–low range exceeds this threshold, the rule targets cash at the next scheduled fill.")
        a,b,c=st.columns(3)
        spread=a.number_input("Full spread (bps)",0.,100.,2.)
        slip=b.number_input("One-way slippage (bps)",0.,100.,1.)
        fee=c.number_input("Fee (bps)",0.,100.,1.)
        submit=st.form_submit_button("Run local study" if local else "Prepare configuration")
    settings=dict(strategies=bots,steps=steps,learning_rate=lr,gamma=gamma,range_limit_bps=limit,
                  spread_bps=spread,slippage_bps=slip,fee_bps=fee)
    if submit and not bots:
        st.error("Choose at least one candidate.")
    elif submit and local:
        requests=store/"requests"
        requests.mkdir(parents=True,exist_ok=True)
        request=requests/(uuid.uuid4().hex+".json")
        request.write_text(json.dumps(settings))
        with request.with_suffix(".log").open("w") as log:
            subprocess.Popen([sys.executable,"-m","rl_research.hub","--config",str(request)],cwd=root,
                             stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        st.session_state["hub_request"]=str(request)
        st.success("Submitted to the local worker.")
    st.download_button("Download study configuration",json.dumps(settings,indent=2),file_name="study.json")
    if not local:
        st.caption("Run the downloaded configuration on the machine holding the historical cache and checkpoints.")
        st.code(".venv/bin/python -m rl_research.hub --config study.json")
    st.button("Refresh study history")
    if local and "hub_request" in st.session_state:
        log=Path(st.session_state["hub_request"]).with_suffix(".log")
        if log.exists() and log.stat().st_size:
            st.code(log.read_text()[-1500:])
    files=sorted(store.glob("*/status.json"),key=lambda p:p.stat().st_mtime,reverse=True) if local else []
    st.subheader("Study history")
    if files:
        choice=st.selectbox("Study run",[f.parent.name for f in files])
        folder=store/choice
        st.json(json.loads((folder/"status.json").read_text()))
        for name in ["config.json","contender.json"]:
            if (folder/name).exists():
                with st.expander(name):
                    st.json(json.loads((folder/name).read_text()))
        if (folder/"ranking.csv").exists():
            st.dataframe(pd.read_csv(folder/"ranking.csv"),hide_index=True)
        if (folder/"validation.csv").exists():
            with st.expander("Validation equity replay"):
                results=pd.read_csv(folder/"validation.csv")
                day=st.selectbox("Ten-session window",sorted(results.window.unique()))
                seed=st.selectbox("Replay seed",[11,29,47])
                factor=st.selectbox("Execution slippage multiplier",[1,2])
                choices=results[(results.window==day)&(results.factor==factor)&results.seed.isin([0,seed])]
                selected=st.multiselect("Equity curves",choices.bot.tolist(),default=["incumbent","buy_hold"])
                curves={}
                for r in choices[choices.bot.isin(selected)].itertuples():
                    path=folder/"validation"/day/f"{r.bot}-{r.seed}-{factor}.json.gz"
                    frame=pd.read_json(path,orient="records")
                    curves[r.bot]=frame.set_index("time").equity
                if curves:
                    st.line_chart(pd.DataFrame(curves),y_label="Portfolio equity ($)")
        if (folder/"events.jsonl").exists():
            st.dataframe(pd.read_json(folder/"events.jsonl",lines=True).tail(12),hide_index=True)
    elif (root/"dashboard/forward-study/hub-example.csv").exists():
        st.caption("Published local study snapshot")
        st.dataframe(pd.read_csv(root/"dashboard/forward-study/hub-example.csv"),hide_index=True)

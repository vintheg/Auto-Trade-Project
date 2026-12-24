"""Charts for timestamped strategy ledgers, independent of the execution engine."""
import gzip
import json
from pathlib import Path
import zipfile

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

BASE = ("cash","buy_hold","ma_cross","random")
NAMES = {"buy_hold":"Buy and hold","ma_cross":"MA crossover","multitime":"Multi-timeframe trend",
         "relative":"Relative strength","vwap":"VWAP reversion","volatility":"Volatility targeting",
         "regime":"Regime switching","opening":"Opening range","ensemble":"Feature ensemble"}
def label(name):
    return NAMES.get(name,name.replace("_"," ").capitalize())


@st.cache_data(show_spinner=False,max_entries=96)
def ledger(folder,split,day,bot,seed,factor):
    with zipfile.ZipFile(Path(folder)/f"{split}-{day}.zip") as archive:
        data = json.loads(gzip.decompress(archive.read(f"{bot}-{seed}-{factor}.json.gz")))
    frame = pd.DataFrame(data)
    frame["time"] = pd.to_datetime(frame.time,utc=True).dt.tz_convert("America/New_York")
    return frame


def daily_profit(frame,capital=10000):
    daily = frame.groupby(frame.time.dt.date).equity.last()
    return daily.diff().fillna(daily.iloc[0]-capital)


@st.cache_data(show_spinner=False)
def matrix(folder,split,windows,bots,seed,factor):
    days = []
    for day in windows:
        by_bot=dict(seed) if isinstance(seed,tuple) else {b:0 if b in BASE else seed for b in bots}
        values = {label(b):daily_profit(ledger(folder,split,day,b,by_bot[b],factor)) for b in bots}
        days.append(pd.DataFrame(values))
    return pd.concat(days)


def equity_chart(curves,field):
    fig = go.Figure()
    for name,frame in curves.items():
        series = frame.equity
        y = series if field=="Equity" else (series/series.cummax()-1)*100
        fig.add_scatter(x=frame.time,y=y,name=name,mode="lines")
    fig.update_layout(yaxis_title="Portfolio equity ($)" if field=="Equity" else "Drawdown (%)",
                      xaxis_title="New York session time",hovermode="x unified",height=390,
                      margin=dict(t=12,b=12),legend=dict(orientation="h"))
    fig.update_xaxes(rangebreaks=[dict(bounds=["sat","mon"]),dict(bounds=[16,9.5],pattern="hour")])
    return fig


def historical(folder,split,df,meta,factor):
    scope=st.radio("Time range",["Ten-session replay","All evaluated sessions"],horizontal=True)
    if scope=="All evaluated sessions":
        seed=st.selectbox("Historical model seed",sorted(df[df.seed!=0].seed.unique())) if split!="test" else None
        choices=[b for b in df.bot.unique() if seed is None or b in BASE or seed in df[df.bot==b].seed.values]
        selected=st.multiselect("Plot strategies",choices,default=[b for b in choices if b not in BASE][:1]+["buy_hold"],format_func=label)
        if not selected:
            st.info("Select a strategy to plot.")
            return
        fig=go.Figure()
        for bot in selected:
            dates,profits=[],[]
            for day in sorted(df.window.unique()):
                model_seed=int(df[df.bot==bot].seed.iloc[0]) if seed is None or bot in BASE else seed
                frame=ledger(folder,split,day,bot,model_seed,factor)
                close=frame.groupby(frame.time.dt.date).equity.last()
                dates.extend([*close.index,None])
                profits.extend([*(close-10000),None])
            fig.add_scatter(x=dates,y=profits,name=label(bot),mode="lines+markers",connectgaps=False)
        fig.update_layout(yaxis_title="P&L since window start ($)",xaxis_title="Session close",hovermode="x unified")
        st.plotly_chart(fig,width="stretch")
        st.caption("Each line segment starts a separate $10,000 simulation. Gaps separate periods that were never evaluated.")
        return
    day = st.selectbox("Window starting",sorted(df.window.unique()))
    bots = list(df.bot.unique())
    selected = st.selectbox("Inspect strategy",[b for b in bots if b not in BASE]+list(BASE),format_func=label)
    available = sorted(df[df.bot==selected].seed.unique())
    seed = st.selectbox("Replay seed",available)
    others = st.multiselect("Overlay strategies and benchmarks",[b for b in bots if b!=selected],
                            default=[b for b in ["buy_hold","cash"] if b!=selected],format_func=label)
    def frame(b):
        seeds = df[df.bot==b].seed.unique()
        s = seed if seed in seeds else seeds[0]
        return ledger(folder,split,day,b,s,factor)
    series = {b:frame(b) for b in [selected,*others]}
    focus=series[selected]
    field = st.radio("Portfolio chart",["Equity","Drawdown"],horizontal=True)
    identity = (str(folder),split,day)
    if st.session_state.get("replay_window")!=identity:
        st.session_state.update(replay_window=identity,cursor=len(focus)-1,running=False)
    left,right = st.columns([1,3])
    if left.button("Pause" if st.session_state.running else "Play"):
        if st.session_state.cursor==len(focus)-1:
            st.session_state.cursor=0
        st.session_state.running=not st.session_state.running
    speed=right.select_slider("Bars per second",options=[1,5,15,30],value=5)
    symbol=st.selectbox("Instrument",meta["symbols"])

    @st.fragment(run_every=1 if st.session_state.running else None)
    def paint():
        if st.session_state.running:
            st.session_state.cursor=min(len(focus)-1,st.session_state.cursor+speed)
            if st.session_state.cursor==len(focus)-1:
                st.session_state.running=False
                st.rerun()
        i=st.slider("Through bar",0,len(focus)-1,key="cursor")
        subset=focus.iloc[:i+1]
        row=subset.iloc[-1]
        st.plotly_chart(equity_chart({label(b):v.iloc[:i+1] for b,v in series.items()},field),width="stretch")
        cols=st.columns(4)
        for c,k,v in zip(cols,["Equity","Cash","Realized P&L","Unrealized P&L"],[row.equity,row.cash,row.realized,row.unrealized]):
            c.metric(k,f"${v:,.2f}")
        trades=[(r.time,s,q,p,f) for r in subset.itertuples() for s,q,p,f in r.fills]
        fills=pd.DataFrame(trades,columns=["Time","Symbol","Shares","Fill price","Fee"])
        selected_fills=fills[fills.Symbol==symbol]
        fig=go.Figure()
        local_run="experiment" if Path(folder).name=="original" else "short-study"
        if Path(folder).name.startswith("round-"):
            local_run="evolution/"+Path(folder).name
        bars=Path(__file__).resolve().parents[1]/"artifacts"/local_run/split/day/"bars.parquet"
        if bars.exists():
            prices=pd.read_parquet(bars)["close",symbol].iloc[:i+1]
            fig.add_scatter(x=prices.index.tz_convert("America/New_York"),y=prices,name="Bar close")
        for side,rows in selected_fills.groupby(selected_fills.Shares.gt(0)):
            fig.add_scatter(x=rows.Time,y=rows["Fill price"],mode="markers",name="Buy" if side else "Sell",
                            marker=dict(symbol="triangle-up" if side else "triangle-down",size=9))
        if len(fig.data):
            fig.update_layout(title=f"{symbol} execution prices",yaxis_title="Dollars per share",height=300)
            st.plotly_chart(fig,width="stretch")
        else:
            st.caption(f"No {symbol} fills through this bar.")
        st.dataframe(pd.DataFrame([dict(zip(meta["symbols"],row.qty))],index=["Shares held"]))
        st.dataframe(pd.DataFrame([dict(Fees=row.fees,Slippage=row.slippage,Spread=row.spread,
                        Turnover=row.turnover,Win_rate=row.win_rate)]),hide_index=True)
        st.dataframe(fills.tail(100),hide_index=True)
        errors=subset[subset.errors.map(bool)]
        if len(errors):
            st.dataframe(errors[["time","errors"]])
    paint()


def operations(folder,split,df,factor):
    st.header("Daily profit by strategy")
    st.caption("Dollar change in marked equity after costs. Each ten-session window starts at $10,000. Off-window dates have no observations.")
    bots=list(df.bot.unique())
    if split=="test":
        seed=tuple(df[["bot","seed"]].drop_duplicates().itertuples(index=False,name=None))
        st.caption("Each finalist uses its checkpoint frozen at validation selection.")
    else:
        seed=st.selectbox("Model seed",sorted(df[df.seed!=0].seed.unique()))
    days=tuple(sorted(df.window.unique()))
    pnl=matrix(folder,split,days,tuple(bots),seed,factor)
    limit=max(1,pnl.abs().max().max())
    heat=go.Figure(go.Heatmap(z=pnl.T.values,x=[str(d) for d in pnl.index],y=pnl.columns,
        colorscale=[[0,"#952e45"],[.5,"#f7f6ed"],[1,"#087968"]],zmin=-limit,zmax=limit,
        colorbar=dict(title="P&L ($)"),hovertemplate="%{y}<br>%{x}<br>Net P&L $%{z:,.2f}<extra></extra>"))
    heat.update_layout(height=max(330,32*len(bots)),xaxis_type="category",margin=dict(t=15,b=0))
    st.plotly_chart(heat,width="stretch")
    st.dataframe(pnl.style.format("${:,.2f}"),width="stretch")
    st.download_button("Download daily P&L",pnl.to_csv(),file_name=f"{split}-daily-pnl.csv")

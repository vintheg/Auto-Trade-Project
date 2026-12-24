"""Backtrader owns all fills, cash and positions. Targets are decided at close."""
import backtrader as bt
from .core import CAPITAL, SYMBOLS, Costs


def evaluate(bars, decide, costs=Costs()):
    rows = []

    class Replay(bt.Strategy):
        def __init__(self):
            self.weights = None
            self.fills = []
            self.issues = []

        def next(self):
            positions = [self.getposition(d) for d in self.datas]
            rows.append(dict(time=bars.index[len(self)-1], equity=self.broker.getvalue(),
                             cash=self.broker.getcash(), qty=[p.size for p in positions],
                             basis=[p.price for p in positions], fills=self.fills, errors=self.issues))
            self.fills, self.issues = [], []
            self.weights = decide(len(self)-1, rows[-1])

        def next_open(self):
            if self.weights is None:
                return
            cash = self.broker.getcash()
            for d,w in zip(self.datas,self.weights, strict=True):
                qty = self.getposition(d).size
                if qty and not w:
                    self.sell(data=d,size=qty)
                    cash += qty*d.open[0]*(1-costs.impact)*(1-costs.fee)
            funds = cash
            for d,w in zip(self.datas,self.weights, strict=True):
                if w and not self.getposition(d).size:
                    qty = int(w*funds/(d.open[0]*(1+costs.impact)*(1+costs.fee)))
                    if qty:
                        self.buy(data=d,size=qty)

        def notify_order(self, order):
            if order.status == order.Completed:
                e = order.executed
                self.fills.append((order.data._name,e.size,e.price,e.comm))
            elif order.status in (order.Margin,order.Rejected,order.Canceled):
                self.issues.append(order.getstatusname())

    engine = bt.Cerebro(cheat_on_open=True, stdstats=False)
    engine.broker.setcash(CAPITAL)
    engine.broker.setcommission(commission=costs.fee)
    engine.broker.set_slippage_perc(costs.impact, slip_open=True, slip_out=True)
    for symbol in SYMBOLS:
        engine.adddata(bt.feeds.PandasData(dataname=bars.xs(symbol,axis=1,level=1)),name=symbol)
    engine.addstrategy(Replay)
    engine.run()
    return rows

"""Take SPY exposure during the first and last two scheduled NYSE sessions."""
import exchange_calendars as xc
import numpy as np
import pandas as pd


def signals(bars):
    local = bars.index.tz_convert("America/New_York")
    dates = local.tz_localize(None).normalize()
    first = dates.min().replace(day=1)
    last = dates.max() + pd.offsets.MonthEnd(0)
    sessions = xc.get_calendar("XNYS").sessions_in_range(first, last).tz_localize(None)
    daily = pd.DataFrame(index=sessions)
    months = sessions.to_period("M")
    daily["from_start"] = daily.groupby(months).cumcount()
    daily["from_end"] = daily.groupby(months).cumcount(ascending=False)
    clock = daily.loc[dates].to_numpy()
    in_window = (clock < 2).any(axis=1)
    slot = ((local.hour * 60 + local.minute - 570) // 5).to_numpy()
    features = np.column_stack((clock / 23, in_window, slot / 78)).astype(np.float32)
    return features, in_window.astype(int), slot % 13 == 0

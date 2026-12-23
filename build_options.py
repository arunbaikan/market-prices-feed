"""Every weekday: pick the most-traded options on the most active US underlyings.

For each underlying, takes the next 2 expiries that are at least MIN_DAYS_TO_EXPIRY
days away (so daily/short-dated contracts don't expire before the next rebuild) and
keeps the contracts with the highest volume (calls and puts).
Writes options_universe.csv (same columns as universe.csv).
"""
import csv
import time
from datetime import date, timedelta
from pathlib import Path

import yfinance as yf

UNDERLYINGS = ("SPY QQQ IWM DIA TLT GLD SLV USO XLF SMH "
               "NVDA TSLA AAPL AMZN MSFT META GOOGL AMD AVGO NFLX "
               "PLTR MSTR COIN MU INTC SMCI BA JPM BAC UBER").split()
EXPIRIES_PER_UNDERLYING = 2
CONTRACTS_PER_EXPIRY = 5  # top N calls + top N puts by volume
MIN_DAYS_TO_EXPIRY = 7    # skip expiries closer than this

OUT = Path(__file__).resolve().parent / "options_universe.csv"


def top(df, n):
    df = df.dropna(subset=["volume"]) if "volume" in df else df.iloc[0:0]
    return df.sort_values("volume", ascending=False).head(n)


def main():
    rows = []
    cutoff = (date.today() + timedelta(days=MIN_DAYS_TO_EXPIRY)).isoformat()
    for u in UNDERLYINGS:
        try:
            t = yf.Ticker(u)
            expiries = [e for e in t.options if e >= cutoff]
            for exp in expiries[:EXPIRIES_PER_UNDERLYING]:
                chain = t.option_chain(exp)
                for side, df in (("Call", chain.calls), ("Put", chain.puts)):
                    for _, o in top(df, CONTRACTS_PER_EXPIRY).iterrows():
                        rows.append([o["contractSymbol"],
                                     f"{u} {exp} {o['strike']:g} {side}",
                                     "Option", "USD", 100])
            time.sleep(0.5)
        except Exception as e:  # keep going if one underlying fails
            print(f"skip {u}: {e}")
    if len(rows) < 50:
        raise SystemExit(f"Only {len(rows)} options found - keeping previous file")
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Symbol", "Name", "Type", "Currency", "Multiplier"])
        w.writerows(rows)
    print(f"Wrote {len(rows)} option contracts to {OUT.name}")


if __name__ == "__main__":
    main()

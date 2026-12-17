"""Weekly: rebuild the wider stock list from index constituent tables on Wikipedia.

Adds S&P MidCap 400, S&P SmallCap 600, Nasdaq-100, FTSE 100, DAX, CAC 40,
Nikkei 225 and Nifty 50 constituents (Yahoo symbol format) to stocks_universe.csv.
If a source fails, its symbols from the previous file are kept.
"""
import csv
import re
from io import StringIO
from pathlib import Path

import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
OUT = HERE / "stocks_universe.csv"
UA = {"User-Agent": "Mozilla/5.0 (market-prices-feed; weekly index list refresh)"}

# name, url, candidate ticker columns, candidate name columns, suffix, currency, index label
SOURCES = [
    ("S&P 400", "https://en.wikipedia.org/wiki/List_of_S%26P_400_companies", ["Symbol", "Ticker symbol", "Ticker"], ["Security", "Company"], "", "USD"),
    ("S&P 600", "https://en.wikipedia.org/wiki/List_of_S%26P_600_companies", ["Symbol", "Ticker symbol", "Ticker"], ["Security", "Company"], "", "USD"),
    ("Nasdaq-100", "https://en.wikipedia.org/wiki/Nasdaq-100", ["Ticker", "Symbol"], ["Company", "Security"], "", "USD"),
    ("FTSE 100", "https://en.wikipedia.org/wiki/FTSE_100_Index", ["Ticker", "EPIC"], ["Company"], ".L", "GBp"),
    ("DAX", "https://en.wikipedia.org/wiki/DAX", ["Ticker", "Ticker symbol"], ["Company"], ".DE", "EUR"),
    ("CAC 40", "https://en.wikipedia.org/wiki/CAC_40", ["Ticker", "Ticker symbol"], ["Company"], ".PA", "EUR"),
    ("Nikkei 225", "https://en.wikipedia.org/wiki/Nikkei_225", ["Code", "Ticker", "Symbol"], ["Company", "Company name"], ".T", "JPY"),
    ("Nifty 50", "https://en.wikipedia.org/wiki/NIFTY_50", ["Symbol", "Ticker"], ["Company name", "Company"], ".NS", "INR"),
]


def pick(cols, wanted):
    for w in wanted:
        for c in cols:
            if str(c).strip().lower() == w.lower():
                return c
    return None


def to_yahoo(raw, suffix):
    t = re.sub(r"\[.*?\]", "", str(raw)).strip().upper()
    t = t.split(":")[-1].strip()                      # "NYSE: ABC" -> "ABC"
    if t.endswith(".0"):                               # numeric codes read as floats
        t = t[:-2]
    if not t or t == "NAN" or " " in t:
        return None
    if suffix and t.endswith(suffix):
        t = t[: -len(suffix)]
    elif suffix in (".DE", ".PA") and "." in t:        # "ADS.DE" style already suffixed differently
        t = t.split(".")[0]
    t = t.rstrip(".").replace(".", "-")               # BRK.B -> BRK-B, BT.A -> BT-A
    return t + suffix


def fetch(label, url, tick_cols, name_cols, suffix, cur):
    html = requests.get(url, headers=UA, timeout=30).text
    for table in pd.read_html(StringIO(html)):
        tc, nc = pick(table.columns, tick_cols), pick(table.columns, name_cols)
        if tc is not None and len(table) >= 25:
            rows = []
            for _, r in table.iterrows():
                sym = to_yahoo(r[tc], suffix)
                if sym:
                    rows.append([sym, str(r[nc]).strip() if nc is not None else sym, "Stock", cur, 1, label])
            return rows
    raise ValueError("no constituent table found")


def main():
    previous = {}
    if OUT.exists():
        for r in csv.DictReader(open(OUT, encoding="utf-8")):
            previous.setdefault(r.get("Index", ""), []).append(
                [r["Symbol"], r["Name"], r["Type"], r["Currency"], r["Multiplier"], r.get("Index", "")])
    out, seen = [], set()
    for label, *spec in SOURCES:
        try:
            rows = fetch(label, *spec)
            print(f"{label}: {len(rows)} symbols")
        except Exception as e:
            rows = previous.get(label, [])
            print(f"{label}: FAILED ({e}) - keeping {len(rows)} from last week")
        for r in rows:
            if r[0] not in seen:
                seen.add(r[0]); out.append(r)
    if len(out) < 300:
        raise SystemExit(f"Only {len(out)} stocks found - keeping previous file")
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Symbol", "Name", "Type", "Currency", "Multiplier", "Index"])
        w.writerows(out)
    print(f"Wrote {len(out)} stocks to {OUT.name}")


if __name__ == "__main__":
    main()

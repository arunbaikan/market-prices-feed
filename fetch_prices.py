"""Fetch delayed prices for every symbol in symbols.csv and write prices.csv.

Data source: Yahoo Finance via the yfinance library (free, delayed ~15 min,
unofficial). Symbols use Yahoo format:
  stocks AAPL, SAP.DE | ETFs SPY | futures GC=F | FX EURUSD=X | index ^GSPC
  options OCC style: AAPL270115C00250000 (AAPL, 2027-01-15, Call, strike 250)
"""
import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yfinance as yf

HERE = Path(__file__).resolve().parent
SYMBOLS_FILE = HERE / "symbols.csv"          # client's own list (always first)
UNIVERSE_FILES = [HERE / "universe.csv", HERE / "stocks_universe.csv", HERE / "options_universe.csv"]  # wider market list
BATCH = 150
OUTPUT_FILE = HERE / "prices.csv"
COLUMNS = ["Symbol", "Name", "Type", "Currency", "Multiplier", "Bloomberg", "Source", "Last", "PrevClose",
           "Change", "ChangePct", "DayHigh", "DayLow", "Volume", "PriceDate", "UpdatedUTC", "Status", "List"]


def load_symbols(path=SYMBOLS_FILE):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("Symbol") or "").strip()]
    for r in rows:
        r["Symbol"] = r["Symbol"].strip()
    return rows


def download(tickers):
    """Daily bars for the last few days (today's bar updates intraday), in batches."""
    import time
    parts = []
    for i in range(0, len(tickers), BATCH):
        chunk = tickers[i:i + BATCH]
        try:
            df = yf.download(chunk, period="7d", interval="1d", group_by="ticker",
                             auto_adjust=False, threads=True, progress=False)
            if df is not None and not df.empty:
                if not isinstance(df.columns, pd.MultiIndex):  # single-ticker batch
                    df = pd.concat({chunk[0]: df}, axis=1)
                parts.append(df)
        except Exception as e:
            print(f"batch {i // BATCH + 1} failed: {e}")
        time.sleep(1)
    return pd.concat(parts, axis=1) if parts else pd.DataFrame()


def load_all():
    """Client symbols first, then universe files; duplicates skipped."""
    rows, seen = [], set()
    for r in load_symbols():
        r["List"] = "Client"; rows.append(r); seen.add(r["Symbol"])
    for p in UNIVERSE_FILES:
        if p.exists():
            for r in load_symbols(p):
                if r["Symbol"] not in seen:
                    r["List"] = "Market"; rows.append(r); seen.add(r["Symbol"])
    return rows


def bars_for(data, ticker):
    if data is None or data.empty:
        return None
    df = data
    if isinstance(df.columns, pd.MultiIndex):
        if ticker in df.columns.get_level_values(0):
            df = df[ticker]
        elif ticker in df.columns.get_level_values(-1):
            df = df.xs(ticker, axis=1, level=-1)
        else:
            return None
    df = df.dropna(subset=["Close"]) if "Close" in df else None
    return df if df is not None and not df.empty else None


def build_rows(symbols, data):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    out = []
    for s in symbols:
        row = {k: "" for k in COLUMNS}
        row.update(List=s.get("List", ""), Symbol=s["Symbol"], Name=s.get("Name", ""), Type=s.get("Type", ""),
                   Currency=s.get("Currency", ""), Multiplier=s.get("Multiplier", ""),
                   Bloomberg=s.get("Bloomberg", ""), UpdatedUTC=now)
        df, status, source = bars_for(data, s["Symbol"]), "OK", s["Symbol"]
        fb = (s.get("Fallback") or "").strip()
        if df is None and fb:
            df, source = bars_for(data, fb), fb
            status = "OK - front month" if fb.endswith("=F") else "PROXY - cash index"
        row["Source"] = source if df is not None else ""
        if df is None:
            row["Status"] = "NO DATA"
        else:
            last = float(df["Close"].iloc[-1])
            prev = float(df["Close"].iloc[-2]) if len(df) > 1 else None
            row.update(Last=round(last, 6),
                       DayHigh=round(float(df["High"].iloc[-1]), 6),
                       DayLow=round(float(df["Low"].iloc[-1]), 6),
                       Volume=(int(df["Volume"].iloc[-1]) if "Volume" in df and pd.notna(df["Volume"].iloc[-1]) else ""),
                       PriceDate=df.index[-1].strftime("%Y-%m-%d"),
                       Status=status)
            if prev:
                row.update(PrevClose=round(prev, 6), Change=round(last - prev, 6),
                           ChangePct=round((last - prev) / prev * 100, 4))
        out.append(row)
    return out


def write_csv(rows, path=OUTPUT_FILE):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)


def main():
    symbols = load_all()
    if not symbols:
        sys.exit("symbols.csv has no symbols")
    tickers = {s["Symbol"] for s in symbols} | {s["Fallback"].strip() for s in symbols if (s.get("Fallback") or "").strip()}
    data = download(sorted(tickers))
    rows = build_rows(symbols, data)
    write_csv(rows)
    ok = sum(r["Status"].startswith(("OK", "PROXY")) for r in rows)
    print(f"Wrote {len(rows)} rows ({ok} OK) to {OUTPUT_FILE.name}")
    for r in rows:
        if r["Status"] != "OK" and (r["List"] == "Client" or r["Status"] == "NO DATA"):
            print(f"  {r['Status']}: {r['Symbol']} -> {r['Source']}")
    if ok == 0:
        sys.exit("No prices fetched - Yahoo may be blocking or symbols are wrong")


if __name__ == "__main__":
    main()

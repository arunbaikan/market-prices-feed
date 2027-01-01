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

from catalog import bloomberg_for, currency_for, from_request, generate_futures, generic_future

HERE = Path(__file__).resolve().parent
SYMBOLS_FILE = HERE / "symbols.csv"          # client's own list (always first)
REQUESTS_FILE = HERE / "requests.csv"        # tickers typed in Excel that were not in the feed
UNIVERSE_FILES = [HERE / "universe.csv", HERE / "stocks_universe.csv", HERE / "options_universe.csv"]  # wider market list
BATCH = 150
OUTPUT_FILE = HERE / "prices.csv"
COLUMNS = ["Symbol", "Name", "Type", "Currency", "FXtoUSD", "Multiplier", "Bloomberg", "Source", "Last", "PrevClose",
           "Change", "ChangePct", "DayHigh", "DayLow", "Volume", "PriceDate", "UpdatedUTC", "Status", "List"]


def load_symbols(path=SYMBOLS_FILE):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("Symbol") or "").strip()]
    for r in rows:
        r["Symbol"] = r["Symbol"].strip()
    return rows


def _batch(chunk):
    df = yf.download(chunk, period="7d", interval="1d", group_by="ticker",
                     auto_adjust=False, threads=True, progress=False)
    if df is None or df.empty:
        return None
    if not isinstance(df.columns, pd.MultiIndex):  # single-ticker batch
        df = pd.concat({chunk[0]: df}, axis=1)
    return df


def _got(df):
    """Tickers in a downloaded frame that actually have a Close price."""
    if df is None or df.empty:
        return set()
    return {t for t in df.columns.get_level_values(0).unique()
            if "Close" in df[t] and df[t]["Close"].notna().any()}


def download(tickers, priority=()):
    """Daily bars for the last few days (today's bar updates intraday).

    Priority tickers (the client's) go first in their own batch. Tickers that come
    back empty are retried in smaller batches after a pause, because Yahoo often
    drops whole batches when it is busy.
    """
    import time
    first = [t for t in tickers if t in set(priority)]
    rest = [t for t in tickers if t not in set(priority)]
    parts, have = [], set()
    plan = [first[i:i + 60] for i in range(0, len(first), 60)] + \
           [rest[i:i + BATCH] for i in range(0, len(rest), BATCH)]
    for attempt, size, pause in ((0, None, 1), (1, 40, 5), (2, 15, 10)):
        if attempt:
            missing = [t for t in tickers if t not in have]
            if not missing:
                break
            time.sleep(pause)
            plan = [missing[i:i + size] for i in range(0, len(missing), size)]
            print(f"retry {attempt}: {len(missing)} tickers in batches of {size}")
        for chunk in plan:
            try:
                df = _batch(chunk)
                got = _got(df) - have
                if got:
                    parts.append(df[sorted(got)] if isinstance(df.columns, pd.MultiIndex) else df)
                    have |= got
            except Exception as e:
                print(f"batch of {len(chunk)} failed: {e}")
            time.sleep(1)
    return pd.concat(parts, axis=1) if parts else pd.DataFrame()


def load_previous(path=OUTPUT_FILE):
    """Last published prices, used to fill symbols that fail this run."""
    try:
        with open(path, newline="", encoding="utf-8") as f:
            return {r["Symbol"]: r for r in csv.DictReader(f) if r.get("Last")}
    except (OSError, KeyError):
        return {}


extra_bbg = {}


def load_requests(path=REQUESTS_FILE):
    """Ticker requests downloaded from the request service (one per line, header optional)."""
    try:
        with open(path, newline="", encoding="utf-8") as f:
            if not f.readline().strip().strip('"').lower().startswith("ticker"):
                return []                              # not the request list (e.g. an error page)
            out = []
            for row in csv.reader(f):
                if row and row[-1].strip() and row[-1].strip().lower() != "ticker":
                    out.append(row[-1].strip())
            return out[-500:]
    except OSError:
        return []


_search_cache = {}


def search_symbol(text):
    """Look a typed name or ticker up on Yahoo; returns a feed row for the best match, or None."""
    q = " ".join(str(text).split())
    if not q or len(q) > 40:
        return None
    if q in _search_cache:
        return dict(_search_cache[q]) if _search_cache[q] else None
    hit = None
    try:
        quotes = yf.Search(q, max_results=8, news_count=0).quotes
        kinds = ("EQUITY", "ETF", "FUTURE", "INDEX", "CURRENCY", "MUTUALFUND", "CRYPTOCURRENCY")
        for x in quotes:
            if x.get("quoteType") in kinds and x.get("symbol"):
                typ = {"EQUITY": "Stock", "ETF": "ETF", "FUTURE": "Future", "INDEX": "Index",
                       "CURRENCY": "Currency", "CRYPTOCURRENCY": "Crypto"}.get(x["quoteType"], "Stock")
                hit = {"Symbol": x["symbol"], "Name": x.get("longname") or x.get("shortname") or q,
                       "Type": typ, "Currency": currency_for(x["symbol"]), "Multiplier": 1, "Bloomberg": q, "Found": "search"}
                break
    except Exception as e:
        print(f"search failed for {q!r}: {e}")
    _search_cache[q] = hit
    return dict(hit) if hit else None


def load_all(only_requests=None):
    """Client symbols first, then requests, then the market lists; duplicates skipped.

    only_requests: build rows for just these typed tickers (quick mode)."""
    rows, seen = [], set()
    if only_requests is not None:
        for t in only_requests:
            r = from_request(t) or search_symbol(t)
            if r:
                r["List"] = "Requested"
                if not (r.get("Bloomberg") or "").strip():
                    r["Bloomberg"] = " ".join(t.split())
                if r["Symbol"] not in seen:
                    rows.append(r); seen.add(r["Symbol"])
            elif t.strip() and len(t) <= 40:
                bad = " ".join(t.split())
                if bad not in seen:
                    rows.append({"Symbol": bad, "Name": bad, "Type": "", "Currency": "", "Bloomberg": bad,
                                 "List": "Requested", "Unrecognised": True}); seen.add(bad)
        return rows
    for r in load_symbols():
        r["List"] = "Client"; rows.append(r); seen.add(r["Symbol"])
    for t in load_requests():                         # tickers the client typed that weren't in the feed
        r = from_request(t)
        if r is None:
            r = search_symbol(t)                       # a company name, or a ticker in an unknown format
        if r and r["Symbol"] not in seen:
            r["List"] = "Requested"; rows.append(r); seen.add(r["Symbol"])
        elif r is None and t.strip() and len(t) <= 40:
            bad = " ".join(t.split())
            if bad not in seen:
                rows.append({"Symbol": bad, "Name": bad, "Type": "", "Currency": "", "Bloomberg": bad,
                             "List": "Requested", "Unrecognised": True}); seen.add(bad)
        elif r and r.get("Bloomberg"):
            # already in the feed under another spelling: remember the typed form too
            extra_bbg.setdefault(r["Symbol"], set()).add(r["Bloomberg"])
    for r in generate_futures():                      # next contract months for ~65 futures roots
        if r["Symbol"] not in seen:
            r["List"] = "Market"; rows.append(r); seen.add(r["Symbol"])
    for p in UNIVERSE_FILES:
        if p.exists():
            for r in load_symbols(p):
                if r["Symbol"] not in seen:
                    r["List"] = "Market"; rows.append(r); seen.add(r["Symbol"])
    for r in rows:                                    # Bloomberg-style ticker so Excel accepts either form
        if not (r.get("Bloomberg") or "").strip():
            r["Bloomberg"] = bloomberg_for(r["Symbol"], r.get("Type", ""))
    return rows


import re

MONTHS = "FGHJKMNQUVXZ"
# Contract months that trade actively, per root. Anything not listed rolls quarterly (H M U Z).
CYCLES = {
    "CL": MONTHS, "NG": MONTHS, "QM": MONTHS, "MCL": MONTHS, "BZ": MONTHS, "HO": MONTHS, "RB": MONTHS,
    "GC": "GJMQVZ", "MGC": "GJMQVZ",
    "SI": "HKNUZ", "SIL": "HKNUZ", "HG": "HKNUZ", "ZC": "HKNUZ", "ZW": "HKNUZ", "KE": "HKNUZ",
    "ZS": "FHKNQUX", "PL": "FJNV",
}
ROLL_EXCHANGES = {"CME", "CBT", "NYM", "CMX", "NYB"}
STALE_DAYS = 3   # roll when the next contract has prices at least this many days newer


def next_contracts(symbol, n=2):
    """ESZ26.CME -> ['ESH27.CME', 'ESM27.CME'] (only for US exchanges Yahoo carries)."""
    m = re.fullmatch(r"([A-Z0-9]+?)([FGHJKMNQUVXZ])(\d{2})\.([A-Z]+)", symbol)
    if not m or m.group(4) not in ROLL_EXCHANGES:
        return []
    root, mon, yy, exch = m.group(1), m.group(2), int(m.group(3)), m.group(4)
    cycle = CYCLES.get(root, "HMUZ")
    out, i, y = [], MONTHS.index(mon), yy
    while len(out) < n:
        i += 1
        if i == 12:
            i, y = 0, y + 1
        if MONTHS[i] in cycle:
            out.append(f"{root}{MONTHS[i]}{y:02d}.{exch}")
    return out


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


# ---------------------------------------------------------------- FX to USD
FX_CCYS = ["EUR", "GBP", "CHF", "SEK", "NOK", "DKK", "JPY", "HKD", "INR", "CAD", "AUD", "NZD",
           "SGD", "CNH", "MXN", "ZAR", "TRY"]


def fx_tickers():
    """Both directions for each currency; whichever Yahoo prices is used."""
    return [f"{c}USD=X" for c in FX_CCYS] + [f"USD{c}=X" for c in FX_CCYS]


def fx_rates(data):
    """Currency -> USD value of 1 unit (GBp = pence, so 1/100 of GBP)."""
    rates = {"USD": 1.0}
    for c in FX_CCYS:
        direct, inverse = bars_for(data, f"{c}USD=X"), bars_for(data, f"USD{c}=X")
        if direct is not None and float(direct["Close"].iloc[-1]) > 0:
            rates[c] = float(direct["Close"].iloc[-1])
        elif inverse is not None and float(inverse["Close"].iloc[-1]) > 0:
            rates[c] = 1.0 / float(inverse["Close"].iloc[-1])
    if "GBP" in rates:
        rates["GBp"] = rates["GBP"] / 100
        rates["GBX"] = rates["GBP"] / 100
    return rates


def build_rows(symbols, data):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    out = []
    for s in symbols:
        row = {k: "" for k in COLUMNS}
        row.update(List=s.get("List", ""), Symbol=s["Symbol"], Name=s.get("Name", ""), Type=s.get("Type", ""),
                   Currency=s.get("Currency", ""), Multiplier=s.get("Multiplier", ""),
                   Bloomberg=s.get("Bloomberg", ""), UpdatedUTC=now)
        df, status, source = bars_for(data, s["Symbol"]), "OK", s["Symbol"]
        # Automatic roll: if a later contract has clearly newer prices, the listed one has expired.
        for nxt in next_contracts(s["Symbol"]) if s.get("Type") == "Future" else []:
            ndf = bars_for(data, nxt)
            if ndf is not None and (df is None or (ndf.index[-1] - df.index[-1]).days >= STALE_DAYS):
                df, source, status = ndf, nxt, f"ROLLED to {nxt.split('.')[0]}"
                break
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


def read_rows(path=OUTPUT_FILE):
    try:
        with open(path, newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except OSError:
        return []


def new_requests(prev_rows):
    """Typed tickers not yet in the published file (matched on symbol or Bloomberg text)."""
    have = set()
    for r in prev_rows:
        have.add((r.get("Symbol") or "").strip().upper())
        have.add(" ".join((r.get("Bloomberg") or "").split()).upper())
    out, seen = [], set()
    for t in load_requests():
        k = " ".join(t.split()).upper()
        if k and k not in have and k not in seen:
            seen.add(k)
            out.append(" ".join(t.split()))
    return out


def main(quick=False):
    prev_rows = read_rows() if quick else []
    if quick:
        todo = new_requests(prev_rows)
        if not todo:
            sys.exit(3)                                # nothing new: caller skips publishing
        print(f"quick: pricing {len(todo)} new request(s): {todo}")
        symbols = load_all(only_requests=todo)
    else:
        symbols = load_all()
    if not symbols:
        sys.exit(3 if quick else "symbols.csv has no symbols")
    tickers = {s["Symbol"] for s in symbols if not s.get("Unrecognised")} | {s["Fallback"].strip() for s in symbols if (s.get("Fallback") or "").strip()}
    tickers |= {n for s in symbols if s.get("Type") == "Future" for n in next_contracts(s["Symbol"])}
    priority = {s["Symbol"] for s in symbols if s.get("List") in ("Client", "Requested")}
    priority |= {s["Fallback"].strip() for s in symbols if s.get("List") == "Client" and (s.get("Fallback") or "").strip()}
    priority |= {n for s in symbols if s.get("List") == "Client" and s.get("Type") == "Future" for n in next_contracts(s["Symbol"])}
    previous = load_previous()
    tickers |= set(fx_tickers())
    priority |= set(fx_tickers())
    data = download(sorted(tickers), priority)
    rows = build_rows(symbols, data)
    rates = fx_rates(data)
    print(f"FX to USD: {len(rates)} currencies")
    for r in rows:
        c = (r.get("Currency") or "").strip() or ("USD" if r.get("Type") in ("Future", "Option", "Stock", "ETF") else "")
        r["FXtoUSD"] = round(rates[c], 8) if c in rates else ""
    # Old (rolled-from) client symbols keep working in existing spreadsheets: same prices, marked as rolled.
    aliases = []
    for s, r in zip(symbols, rows):
        prev = (s.get("Previous") or "").strip()
        if s.get("List") == "Client" and prev:
            a = dict(r, Symbol=prev, List="Client (old symbol)")
            if a["Status"] == "OK":
                a["Status"] = f"ROLLED to {r['Source'].split('.')[0]}"
            aliases.append(a)
    rows = rows[:len([s for s in symbols if s.get("List") == "Client"])] + aliases + rows[len([s for s in symbols if s.get("List") == "Client"]):]
    retry = [r for r in rows if r["List"] == "Requested" and r["Status"] == "NO DATA"]
    found = {}
    for r in retry:
        typed = r["Symbol"]
        m = re.fullmatch(r"([A-Z]{1,3}) ?(\d{1,2})", typed.upper())
        if m:                                          # plain "GC1" / "CL2": a Bloomberg generic future
            g = generic_future(m.group(1), int(m.group(2)))
            if g:
                found[typed] = dict(g, Bloomberg=r.get("Bloomberg") or typed)
                continue
        hit = search_symbol(r.get("Bloomberg") or r["Symbol"])
        if hit and hit["Symbol"] != r["Symbol"]:
            found[r["Symbol"]] = hit
    if found:
        extra = download(sorted({h["Symbol"] for h in found.values()}))
        for r in retry:
            h = found.get(r["Symbol"])
            if not h:
                continue
            fixed = build_rows([dict(h, List="Requested", Bloomberg=r.get("Bloomberg") or r["Symbol"])], extra)[0]
            if fixed["Status"] != "NO DATA":
                typed = r["Symbol"]
                r.update(fixed)
                r["Symbol"] = typed                        # keep what the client typed so Excel finds it
                r["Source"] = h["Symbol"]
                r["FXtoUSD"] = round(rates[h["Currency"]], 8) if h.get("Currency") in rates else ""
    # Keep the last good price for anything that failed this run, clearly marked.
    for r in rows:
        old = previous.get(r["Symbol"])
        if r["Status"] == "NO DATA" and old:
            keep = {k: old.get(k, "") for k in ("Source", "Last", "PrevClose", "Change", "ChangePct",
                                                 "DayHigh", "DayLow", "Volume", "PriceDate")}
            r.update(keep, Status=f"STALE - last good {old.get('UpdatedUTC', '')[:16]} UTC")
    for r in rows:
        if r["List"] == "Requested" and r["Status"] == "NO DATA":
            r["Status"] = "NOT AVAILABLE in free data"
    unrecognised = {s_["Symbol"] for s_ in symbols if s_.get("Unrecognised")}
    for r in rows:
        if r["List"] == "Requested" and r["Symbol"] in unrecognised:
            r["Status"] = "NOT RECOGNISED - check ticker"
    # typed spellings of symbols that were already in the feed: add alias rows so Excel finds them
    for r in list(rows):
        for b in extra_bbg.get(r["Symbol"], ()):
            if b != r.get("Bloomberg"):
                rows.append(dict(r, Bloomberg=b, List="Requested (alias)"))
    if quick:
        rows = prev_rows + rows                        # new requests appended to the last full refresh
        for r in rows:
            for k in COLUMNS:
                r.setdefault(k, "")
        write_csv([{k: r.get(k, "") for k in COLUMNS} for r in rows])
        for r in rows[len(prev_rows):]:
            print(f"  {r['Symbol']} -> {r['Source']} {r['Last']} {r['Status']}")
        return
    write_csv(rows)
    ok = sum(r["Status"].startswith(("OK", "PROXY", "ROLLED")) for r in rows)
    stale = sum(r["Status"].startswith("STALE") for r in rows)
    print(f"{stale} rows kept from the previous run (STALE)")
    print(f"Wrote {len(rows)} rows ({ok} OK) to {OUTPUT_FILE.name}")
    for r in rows:
        if r["List"] == "Client" and r["Status"] != "OK":
            print(f"  {r['Status']}: {r['Symbol']} -> {r['Source']}")
    if ok == 0:
        sys.exit("No prices fetched - Yahoo may be blocking or symbols are wrong")


if __name__ == "__main__":
    main(quick="--quick" in sys.argv)

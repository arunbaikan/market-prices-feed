# Market Prices Feed → Excel

Free, delayed (~15 min) prices for US/EU stocks, ETFs, futures, options, FX and indices,
delivered into Excel with no broker account, no gateway and no software on the client's PC.

```
GitHub Actions (every ~10 min) ──> fetch_prices.py (Yahoo via yfinance)
        └─> prices.csv on the "data" branch
                 └─> Excel Power Query (refresh on open + every 5 min) ──> Positions sheet
```

## Files
| File | What it does |
|---|---|
| `catalog.py` | Futures catalog: the next 4 contract months for ~65 US futures roots (moves forward automatically), plus Bloomberg-style tickers for every row |
| `symbols.csv` | The client's own instruments (always listed first, `List` = Client). **Edit this to add/remove client symbols.** |
| `universe.csv` | Wider market list (`List` = Market): S&P 500 + other active US stocks, major ETFs, Europe/UK large caps, ~57 front-month futures, indices, FX |
| `options_universe.csv` | Most-traded options (top volume, next 2 expiries) on 30 active underlyings — rebuilt every Monday by `build_options.py` |
| `fetch_prices.py` | Downloads prices and writes `prices.csv` |
| `.github/workflows/update-prices.yml` | Runs the script every 10 min and publishes to the `data` branch |
| `Client_Prices.xlsx` | Excel template: Positions (client view), Prices (auto-filled), Setup (instructions) |

## One-time setup
1. Create a **public** GitHub repo named `market-prices-feed` (public so Excel can read the CSV without a login;
   only symbols and prices are published — never put quantities or client names in this repo).
2. Upload these files (keep the `.github/workflows` folder path).
3. Repo → **Settings → Actions → General → Workflow permissions → Read and write** → Save.
4. **Actions** tab → enable workflows → *Update prices* → **Run workflow**.
   After ~1 min a `data` branch appears containing `prices.csv`.
5. Check: https://raw.githubusercontent.com/arunbaikan/market-prices-feed/data/prices.csv
   (if your repo name/user differs, update the URL in the Power Query code in the Setup sheet).
6. Open `Client_Prices.xlsx` and follow the **Setup** sheet (≈3 min, Power Query).

## Symbol formats (Yahoo)
- Stocks `AAPL`, Europe `SAP.DE`, `ASML.AS`, `NESN.SW`, `SHEL.L`
- Futures (front month) `ES=F`, `NQ=F`, `GC=F`, `SI=F`, `CL=F`, `NG=F`, `ZC=F`
- FX `EURUSD=X`, `USDINR=X` · Index `^GSPC`, `^NDX`
- Options (OCC): `AAPL270115C00250000` = AAPL · 2027-01-15 · Call · strike 250.000

## Notes / limits
- Yahoo data is unofficial and free, aimed at personal use; it can occasionally break or be rate-limited.
  If the Action starts failing with "No prices fetched", re-run it; if it persists, update yfinance
  (`requirements.txt`) or switch to a paid feed.
- GitHub may delay scheduled runs by a few minutes. Scheduled workflows pause after 60 days without
  repo activity — GitHub emails you; click "Enable" in the Actions tab to resume.
- Raw GitHub files are cached ~5 min, so total lag is typically 15–30 min.

## Using new tickers in Excel
Type either the feed symbol (`ESH27.CME`, `AAPL`, `RELIANCE.NS`) or the Bloomberg ticker
(`ESH7 Index`, `C H7 Comdty`, `AAPL US Equity`, `NVDA US 02/19/27 C170 Equity`) in column A of Positions.
Leave Multiplier blank to use the feed's contract size. Anything showing NOT IN FEED needs adding to `symbols.csv`.

## Automatic requests for new tickers
`request_service.gs` is a Google Apps Script web app. Put its /exec URL in `requests_source.txt` (one line)
and in the Excel Setup sheet (cell C2). Any ticker typed on Positions that is not in the feed is sent to it;
the feed reads the request list every 10 minutes, converts Bloomberg-style tickers, and prices them.
Excel shows UPDATING meanwhile; NOT RECOGNISED = ticker format not understood; NOT AVAILABLE = not in the free data.

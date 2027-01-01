"""Futures catalog and Bloomberg ticker helpers.

generate_futures() lists the next few contract months for every root below, so a
new contract the client starts trading is usually already in the feed. The list
moves forward by itself as months pass. bloomberg_for() gives the Bloomberg-style
ticker for any feed symbol, so the spreadsheet accepts either form.
"""
import re
from datetime import date

MONTHS = "FGHJKMNQUVXZ"
MONTH_NAMES = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
ALL = MONTHS
QTR = "HMUZ"

# Yahoo root: (exchange, active months, multiplier, name, Bloomberg root, Bloomberg key, currency)
ROOTS = {
    # Equity index
    "ES": ("CME", QTR, 50, "E-mini S&P 500", "ES", "Index"),
    "NQ": ("CME", QTR, 20, "E-mini Nasdaq 100", "NQ", "Index"),
    "RTY": ("CME", QTR, 50, "E-mini Russell 2000", "RTY", "Index"),
    "YM": ("CBT", QTR, 5, "E-mini Dow", "DM", "Index"),
    "MES": ("CME", QTR, 5, "Micro E-mini S&P 500", "", ""),
    "MNQ": ("CME", QTR, 2, "Micro E-mini Nasdaq 100", "", ""),
    "M2K": ("CME", QTR, 5, "Micro E-mini Russell", "", ""),
    "MYM": ("CBT", QTR, 0.5, "Micro E-mini Dow", "", ""),
    "EMD": ("CME", QTR, 100, "E-mini S&P MidCap 400", "FA", "Index"),
    "NKD": ("CME", QTR, 5, "Nikkei 225 (CME, USD)", "NX", "Index"),
    "MFS": ("NYB", QTR, 50, "MSCI EAFE", "MFS", "Index"),
    "MME": ("NYB", QTR, 50, "MSCI Emerging Markets", "MES", "Index"),
    "FNG": ("NYB", QTR, 5, "NYSE FANG+", "FNS", "Index"),
    "XAE": ("CME", QTR, 100, "E-mini Energy Select", "IXP", "Index"),
    "XAK": ("CME", QTR, 100, "E-mini Technology Select", "IXT", "Index"),
    "XAU": ("CME", QTR, 100, "E-mini Utilities Select", "IXS", "Index"),
    "XAP": ("CME", QTR, 100, "E-mini Cons Staples Select", "IXR", "Index"),
    "XAB": ("CME", QTR, 100, "E-mini Materials Select", "IXD", "Index"),
    "XAI": ("CME", QTR, 100, "E-mini Industrials Select", "IXI", "Index"),
    "XAV": ("CME", QTR, 100, "E-mini Health Care Select", "IXC", "Index"),
    "XAZ": ("CME", QTR, 250, "E-mini Comm Services Select", "XAS", "Index"),
    "XAR": ("CME", QTR, 250, "E-mini Real Estate Select", "XAR", "Index"),
    "XAF": ("CME", QTR, 250, "E-mini Financial Select", "IXA", "Index"),
    "XAY": ("CME", QTR, 100, "E-mini Cons Discret Select", "IXY", "Index"),
    # Rates
    "ZT": ("CBT", QTR, 2000, "US 2Y T-Note", "TU", "Comdty"),
    "ZF": ("CBT", QTR, 1000, "US 5Y T-Note", "FV", "Comdty"),
    "ZN": ("CBT", QTR, 1000, "US 10Y T-Note", "TY", "Comdty"),
    "TN": ("CBT", QTR, 1000, "US Ultra 10Y", "UXY", "Comdty"),
    "ZB": ("CBT", QTR, 1000, "US T-Bond", "US", "Comdty"),
    "UB": ("CBT", QTR, 1000, "US Ultra Bond", "WN", "Comdty"),
    # Metals
    "GC": ("CMX", "GJMQVZ", 100, "Gold 100 oz", "GC", "Comdty"),
    "MGC": ("CMX", "GJMQVZ", 10, "Micro Gold", "", ""),
    "SI": ("CMX", "HKNUZ", 5000, "Silver", "SI", "Comdty"),
    "HG": ("CMX", "HKNUZ", 25000, "Copper (USD/lb)", "HG", "Comdty"),
    "PL": ("NYM", "FJNV", 50, "Platinum", "PL", "Comdty"),
    "PA": ("NYM", QTR, 100, "Palladium", "PA", "Comdty"),
    # Energy
    "CL": ("NYM", ALL, 1000, "WTI Crude", "CL", "Comdty"),
    "MCL": ("NYM", ALL, 100, "Micro WTI Crude", "", ""),
    "NG": ("NYM", ALL, 10000, "Natural Gas", "NG", "Comdty"),
    "HO": ("NYM", ALL, 42000, "Heating Oil (USD/gal)", "HO", "Comdty"),
    "RB": ("NYM", ALL, 42000, "RBOB Gasoline (USD/gal)", "XB", "Comdty"),
    "BZ": ("NYM", ALL, 1000, "Brent Crude (NYMEX)", "", ""),
    # Grains (prices in cents/bushel; multiplier converts to USD)
    "ZC": ("CBT", "HKNUZ", 50, "Corn (cents/bu)", "C", "Comdty"),
    "ZW": ("CBT", "HKNUZ", 50, "Wheat (cents/bu)", "W", "Comdty"),
    "KE": ("CBT", "HKNUZ", 50, "KC HRW Wheat (cents/bu)", "KW", "Comdty"),
    "ZS": ("CBT", "FHKNQUX", 50, "Soybeans (cents/bu)", "S", "Comdty"),
    "ZM": ("CBT", "FHKNQUVZ", 100, "Soybean Meal", "SM", "Comdty"),
    "ZL": ("CBT", "FHKNQUVZ", 600, "Soybean Oil (cents/lb)", "BO", "Comdty"),
    # Livestock (cents/lb)
    "LE": ("CME", "GJMQVZ", 400, "Live Cattle (cents/lb)", "LC", "Comdty"),
    "GF": ("CME", "FHJKQUVX", 500, "Feeder Cattle (cents/lb)", "FC", "Comdty"),
    "HE": ("CME", "GJKMNQVZ", 400, "Lean Hogs (cents/lb)", "LH", "Comdty"),
    # Softs (ICE US)
    "KC": ("NYB", "HKNUZ", 375, "Coffee (cents/lb)", "KC", "Comdty"),
    "SB": ("NYB", "HKNV", 1120, "Sugar #11 (cents/lb)", "SB", "Comdty"),
    "CC": ("NYB", "HKNUZ", 10, "Cocoa", "CC", "Comdty"),
    "CT": ("NYB", "HKNVZ", 500, "Cotton (cents/lb)", "CT", "Comdty"),
    # FX and dollar index
    "6E": ("CME", QTR, 125000, "Euro FX", "EC", "Curncy"),
    "6B": ("CME", QTR, 62500, "British Pound", "BP", "Curncy"),
    "6J": ("CME", QTR, 12500000, "Japanese Yen", "JY", "Curncy"),
    "6A": ("CME", QTR, 100000, "Australian Dollar", "AD", "Curncy"),
    "6C": ("CME", QTR, 100000, "Canadian Dollar", "CD", "Curncy"),
    "6S": ("CME", QTR, 125000, "Swiss Franc", "SF", "Curncy"),
    "6N": ("CME", QTR, 100000, "New Zealand Dollar", "NV", "Curncy"),
    "6M": ("CME", QTR, 500000, "Mexican Peso", "PE", "Curncy"),
    "DX": ("NYB", QTR, 1000, "US Dollar Index", "DX", "Curncy"),
    # Crypto
    "BTC": ("CME", ALL, 5, "Bitcoin (CME)", "", ""),
    "ETH": ("CME", ALL, 50, "Ether (CME)", "", ""),
}
CONTRACTS_AHEAD = 3


def futures_bbg(root, month_code, yy):
    spec = ROOTS.get(root)
    if not spec or not spec[4]:
        return ""
    b = spec[4] if len(spec[4]) > 1 else spec[4] + " "
    return f"{b}{month_code}{yy % 10} {spec[5]}"


def generate_futures(today=None, ahead=CONTRACTS_AHEAD):
    """Next `ahead` active contracts per root, starting this month (or next, after the 20th)."""
    today = today or date.today()
    rows = []
    for root, (exch, cycle, mult, name, *_rest) in ROOTS.items():
        m, y = today.month - 1, today.year % 100
        if today.day > 20:
            m += 1
        if cycle == MONTHS:                            # energy/crypto months expire the month before
            m += 1
        n = 0
        while n < ahead:
            if m == 12:
                m, y = 0, y + 1
            code = MONTHS[m]
            if code in cycle:
                rows.append({"Symbol": f"{root}{code}{y:02d}.{exch}",
                             "Name": f"{name} {MONTH_NAMES[m]}{y:02d}",
                             "Type": "Future", "Currency": "USD", "Multiplier": mult,
                             "Bloomberg": futures_bbg(root, code, y)})
                n += 1
            m += 1
    return rows


EXCH_BBG = {"": "US", ".L": "LN", ".DE": "GY", ".PA": "FP", ".AS": "NA", ".MI": "IM", ".MC": "SM",
            ".SW": "SW", ".CO": "DC", ".ST": "SS", ".OL": "NO", ".NS": "IN", ".T": "JT", ".HK": "HK"}


def bloomberg_for(symbol, typ):
    """Best-effort Bloomberg ticker for a feed symbol (blank if unknown)."""
    s = symbol.strip()
    m = re.fullmatch(r"([A-Z]{1,6})(\d{2})(\d{2})(\d{2})([CP])(\d{8})", s)          # OCC option
    if m:
        strike = int(m.group(6)) / 1000
        return f"{m.group(1)} US {m.group(3)}/{m.group(4)}/{m.group(2)} {m.group(5)}{strike:g} Equity"
    m = re.fullmatch(r"([A-Z0-9]+?)([FGHJKMNQUVXZ])(\d{2})\.([A-Z]+)", s)            # dated future
    if m and m.group(1) in ROOTS:
        return futures_bbg(m.group(1), m.group(2), int(m.group(3)))
    if s.endswith("=X"):
        return f"{s[:-2]} Curncy"
    if typ in ("Stock", "ETF"):
        base, dot, suf = s.partition(".")
        code = EXCH_BBG.get(dot + suf if dot else "")
        if code:
            return f"{base.replace('-', '/')} {code} Equity"
    return ""


# ---------------------------------------------------------------- requests
BBG_EXCH = {v: k for k, v in EXCH_BBG.items()}
BBG_FUT = {(spec[4], spec[5]): root for root, spec in ROOTS.items() if spec[4]}


BBG_ROOTS_ANY = {spec[4]: root for root, spec in ROOTS.items() if spec[4]}


def nth_contract(root, n, today=None):
    """n-th active contract (1 = front) for a catalog root, as a feed symbol."""
    today = today or date.today()
    exch, cycle = ROOTS[root][0], ROOTS[root][1]
    m, y = today.month - 1, today.year % 100
    if today.day > 20:
        m += 1
    if cycle == MONTHS:                                # energy/crypto months expire the month before
        m += 1
    k = 0
    while True:
        if m == 12:
            m, y = 0, y + 1
        if MONTHS[m] in cycle:
            k += 1
            if k == n:
                return f"{root}{MONTHS[m]}{y:02d}.{exch}", MONTH_NAMES[m] + f"{y:02d}"
        m += 1


def generic_future(bbg_root, n, today=None):
    root = BBG_ROOTS_ANY.get(bbg_root)
    if not root or not 1 <= n <= 6:
        return None
    if n == 1 and ROOTS[root][4]:
        sym, label = f"{root}=F", "front month"
    else:
        sym, label = nth_contract(root, n, today)
    exch, _c, mult, name = ROOTS[root][:4]
    return {"Symbol": sym, "Type": "Future", "Currency": "USD", "Multiplier": mult,
            "Name": f"{name} ({label})"}


def from_request(text, today=None):
    """Turn a ticker typed in Excel (Bloomberg or feed style) into a feed row, or None.

    'ESM7 Index' -> ESM27.CME, 'C K7 Comdty' -> ZCK27.CBT, 'AAPL US Equity' -> AAPL,
    'NVDA US 02/19/27 C170 Equity' -> NVDA270219C00170000, 'EURUSD Curncy' -> EURUSD=X,
    anything else is taken as a feed symbol as typed (e.g. TSLA, BP.L, GC=F).
    """
    t = " ".join(str(text).split())
    if not t or len(t) > 40 or not re.fullmatch(r"[A-Za-z0-9 ./=^&:_-]+", t):
        return None
    up = t.upper()
    row = {"Bloomberg": t, "Name": t, "Currency": "", "Multiplier": 1, "Type": "Stock"}
    m = re.fullmatch(r"([A-Z]{1,6}) US (\d{1,2})/(\d{1,2})/(\d{2}) ([CP])(\d+(?:\.\d+)?) EQUITY", up)
    if m:
        strike = round(float(m.group(6)) * 1000)
        sym = f"{m.group(1)}{m.group(4)}{int(m.group(2)):02d}{int(m.group(3)):02d}{m.group(5)}{strike:08d}"
        return dict(row, Symbol=sym, Type="Option", Currency="USD", Multiplier=100)
    m = re.fullmatch(r"([A-Z0-9]{1,4}?) ?(\d{1,2}) (INDEX|COMDTY|CURNCY|[A-Z]{2} EQUITY)", up)
    if m:                                              # Bloomberg generic future, e.g. GC1 Comdty
        g = generic_future(m.group(1), int(m.group(2)), today)
        if g:
            return dict(row, **g)
    m = re.fullmatch(r"(.+?) ([A-Z]{2}) EQUITY", up)
    if m and m.group(2) in BBG_EXCH:
        sym = m.group(1).replace("/", "-").rstrip("-") + BBG_EXCH[m.group(2)]
        ccy = {"US": "USD", "LN": "GBp", "GY": "EUR", "FP": "EUR", "NA": "EUR", "IM": "EUR", "SM": "EUR",
               "SW": "CHF", "DC": "DKK", "SS": "SEK", "NO": "NOK", "IN": "INR", "JT": "JPY", "HK": "HKD"}[m.group(2)]
        return dict(row, Symbol=sym, Currency=ccy)
    m = re.fullmatch(r"([A-Z]{3})([A-Z]{3}) CURNCY", up)
    if m:
        return dict(row, Symbol=f"{m.group(1)}{m.group(2)}=X", Type="Currency", Currency=m.group(2))
    m = re.fullmatch(r"([A-Z0-9]{1,4}) ?([FGHJKMNQUVXZ])(\d) (INDEX|COMDTY|CURNCY)", up)
    if m:
        key = {"INDEX": "Index", "COMDTY": "Comdty", "CURNCY": "Curncy"}[m.group(4)]
        root = BBG_FUT.get((m.group(1), key))
        if root:
            today = today or date.today()
            yy = (today.year % 100) // 10 * 10 + int(m.group(3))
            if yy < today.year % 100 - 1:
                yy += 10
            exch, _c, mult, name = ROOTS[root][:4]
            mon = MONTHS.index(m.group(2))
            return dict(row, Symbol=f"{root}{m.group(2)}{yy:02d}.{exch}", Type="Future", Currency="USD",
                        Multiplier=mult, Name=f"{name} {MONTH_NAMES[mon]}{yy:02d}")
        return None
    if " " in up:
        return None
    SUFFIX_CCY = {".L": "GBp", ".DE": "EUR", ".PA": "EUR", ".AS": "EUR", ".MI": "EUR", ".MC": "EUR",
                  ".SW": "CHF", ".CO": "DKK", ".ST": "SEK", ".OL": "NOK", ".NS": "INR", ".BO": "INR",
                  ".T": "JPY", ".HK": "HKD", ".TO": "CAD", ".AX": "AUD"}
    suf = "." + up.rsplit(".", 1)[1] if "." in up else ""
    row["Currency"] = SUFFIX_CCY.get(suf, "USD" if not up.endswith("=X") and not up.startswith("^") else "")
    typ = "Future" if up.endswith("=F") or re.fullmatch(r".+[FGHJKMNQUVXZ]\d{2}\.[A-Z]+", up) else \
          "Currency" if up.endswith("=X") else "Index" if up.startswith("^") else "Stock"
    mult = ROOTS.get(up[:-2], (0, 0, 1))[2] if up.endswith("=F") else 1
    return dict(row, Symbol=up, Type=typ, Multiplier=mult, Bloomberg=t if t != up else "")


SUFFIX_CURRENCY = {".L": "GBp", ".DE": "EUR", ".PA": "EUR", ".AS": "EUR", ".MI": "EUR", ".MC": "EUR",
                   ".BR": "EUR", ".LS": "EUR", ".HE": "EUR", ".VI": "EUR", ".IR": "EUR",
                   ".SW": "CHF", ".CO": "DKK", ".ST": "SEK", ".OL": "NOK", ".NS": "INR", ".BO": "INR",
                   ".T": "JPY", ".HK": "HKD", ".TO": "CAD", ".V": "CAD", ".AX": "AUD", ".SI": "SGD"}


def currency_for(symbol):
    """Trading currency from a Yahoo symbol's exchange suffix (US = USD)."""
    s = symbol.upper()
    if s.endswith("=X") or s.startswith("^"):
        return ""
    suf = "." + s.rsplit(".", 1)[1] if "." in s else ""
    return SUFFIX_CURRENCY.get(suf, "USD")

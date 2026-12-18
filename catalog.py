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
CONTRACTS_AHEAD = 4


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

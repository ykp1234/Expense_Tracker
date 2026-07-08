"""Keyword/regex based auto-categorization of transaction narrations."""
import re

# Order matters: first match wins.
RULES = [
    # -- internal money movement (excluded from "spend" by default) --
    ("Self Transfer", r"YOGITA|BRN-?FLEXI|FLEXI DEPOSIT|INTERNAL FUND|IFT\d|OWN ACCOUNT|SELF"),
    ("Credit Card Bill Payment", r"BPPY|CC PAYMENT|CRED\b|CREDIT CARD PAYMENT|CARD PAYMENT|INFINITY PAYMENT"),
    # -- investments --
    ("Investments", r"MUTUAL|MUTU\b|AXISMUTUAL|AUTOBPAY/AXISMUTUAL|\bSIP\b|ZERODHA|INDMONEY|INDSTOC|GROWW|UPSTOX|KFIN|CAMS\b|INDIAN CLEARING|CLEARING CORP|BSE ?LTD|NSE\b|ETMONEY|COIN\b|PPF|NPS\b|FD BOOKING|ASSET MANAGEMENT|REDEMPT|\bMF\b|M ?F REDEMPT|MIRAE|INVESCO|ICICI PRU|PPFAS|QUANT MUTUAL|FRANKLIN|NIPPON|MOTILAL"),
    # -- health first (their hospital charges are EMI-tagged on the card) --
    ("Health & Medical", r"APOLLO|PHARMA|CHEMIST|MEDICAL|HOSPITAL|ISWARYA|CLINIC|DIAGNOST|\b1MG\b|PHARMEASY|NETMEDS|PRACTO|WELLNESS|DENTAL|PATHOLOGY|LAB\b"),
    ("Jewellery", r"MALABAR|TANISHQ|KALYAN JEWEL|JEWEL|GOLD\b|TRIBHOVANDAS|ZAVERI|\bTBZ\b"),
    # -- daily living --
    ("Groceries", r"ZEPTO|BLINKIT|BIGBASKET|BIG BASKET|DMART|D-MART|AVENUE E ?COMMERCE|AVENUE SUPERMART|GROFERS|INSTAMART|RELIANCE RETAIL|MORE RETAIL|NATURE'?S BASKET|KIRANA|SUPERMARKET|7 ELEVEN|SEVEN ELEVEN"),
    ("Food & Dining", r"ZOMATO|SWIGGY|EATCLUB|DOMINO|MCDONALD|BURGER|KFC\b|PIZZA|RESTAURANT|NAVARATNA|CAFE|BAKERY|BARBEQUE|HALDIRAM|FOOD SER|FOODS?\b|DHABA|BIRYANI|JUICE|SNACKS|TEA\b|CHAI"),
    ("Transport & Fuel", r"UBER|OLA\b|OLACABS|RAPIDO|IRCTC|INDIAN RAILWAYS|RAILWAY|METRO\b|MSRTC|BEST BUS|REDBUS|PETROL|FUEL|HPCL|IOCL|BPCL|INDIAN OIL|SHELL|FASTAG|PARKING|TOLL"),
    ("Travel", r"INDIGO|GOINDIGO|AIR INDIA|AIRASIA|SPICEJET|VISTARA|AKASA|EASEMYTRIP|MAKEMYTRIP|MMT\b|YATRA|CLEARTRIP|IXIGO|AGODA|BOOKING\.COM|GOIBIBO|OYO|TREEBO|AIRBNB|RESORT|TRIP\b|AIRPORT|LOUNGE"),
    ("Shopping", r"AMAZON|FLIPKART|MYNTRA|AJIO|NYKAA|MEESHO|SNAPDEAL|TATA CLIQ|VIJAY SALES|CROMA|RELIANCE DIGITAL|GYFTR|SMARTBUY|DECATHLON|IKEA|LIFESTYLE|WESTSIDE|ZUDIO|PANTALOONS|SHOPPERS STOP|APPLE|ONE7STAR|MARKETPLACE"),
    ("Utilities & Recharge", r"JIO\b|JIO PAYMENTS|AIRTEL|VI RECHARGE|IDEA\b|VODAFONE|BSNL|ELECTRICITY|MSEDCL|MAHADISCOM|TATA POWER|ADANI ELE|TORRENT POWER|DTH\b|TATASKY|BROADBAND|WIFI|RECHARGE|MAHANAGAR GAS|GAS\b|WATER BILL|BILLDESK|BBPS|EURONET"),
    ("Entertainment & Subscriptions", r"NETFLIX|PRIME VIDEO|HOTSTAR|DISNEY|SPOTIFY|GAANA|WYNK|BOOKMYSHOW|PVR|INOX|CINEMA|ANTHROPIC|CLAUDE|OPENAI|CHATGPT|GOOGLE PLAY|YOUTUBE|GAMING|EASEBUZZ"),
    ("Education", r"UDEMY|COURSERA|UPGRAD|BYJU|UNACADEMY|COLLEGE|UNIVERSITY|SCHOOL|TUITION|COURSE"),
    ("Rent & Housing", r"RENT\b|NOBROKER|HOUSING|SOCIETY|MAINTENANCE|CIDCO"),
    ("Donations", r"DONAT|TEMPLE|MANDIR|TRUST\b|SHREE AKHIL|FOUNDATION|CHARIT"),
    ("Insurance", r"INSURANCE|LIC\b|POLICY|HDFC ERGO|ICICI LOMBARD|STAR HEALTH"),
    ("Cash Withdrawal", r"ATM\b|CASH WDL|CASH WITHDRAWAL|NWD\b"),
    ("Fees & Charges", r"IGST|CGST|SGST|\bGST\b|CHARGE|\bFEE\b|FEES\b|SCG\b|SURCHARG|SMS ALERT|AMC\b|PENALTY|INT\.COLL|CONSOLIDATED"),
    ("EMI & Loans", r"\bEMI\b|LOAN|OFFUS"),
    # -- person-to-person --
    ("Family & Friends (P2P)", r"BHUMIKA|PATELBH|KANJIJA|PATEL JA|P2A|PAY REQ|IMPS/P2A"),
]

INCOME_RULES = [
    ("Salary", r"SALARY|BIRLASOFT"),
    ("Interest & Dividends", r"INTEREST|DIVIDEND|INT\.PD"),
    ("Refunds & Reversals", r"REV\b|REVERS|REFUND|CASHBACK"),
]

_COMPILED = [(cat, re.compile(pat, re.I)) for cat, pat in RULES]
_COMPILED_INCOME = [(cat, re.compile(pat, re.I)) for cat, pat in INCOME_RULES]

# Categories that are money movement, not real spending
TRANSFER_CATEGORIES = {"Self Transfer", "Credit Card Bill Payment", "Family & Friends (P2P)", "Investments"}


_MONEY_MOVEMENT = {"Self Transfer", "Credit Card Bill Payment", "Investments"}


def categorize(description: str, txn_type: str = "debit") -> str:
    desc = str(description or "")
    if txn_type == "credit":
        # money-movement first: a reversal/redemption from an investment platform or
        # your own account is that category, not generic "Refunds & Reversals"
        for cat, rx in _COMPILED:
            if cat in _MONEY_MOVEMENT and rx.search(desc):
                return cat
        for cat, rx in _COMPILED_INCOME:
            if rx.search(desc):
                return cat
        for cat, rx in _COMPILED:
            if rx.search(desc):
                return cat
        return "Other Credits"
    for cat, rx in _COMPILED:
        if rx.search(desc):
            return cat
    return "Others"

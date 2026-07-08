"""Parsers for Indian bank & credit-card statements.

Every parser returns a pandas DataFrame with columns:
    date (datetime64), description (str), amount (float, positive),
    type ('debit'|'credit'), source ('Bank'|'Credit Card'), account (str)
"""
from __future__ import annotations

import io
import re
from datetime import datetime

import pandas as pd

COLUMNS = ["date", "description", "amount", "type", "source", "account"]


def _num(x) -> float | None:
    """Parse '1,23,456.78', 'C 396.00', '₹600' → float. None if blank/invalid."""
    s = str(x if x is not None else "").strip()
    s = re.sub(r"[₹C\s]|Rs\.?|INR", "", s, flags=re.I).replace(",", "")
    if not s or s in {"-", "nan", "None"}:
        return None
    try:
        return round(float(s), 2)
    except ValueError:
        return None


def _empty() -> pd.DataFrame:
    return pd.DataFrame(columns=COLUMNS)


# --------------------------------------------------------------------------- #
# Axis Bank CSV
# --------------------------------------------------------------------------- #
def parse_axis_csv(data: bytes, account="Axis Bank") -> pd.DataFrame:
    """Axis netbanking CSV. Header: Tran Date,CHQNO,PARTICULARS,DR,CR,BAL,SOL.

    Axis exports are notoriously misaligned (amounts land in either the DR or
    CR column regardless of direction), so debit/credit is derived from the
    running-balance delta, with a majority-vote column mapping as fallback.
    """
    text = data.decode("utf-8", errors="replace")
    row_rx = re.compile(r"^\d{2}-\d{2}-\d{4},")
    rows = []
    for line in text.splitlines():
        if not row_rx.match(line):
            continue
        parts = line.split(",")
        if len(parts) < 7:
            continue
        # parse from the right: particulars may itself contain commas
        bal = _num(parts[-2])
        amt_right = _num(parts[-3])   # printed under "CR"
        amt_left = _num(parts[-4])    # printed under "DR"
        desc = ",".join(parts[2:-4]).strip()
        date = pd.to_datetime(parts[0], format="%d-%m-%Y", errors="coerce")
        amount, col = (amt_right, "right") if amt_right is not None else (amt_left, "left")
        if amount is None or pd.isna(date) or bal is None:
            continue
        rows.append({"date": date, "description": desc, "amount": amount,
                     "balance": bal, "col": col})
    if not rows:
        return _empty()
    df = pd.DataFrame(rows)

    # sign from balance delta
    types, votes = [], {"right": {"debit": 0, "credit": 0}, "left": {"debit": 0, "credit": 0}}
    prev_bal = None
    for _, r in df.iterrows():
        t = None
        if prev_bal is not None:
            delta = round(r["balance"] - prev_bal, 2)
            if abs(delta - r["amount"]) < 0.02:
                t = "credit"
            elif abs(delta + r["amount"]) < 0.02:
                t = "debit"
        if t:
            votes[r["col"]][t] += 1
        types.append(t)
        prev_bal = r["balance"]
    # fallback for undecidable rows (first row, same-balance rows)
    default = {c: ("debit" if v["debit"] >= v["credit"] else "credit") for c, v in votes.items()}
    df["type"] = [t if t else default[c] for t, c in zip(types, df["col"])]
    df["source"], df["account"] = "Bank", account
    return df[COLUMNS]


# --------------------------------------------------------------------------- #
# IDFC FIRST Bank XLSX
# --------------------------------------------------------------------------- #
def parse_idfc_xlsx(data: bytes, account="IDFC FIRST Bank") -> pd.DataFrame:
    raw = pd.read_excel(io.BytesIO(data), sheet_name=0, header=None)
    hdr = raw.index[raw[0].astype(str).str.strip() == "Transaction Date"]
    if len(hdr) == 0:
        return _empty()
    h = hdr[0]
    rows = []
    for _, r in raw.iloc[h + 1:].iterrows():
        date = pd.to_datetime(str(r[0]), format="%d-%b-%Y", errors="coerce")
        if pd.isna(date):
            continue
        debit, credit = _num(r[4]), _num(r[5])
        desc = str(r[2]).strip()
        if debit:
            rows.append({"date": date, "description": desc, "amount": debit, "type": "debit"})
        if credit:
            rows.append({"date": date, "description": desc, "amount": credit, "type": "credit"})
    df = pd.DataFrame(rows)
    if df.empty:
        return _empty()
    df["source"], df["account"] = "Bank", account
    return df[COLUMNS]


# --------------------------------------------------------------------------- #
# SBI XLSX
# --------------------------------------------------------------------------- #
def parse_sbi_xlsx(data: bytes, account="SBI") -> pd.DataFrame:
    raw = pd.read_excel(io.BytesIO(data), sheet_name=0, header=None)
    hdr = raw.index[raw[0].astype(str).str.strip() == "Date"]
    if len(hdr) == 0:
        return _empty()
    h = hdr[0]
    rows = []
    for _, r in raw.iloc[h + 1:].iterrows():
        date = pd.to_datetime(str(r[0]).strip(), format="%d/%m/%Y", errors="coerce")
        if pd.isna(date):
            continue
        desc = re.sub(r"\s+", " ", str(r[1])).strip()
        debit, credit = _num(r[3]), _num(r[4])
        if debit:
            rows.append({"date": date, "description": desc, "amount": debit, "type": "debit"})
        if credit:
            rows.append({"date": date, "description": desc, "amount": credit, "type": "credit"})
    df = pd.DataFrame(rows)
    if df.empty:
        return _empty()
    df["source"], df["account"] = "Bank", account
    return df[COLUMNS]


# --------------------------------------------------------------------------- #
# HDFC credit card PDF (works for most HDFC card statements)
# --------------------------------------------------------------------------- #
def parse_hdfc_cc_pdf(data: bytes, password: str | None = None,
                      account="HDFC Credit Card") -> pd.DataFrame:
    import pikepdf
    import pdfplumber

    buf_in = io.BytesIO(data)
    buf_out = io.BytesIO()
    try:
        with pikepdf.open(buf_in, password=password or "") as pdf:
            pdf.save(buf_out)
    except pikepdf.PasswordError:
        raise ValueError("PDF is password-protected — please enter the correct password.")
    buf_out.seek(0)

    txn_rx = re.compile(
        r"^(\d{2}/\d{2}/\d{4})\|\s*(\d{2}:\d{2})\s*(.*?)"      # date | time  desc
        r"(?:\+\s*([\d,]+)\s+)?"                                # optional reward points
        r"(\+\s*)?C\s*([\d,]+\.\d{2})"                          # optional credit marker, amount
    )
    credit_words = re.compile(r"PAYMENT|REVERSAL|REFUND|CASHBACK|CREDIT RECEIVED", re.I)
    rows, prev_line = [], ""
    with pdfplumber.open(buf_out) as pdf:
        for page in pdf.pages:
            for line in (page.extract_text() or "").splitlines():
                line = line.strip()
                m = txn_rx.match(line)
                if m:
                    date = pd.to_datetime(m.group(1), format="%d/%m/%Y", errors="coerce")
                    desc = m.group(3).strip()
                    if len(desc) < 4 and prev_line and not txn_rx.match(prev_line):
                        desc = (prev_line + " " + desc).strip()   # wrapped description
                    is_credit = bool(m.group(5)) or bool(credit_words.search(desc))
                    amount = _num(m.group(6))
                    if amount is not None and not pd.isna(date):
                        rows.append({"date": date, "description": desc, "amount": amount,
                                     "type": "credit" if is_credit else "debit"})
                prev_line = line
    df = pd.DataFrame(rows)
    if df.empty:
        return _empty()
    df["source"], df["account"] = "Credit Card", account
    return df[COLUMNS]


# --------------------------------------------------------------------------- #
# Auto-detection
# --------------------------------------------------------------------------- #
def parse_any(filename: str, data: bytes, password: str | None = None) -> tuple[pd.DataFrame, str]:
    """Detect the statement format and parse. Returns (df, detected_label)."""
    name = filename.lower()
    if name.endswith(".pdf"):
        return parse_hdfc_cc_pdf(data, password), "HDFC Credit Card PDF"
    if name.endswith(".csv"):
        head = data[:4000].decode("utf-8", errors="replace")
        if "Tran Date" in head and "PARTICULARS" in head:
            return parse_axis_csv(data), "Axis Bank CSV"
        raise ValueError(f"Unrecognised CSV layout: {filename}")
    if name.endswith((".xlsx", ".xls")):
        raw = pd.read_excel(io.BytesIO(data), sheet_name=0, header=None, nrows=40)
        blob = " ".join(str(v) for v in raw.values.ravel())
        if "IDFC" in blob or "Transaction Date" in blob and "IDFB" in blob:
            return parse_idfc_xlsx(data), "IDFC FIRST Bank XLSX"
        if "State Bank of India" in blob or "SBIN" in blob:
            return parse_sbi_xlsx(data), "SBI XLSX"
        # generic fallback: try both known layouts
        for fn, label in ((parse_idfc_xlsx, "IDFC-style XLSX"), (parse_sbi_xlsx, "SBI-style XLSX")):
            df = fn(data)
            if not df.empty:
                return df, label
        raise ValueError(f"Unrecognised XLSX layout: {filename}")
    raise ValueError(f"Unsupported file type: {filename}")

"""Personal Expense Tracker — upload bank & credit-card statements, explore spending."""
import calendar

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from categorizer import categorize
from parsers import parse_any

# ---------------------------------------------------------------- palette ---
SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_2 = "#52514e"
MUTED = "#898781"
GRID = "#e1e0d9"
BASELINE = "#c3c2b7"
SERIES = ["#2a78d6", "#1baf7a", "#eda100", "#008300",
          "#4a3aa7", "#e34948", "#e87ba4", "#eb6834"]

st.set_page_config(page_title="Expense Tracker", page_icon="📊", layout="wide")

st.markdown(
    """<style>
    .block-container {padding-top: 2rem;}
    [data-testid="stMetric"] {background:#f9f9f7;border:1px solid rgba(11,11,11,.10);
        border-radius:12px;padding:14px 18px;}
    </style>""",
    unsafe_allow_html=True,
)

# ------------------------------------------------------------------ state ---
if "txns" not in st.session_state:
    st.session_state.txns = pd.DataFrame()
if "loaded_files" not in st.session_state:
    st.session_state.loaded_files = {}

# ---------------------------------------------------------------- sidebar ---
with st.sidebar:
    st.header("📥 Upload statements")
    st.caption("Axis CSV · IDFC / SBI XLSX · HDFC credit-card PDF")
    password = st.text_input("PDF password (if protected)", type="password")
    uploads = st.file_uploader(
        "Drop one or more statements",
        type=["csv", "xlsx", "xls", "pdf"],
        accept_multiple_files=True,
    )
    for f in uploads or []:
        key = f"{f.name}:{f.size}"
        if key in st.session_state.loaded_files:
            continue
        try:
            df, label = parse_any(f.name, f.getvalue(), password or None)
            df["category"] = [categorize(d, t) for d, t in zip(df["description"], df["type"])]
            df["file"] = f.name
            st.session_state.txns = pd.concat([st.session_state.txns, df], ignore_index=True)
            st.session_state.loaded_files[key] = f"{label} · {len(df)} txns"
            st.success(f"{f.name}\n\n→ {label}: **{len(df)}** transactions")
        except Exception as e:
            st.error(f"{f.name}: {e}")
    if st.session_state.loaded_files:
        st.divider()
        st.subheader("Loaded")
        for k, v in st.session_state.loaded_files.items():
            st.caption(f"• {k.rsplit(':', 1)[0]} — {v}")
        if st.button("🗑️ Clear all data"):
            st.session_state.txns = pd.DataFrame()
            st.session_state.loaded_files = {}
            st.rerun()

txns = st.session_state.txns
st.title("📊 Personal Expense Tracker")

if txns.empty:
    st.info("Upload your bank statements (CSV/XLSX) and credit-card statement (PDF) "
            "from the sidebar to get started. Everything stays on your machine.")
    st.stop()

# de-duplicate (same file uploaded twice / overlapping statements)
txns = txns.drop_duplicates(subset=["date", "description", "amount", "type", "account"])
txns["date"] = pd.to_datetime(txns["date"])

# ---------------------------------------------------------------- filters ---
st.subheader("Filters")
f1, f2, f3, f4, f5 = st.columns([1.1, 1, 1, 1.4, 1.4])

with f1:
    source = st.selectbox("Source", ["Both", "Bank", "Credit Card"])
with f2:
    years = sorted(txns["date"].dt.year.unique())
    year = st.selectbox("Year", ["All"] + [str(y) for y in years])
with f3:
    month = st.selectbox("Month", ["All"] + list(calendar.month_name)[1:])
with f4:
    dmin, dmax = txns["date"].min().date(), txns["date"].max().date()
    drange = st.date_input("Date range", (dmin, dmax), min_value=dmin, max_value=dmax)
with f5:
    cats = sorted(txns["category"].unique())
    sel_cats = st.multiselect("Categories", cats, placeholder="All categories", key="selcats")
    b1, b2 = st.columns(2)
    if b1.button("Select all", use_container_width=True):
        st.session_state.selcats = cats
        st.rerun()
    if b2.button("Clear", use_container_width=True):
        st.session_state.selcats = []
        st.rerun()

g1, g2, g3, g4 = st.columns([1.2, 1.2, 1.6, 1.4])
with g1:
    view = st.selectbox("View", ["Expenses", "Income", "Both"])
with g2:
    group_by = st.selectbox("Bar chart: group by",
                            ["Category", "Month", "Date", "Year", "Account", "Merchant (top 15)"])
with g3:
    accounts = sorted(txns["account"].unique())
    sel_accounts = st.multiselect("Accounts", accounts, placeholder="All accounts")
with g4:
    excludable = [c for c in ["Self Transfer", "Investments", "Credit Card Bill Payment",
                              "Family & Friends (P2P)"] if c in txns["category"].unique()]
    excluded = st.multiselect(
        "Exclude from totals", excludable, default=[],
        placeholder="Nothing excluded",
        help="Money-movement categories you can strip out of spend: self transfers between "
             "your own accounts, investments, credit-card bill payments (which double-count "
             "card transactions), and person-to-person transfers. All included by default.")
    credit_cats = sorted(txns.loc[txns["type"] == "credit", "category"].unique())
    credit_cats = [c for c in credit_cats
                   if c not in ("Self Transfer", "Credit Card Bill Payment")]
    income_excluded = st.multiselect(
        "Exclude from income", credit_cats, default=[],
        placeholder="Nothing excluded",
        help="Pick credit categories that shouldn't count in Total income — e.g. Investments "
             "(mutual-fund redemptions are your own money coming back). All included by default; "
             "self transfers and card-bill payments are always kept out of income.")

# ------------------------------------------------------------ apply filters --
df = txns.copy()
if source != "Both":
    df = df[df["source"] == source]
if sel_accounts:
    df = df[df["account"].isin(sel_accounts)]
if year != "All":
    df = df[df["date"].dt.year == int(year)]
if month != "All":
    df = df[df["date"].dt.month == list(calendar.month_name).index(month)]
if isinstance(drange, tuple) and len(drange) == 2:
    df = df[(df["date"].dt.date >= drange[0]) & (df["date"].dt.date <= drange[1])]
if view == "Expenses":
    df = df[df["type"] == "debit"]
elif view == "Income":
    df = df[df["type"] == "credit"]
if excluded:
    df = df[~df["category"].isin(excluded)]
if sel_cats:
    df = df[df["category"].isin(sel_cats)]

if df.empty:
    st.warning("No transactions match the current filters.")
    st.stop()

# ------------------------------------------------------------------- KPIs ---
# base = all filters applied EXCEPT the Expenses/Income view, so both KPIs always show
base = txns.copy()
if source != "Both":
    base = base[base["source"] == source]
if sel_accounts:
    base = base[base["account"].isin(sel_accounts)]
if year != "All":
    base = base[base["date"].dt.year == int(year)]
if month != "All":
    base = base[base["date"].dt.month == list(calendar.month_name).index(month)]
if isinstance(drange, tuple) and len(drange) == 2:
    base = base[(base["date"].dt.date >= drange[0]) & (base["date"].dt.date <= drange[1])]
if sel_cats:
    base = base[base["category"].isin(sel_cats)]

# money moved between your own accounts / onto your own card is NEVER income
NEVER_INCOME = {"Self Transfer", "Credit Card Bill Payment"}
credits_all = base[base["type"] == "credit"].sort_values("amount", ascending=False)
spend_rows = base[(base["type"] == "debit") & (~base["category"].isin(excluded))]
income_rows = credits_all[(~credits_all["category"].isin(NEVER_INCOME))
                          & (~credits_all["category"].isin(excluded))
                          & (~credits_all["category"].isin(income_excluded))]
# investments are always reported, even when excluded from spend
invest = base.loc[(base["type"] == "debit") & (base["category"] == "Investments"), "amount"].sum()
spend = spend_rows["amount"].sum()
income = income_rows["amount"].sum()
net = income - spend
ndays = max((spend_rows["date"].max() - spend_rows["date"].min()).days + 1, 1) if len(spend_rows) else 1
top_cat = (spend_rows.groupby("category")["amount"].sum().idxmax() if len(spend_rows) else "—")

k1, k2, k3 = st.columns(3)
k1.metric("Total spend", f"₹{spend:,.0f}")
k2.metric("Total income*", f"₹{income:,.0f}")
k3.metric("Total investments", f"₹{invest:,.0f}")

k4, k5, k6 = st.columns(3)
#k4.metric("Net (income − spend)", f"₹{net:,.0f}")
k4.metric("Avg spend / day", f"₹{spend / ndays:,.0f}")
k5.metric("Top category", top_cat)
k6.metric("Transactions", f"{len(df):,}")
st.caption("\\*Income never counts transfers between your own accounts or credit-card bill "
           "payments. Total investments is always shown, even when excluded from spend. "
           + (f"Excluding from totals: {', '.join(excluded)}. " if excluded else "")
           + (f"Excluding from income: {', '.join(income_excluded)}." if income_excluded else ""))

# -------------------------------------------------------------- bar chart ---
plot = df.copy()
if group_by == "Category":
    plot["key"] = plot["category"]
elif group_by == "Month":
    plot["key"] = plot["date"].dt.strftime("%Y-%m")
elif group_by == "Date":
    plot["key"] = plot["date"].dt.strftime("%Y-%m-%d")
elif group_by == "Year":
    plot["key"] = plot["date"].dt.year.astype(str)
elif group_by == "Account":
    plot["key"] = plot["account"]
else:  # Merchant (top 15)
    plot["key"] = (plot["description"].str.extract(
        r"(?:UPI/(?:P2[AM]|DR|CR)/\d+/|WDL TFR\s+|DEP TFR\s+)?([A-Za-z][A-Za-z0-9 .&*'-]{2,28})",
        expand=False).fillna("Other").str.strip().str.title())
    top = plot.groupby("key")["amount"].sum().nlargest(15).index
    plot = plot[plot["key"].isin(top)]

if view == "Both":
    signed = plot.assign(val=plot["amount"].where(plot["type"] == "debit", -plot["amount"]))
    agg_all = (signed.groupby(["key", "source"])["val"].sum()
               .reset_index().rename(columns={"val": "amount"}))
else:
    agg_all = plot.groupby(["key", "source"])["amount"].sum().reset_index()

time_like = group_by in {"Month", "Date", "Year"}
order = (sorted(agg_all["key"].unique()) if time_like
         else agg_all.groupby("key")["amount"].sum().sort_values(ascending=False).index.tolist())

fig = go.Figure()
sources_present = [s for s in ["Bank", "Credit Card"] if s in agg_all["source"].unique()]
for i, src in enumerate(sources_present):
    sub = agg_all[agg_all["source"] == src].set_index("key").reindex(order)
    fig.add_bar(
        name=src, x=order, y=sub["amount"],
        marker=dict(color=SERIES[i], line=dict(color=SURFACE, width=1)),
        hovertemplate="%{x}<br>" + src + ": ₹%{y:,.0f}<extra></extra>",
    )
fig.update_layout(
    barmode="stack", bargap=0.35,
    height=430, margin=dict(l=10, r=10, t=48, b=10),
    paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
    font=dict(family="system-ui, -apple-system, Segoe UI, sans-serif", color=INK_2),
    title=dict(text=f"{view} by {group_by.lower()}"
                    + (f" — {month} {year}" if month != 'All' and year != 'All' else ""),
               font=dict(size=16, color=INK)),
    legend=dict(orientation="h", y=1.08, x=1, xanchor="right") if len(sources_present) > 1
        else dict(),
    showlegend=len(sources_present) > 1,
    xaxis=dict(showgrid=False, linecolor=BASELINE, tickfont=dict(color=MUTED),
               type="category"),
    yaxis=dict(gridcolor=GRID, zerolinecolor=BASELINE, tickprefix="₹",
               tickformat=",.0f", tickfont=dict(color=MUTED)),
    hoverlabel=dict(bgcolor=INK, font_color="#ffffff"),
)

# clicking / box-selecting bars drills the table down to those bars
try:
    event = st.plotly_chart(fig, use_container_width=True, on_select="rerun", key="mainchart")
    drill_keys = {p["x"] for p in event.selection.points} if event and event.selection.points else set()
except TypeError:  # older streamlit without on_select
    st.plotly_chart(fig, use_container_width=True)
    drill_keys = set()

# ------------------------------------------------------------------ table ---
table_df = plot[plot["key"].isin(drill_keys)] if drill_keys else df
if drill_keys:
    st.info(f"Showing only **{', '.join(sorted(map(str, drill_keys)))}** — "
            "click an empty area of the chart (or press Esc) to clear the selection.")
else:
    st.caption("Tip: click a bar (or drag to box-select) to filter the table to just that bar.")
st.subheader(f"Transactions ({len(table_df):,})")
show = table_df.sort_values("date", ascending=False)[
    ["date", "account", "source", "description", "category", "type", "amount"]]
st.dataframe(
    show, use_container_width=True, hide_index=True, height=420,
    column_config={
        "date": st.column_config.DateColumn("Date", format="DD MMM YYYY"),
        "account": "Account", "source": "Source",
        "description": st.column_config.TextColumn("Description", width="large"),
        "category": "Category", "type": "Type",
        "amount": st.column_config.NumberColumn("Amount (₹)", format="%.2f"),
    },
)
st.download_button(
    "⬇️ Download filtered transactions (CSV)",
    show.to_csv(index=False).encode(),
    "expenses_filtered.csv", "text/csv",
)

# ----------------------------------------------------------- top credits ----
tc1, tc2 = st.columns([3, 1])
tc1.subheader(f"Top credits (of {len(credits_all):,} in current filters)")
top_n = tc2.selectbox("Show", [5, 10, 25], index=0, label_visibility="collapsed")
top_credits = credits_all.head(top_n)[["date", "account", "description", "category", "amount"]].copy()
top_credits["in_income"] = [
    "✔ counted" if (c not in NEVER_INCOME and c not in excluded and c not in income_excluded)
    else "— excluded" for c in credits_all.head(top_n)["category"]]
st.dataframe(
    top_credits, hide_index=True, use_container_width=True,
    column_config={
        "date": st.column_config.DateColumn("Date", format="DD MMM YYYY"),
        "account": "Account",
        "description": st.column_config.TextColumn("Description", width="large"),
        "category": "Category", "in_income": "In income?",
        "amount": st.column_config.NumberColumn("Amount (₹)", format="%.2f"),
    },
)
st.caption("Spot a credit that isn't real income (e.g. an investment redemption)? "
           "Use the **Exclude from income** filter above to remove its category from the income KPI.")

# ------------------------------------------------------- category summary ---
with st.expander("Category summary for current filters"):
    summary = (df.groupby(["category", "type"])["amount"]
               .agg(total="sum", count="count", average="mean")
               .round(2).reset_index()
               .sort_values("total", ascending=False))
    st.dataframe(summary, use_container_width=True, hide_index=True)


# ---------------------------------------------------------------- chatbot ---
def build_chat_context(d: pd.DataFrame) -> str:
    """Compact plain-text summary of ALL loaded transactions for the LLM."""
    d = d.copy()
    d["month"] = d["date"].dt.strftime("%Y-%m")
    parts = ["EXPENSE DATA SUMMARY (all amounts in INR)"]
    parts.append(f"Range {d['date'].min().date()} to {d['date'].max().date()}. "
                 f"Accounts: {', '.join(sorted(d['account'].unique()))}. "
                 f"{len(d)} transactions.")
    parts.append("Category notes: 'Self Transfer' = money moved between the user's own "
                 "accounts (neither spend nor income). 'Credit Card Bill Payment' duplicates "
                 "card purchases. 'Investments' debits = SIPs/stock buys; credits = redemptions.")
    piv = (d.pivot_table(index="month", columns="type", values="amount", aggfunc="sum")
           .fillna(0).round(0))
    parts.append("MONTHLY TOTALS month,debits,credits:\n" + "\n".join(
        f"{m},{int(r.get('debit', 0))},{int(r.get('credit', 0))}" for m, r in piv.iterrows()))
    cm = (d[d["type"] == "debit"].groupby(["month", "category"])["amount"]
          .sum().round(0).astype(int))
    parts.append("MONTHLY SPEND BY CATEGORY month,category,amount:\n" + "\n".join(
        f"{m},{c},{v}" for (m, c), v in cm.items() if v > 0))
    ci = (d[d["type"] == "credit"].groupby(["month", "category"])["amount"]
          .sum().round(0).astype(int))
    parts.append("MONTHLY CREDITS BY CATEGORY month,category,amount:\n" + "\n".join(
        f"{m},{c},{v}" for (m, c), v in ci.items() if v > 0))
    big = d.nlargest(25, "amount")
    parts.append("25 LARGEST TRANSACTIONS date,type,category,amount,description:\n" + "\n".join(
        f"{r.date.date()},{r.type},{r.category},{int(r.amount)},{str(r.description)[:70]}"
        for r in big.itertuples()))
    return "\n\n".join(parts)


st.divider()
st.subheader("💬 Ask about your expenses")
try:
    _default_groq_key = st.secrets.get("GROQ_API_KEY", "")
except Exception:
    _default_groq_key = ""

with st.expander("Chatbot settings — free open-source models"):
    st.markdown("**Order:** the chat tries local **Ollama** first (fully private); if it isn't "
                "running, it automatically falls back to **Groq** (free API, no install).")
    groq_key = st.text_input("Groq API key", value=_default_groq_key, type="password",
                             help="Free at console.groq.com → API Keys. On Streamlit Cloud, put it "
                                  "in App settings → Secrets as GROQ_API_KEY instead.")
    groq_model = st.text_input("Groq model", "llama-3.3-70b-versatile")
    ollama_url = st.text_input("Ollama URL (local)", "http://localhost:11434")
    ollama_model = st.text_input("Ollama model", "llama3.2")

SYSTEM_PROMPT = (
    "You are a personal-finance assistant for the user's own bank and credit-card data. "
    "Answer ONLY from the data summary provided. Amounts are INR; format like ₹12,345. "
    "Monthly figures are in the tables. If the summary lacks the detail asked for, say so "
    "briefly. Be concise and factual."
)

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
for role, content in st.session_state.chat_history:
    st.chat_message(role).write(content)

question = st.chat_input("e.g. Which month did I spend the most, and on what?")
if question:
    st.chat_message("user").write(question)
    st.session_state.chat_history.append(("user", question))
    with st.chat_message("assistant"):
        with st.spinner("Thinking locally…"):
            try:
                import requests
                context = build_chat_context(txns)
                messages = ([{"role": "system", "content": SYSTEM_PROMPT + "\n\n" + context}]
                            + [{"role": r, "content": c}
                               for r, c in st.session_state.chat_history[-8:]])
                answer = None
                try:  # 1) local Ollama first — fully private
                    resp = requests.post(f"{ollama_url.rstrip('/')}/api/chat",
                                         json={"model": ollama_model, "messages": messages,
                                               "stream": False},
                                         timeout=(3, 180))
                    resp.raise_for_status()
                    answer = resp.json()["message"]["content"] + "\n\n_(answered locally by Ollama)_"
                except Exception:
                    pass
                if answer is None and groq_key:  # 2) fall back to Groq free API
                    resp = requests.post(
                        "https://api.groq.com/openai/v1/chat/completions",
                        headers={"Authorization": f"Bearer {groq_key}"},
                        json={"model": groq_model, "messages": messages},
                        timeout=120)
                    resp.raise_for_status()
                    answer = resp.json()["choices"][0]["message"]["content"]
                if answer is None:
                    raise RuntimeError("Ollama not running and no Groq key configured")
            except Exception as e:
                answer = (f"⚠️ Couldn't reach a model ({e}).\n\n"
                          "**Two free options** (see *Chatbot settings* above):\n"
                          "- **Groq (no install):** free API key at console.groq.com.\n"
                          "- **Ollama (fully local):** install from https://ollama.com and "
                          "run `ollama pull llama3.2`.")
        st.write(answer)
    st.session_state.chat_history.append(("assistant", answer))

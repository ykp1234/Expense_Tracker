# 📊 Personal Expense Tracker

A Streamlit web app that turns your **bank statements and credit-card statements** into an
interactive spending dashboard — category-wise, month-wise, date-wise, year-wise.

## Supported statements

| Statement | Format | Notes |
|---|---|---|
| Axis Bank | `.csv` (netbanking export) | debit/credit auto-detected from running balance (Axis exports are misaligned) |
| IDFC FIRST Bank | `.xlsx` | |
| SBI | `.xlsx` | |
| HDFC Credit Card | `.pdf` | password-protected PDFs supported — enter the password in the sidebar |

## Run it

```bash
pip install -r requirements.txt
streamlit run app.py
```

The app opens at http://localhost:8501. Upload one or more statements from the sidebar
(enter the PDF password first if your card statement is protected).

## Features

- **Single dynamic bar chart** — group by Category / Month / Date / Year / Account / Top-15 merchants,
  stacked by source (Bank vs Credit Card)
- **Filters** — source (bank / credit card / both), account, year, month, custom date range,
  categories, expenses vs income vs net
- **Smart exclusions** — self-transfers, P2P transfers, investments and credit-card *bill payments*
  are excluded from "spend" by default (a card bill payment would double-count the card's own
  transactions). Toggle it off to see everything.
- **Auto-categorization** — ~20 categories via keyword rules tuned for Indian merchants
  (Zomato/Swiggy, Zepto/Blinkit, Uber/IRCTC, jewellers, hospitals, SIPs/INDmoney…).
  Edit `categorizer.py` to add your own rules — first match wins.
- **Transaction table** below the chart reflecting every active filter, plus **CSV export**
  and a per-category summary.

## 💬 Chatbot (free, open-source, fully local)

Both the Streamlit app and the HTML dashboard include a chat panel that answers questions
about your transactions ("Which month did I spend the most?", "Total Uber spend in June?").
It uses **[Ollama](https://ollama.com)** to run an open-source model on your own machine —
no API key, no cost, and your data never leaves your computer.

One-time setup:

```bash
# 1. Install Ollama from https://ollama.com  (Windows/Mac/Linux)
# 2. Pull a model (~2 GB):
ollama pull llama3.2
```

- **Streamlit app**: that's it — Ollama's background service is found automatically at
  `http://localhost:11434`. Change the model name in "Chatbot settings" if you pulled a
  different one (`qwen2.5:7b` and `mistral` give better answers on capable machines).
- **HTML dashboard**: browsers need CORS enabled on Ollama, so start it with
  `OLLAMA_ORIGINS="*" ollama serve` (PowerShell: `$env:OLLAMA_ORIGINS="*"; ollama serve`).

## Privacy

Everything runs locally on your machine. No statement ever leaves your computer.
(For that reason, prefer running locally over deploying to a public Streamlit Cloud.)

## Adding a new bank

Add a `parse_<bank>()` function in `parsers.py` returning columns
`date, description, amount, type, source, account`, then register it in `parse_any()`.

# Groww Stock Analysis & AI Telegram Alert System

Full-stack portfolio tracker and automated price-alert system built with **FastAPI**, **Next.js (TypeScript + Tailwind CSS)**, **PostgreSQL**, **yfinance**, **Telegram Bot API**, and **AI Analysis**.

## Features
- **Groww Excel & CSV Ingestion:** Upload Groww **Holdings** or **Order History** exports (`.xlsx`, `.xls`, `.csv`). Automatically strips Groww banner rows, maps ISINs and company names to `.NS` / `.BO` tickers, and extracts your **Average Buy Price** as well as your **Lowest ("Best") Buy Price**.
- **Best-Price Zone Tracking:** Automatically flags stocks currently trading **at/below** or **within +3%** of your lowest buy price, alongside live NSE/BSE prices, unrealized P&L, 52-week high/low, 20/50/200 DMA, and 14-day RSI.
- **AI Portfolio Analyst:** Grounded AI insights over verified portfolio numbers — full portfolio review, single-stock analysis, interactive Q&A chat, and concise alert commentary.
- **Automated Telegram Alerts:** Configurable rules (`BELOW_BEST_BUY`, `NEAR_BEST_BUY`, `TARGET_PRICE`, `DROP_FROM_AVG_PCT`) with anti-spam cooldowns and NSE market-hours background scheduling.

## Quick Start

### 1. Start PostgreSQL
```bash
docker compose up -d postgres
```
*(Or point `DATABASE_URL` in `backend/.env` to your local PostgreSQL instance.)*

### 2. Configure Environment
Review `backend/.env` (created from `backend/.env.example`):
- `DATABASE_URL` — PostgreSQL connection string
- `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` — AI API config
- `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID` — can also be configured directly in the **Alerts & Telegram** UI tab (with a built-in **Detect Chat ID** helper).

### 3. Run FastAPI Backend
```powershell
cd backend
.\.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

### 4. Run Next.js Frontend
```powershell
cd frontend
npm run dev
```
Open `http://localhost:3000`.

### 5. Run Backend Tests
```powershell
cd backend
.\.venv\Scripts\python -m pytest
```


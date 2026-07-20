# 💰 Sangeeth Finance Bot

A Telegram finance tracker powered by **Gemini 2.0 Flash** (free) + **Python**.  
Tracks spending, savings, income, and budget limits — 100% free to run.

---

## Stack
| Component | Tool | Cost |
|---|---|---|
| Telegram Bot | python-telegram-bot | Free |
| AI Brain | Gemini 2.0 Flash | Free |
| Hosting | Railway / Render | Free tier |
| Storage | Local JSON file | Free |

---

## Setup (10 minutes)

### Step 1 — Get Telegram Bot Token
1. Open Telegram → search `@BotFather`
2. Send `/newbot`
3. Name it anything (e.g. `SangeethFinanceBot`)
4. Copy the token

### Step 2 — Get Gemini API Key (Free)
1. Go to https://aistudio.google.com/app/apikey
2. Click **Create API Key**
3. Copy it (no credit card needed)

### Step 3 — Get Your Telegram Chat ID
1. Start your bot on Telegram (send `/start`)
2. Open: `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates`
3. Find `"id"` under `"chat"` — that's your chat ID

### Step 4 — Deploy on Railway (Free)
1. Push this folder to a GitHub repo
2. Go to https://railway.app → New Project → Deploy from GitHub
3. Select your repo
4. Go to **Variables** tab → add:
   ```
   TELEGRAM_TOKEN = your_token_here
   GEMINI_API_KEY = your_key_here
   MY_CHAT_ID = your_chat_id_here
   ```
5. Railway auto-deploys — bot is live 24/7!

### Step 5 — Deploy on Render (Alternative Free Option)
1. Push to GitHub
2. Go to https://render.com → New → Web Service (or Background Worker)
3. Connect your repo
4. Add the same 3 environment variables
5. Build command: `pip install -r requirements.txt`
6. Start command: `python bot.py`

---

## How to Use

Just talk to your bot naturally on Telegram:

| You say | Bot does |
|---|---|
| `spent ₹120 on lunch` | Logs ₹120 under Food & Dining |
| `auto fare ₹45` | Logs ₹45 under Transport |
| `earned ₹5000 from client` | Logs freelance income |
| `saved ₹2000` | Logs savings |
| `summary` or `/summary` | Full monthly report |
| `set food budget to ₹4000` | Updates food budget limit |
| `set savings goal to ₹15000` | Updates savings goal |

---

## Categories
- 🍔 Food & Dining
- 🚌 Transport
- 🎮 Entertainment
- 🛒 Shopping
- 📚 Education
- 💻 Freelance Tools
- 🗂️ Misc
- 💼 Income
- 💰 Savings

---

## Default Budgets (edit in bot.py)
| Category | Limit |
|---|---|
| Food & Dining | ₹3000 |
| Transport | ₹1000 |
| Entertainment | ₹500 |
| Shopping | ₹1000 |
| Education | ₹1500 |
| Freelance Tools | ₹500 |
| Misc | ₹1000 |

---

## Local Testing
```bash
pip install -r requirements.txt
cp .env.example .env
# Fill in .env with your keys
python bot.py
```

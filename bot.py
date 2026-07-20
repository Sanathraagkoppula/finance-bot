import os
import json
import datetime
import logging
from telegram import Update
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    ContextTypes, filters
)
from google import genai
from google.genai import types

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ── Config ───────────────────────────────────────────────────────────────────
TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
DATA_FILE = "finance_data.json"

client = genai.Client(api_key=GEMINI_API_KEY)

# ── Data helpers ──────────────────────────────────────────────────────────────
def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    return {
        "transactions": [],
        "budgets": {
            "Food & Dining": 3000,
            "Transport": 1000,
            "Entertainment": 500,
            "Shopping": 1000,
            "Education": 1500,
            "Freelance Tools": 500,
            "Misc": 1000
        },
        "savings_goal": 10000
    }

def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)

def current_month():
    return datetime.datetime.now().strftime("%Y-%m")

def this_month_transactions(data):
    m = current_month()
    return [t for t in data["transactions"] if t["date"].startswith(m)]

def month_summary(data):
    txns = this_month_transactions(data)
    income  = sum(t["amount"] for t in txns if t["type"] == "income")
    savings = sum(t["amount"] for t in txns if t["type"] == "savings")
    expenses = {}
    for t in txns:
        if t["type"] == "expense":
            cat = t["category"]
            expenses[cat] = expenses.get(cat, 0) + t["amount"]
    total_spent = sum(expenses.values())
    return income, savings, expenses, total_spent

def build_context(data):
    income, savings, expenses, total_spent = month_summary(data)
    month    = datetime.datetime.now().strftime("%B %Y")
    budgets  = data["budgets"]

    budget_lines = "\n".join(
        f"  - {cat}: ₹{spent} spent / ₹{budgets.get(cat, '∞')} budget"
        for cat, spent in expenses.items()
    ) or "  No expenses yet"

    recent = data["transactions"][-10:]
    recent_lines = "\n".join(
        f"  [{t['date']}] {t['type'].upper()} ₹{t['amount']} — {t.get('category','')} {t.get('note','')}"
        for t in recent
    ) or "  None yet"

    savings_goal = data.get("savings_goal", 10000)
    return f"""
Current Month: {month}
Income this month: ₹{income}
Savings this month: ₹{savings} (goal: ₹{savings_goal})
Total Spent: ₹{total_spent}

Category Breakdown:
{budget_lines}

Budget Limits:
{chr(10).join(f'  - {k}: ₹{v}' for k,v in budgets.items())}

Last 10 transactions:
{recent_lines}
""".strip()

# ── Gemini brain ───────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """You are SangeethBot — a smart, friendly personal finance assistant on Telegram.

Your job: Track spending, savings, income, and budgets for Sangeeth.
Parse what the user says and respond with:
1. A short, punchy confirmation message with emojis
2. A JSON block at the END of your reply (ALWAYS include it, even for summaries)

## Categories:
Food & Dining, Transport, Entertainment, Shopping, Education, Freelance Tools, Misc

## JSON format — append at the end of EVERY reply:
```json
{
  "action": "log_expense" | "log_income" | "log_savings" | "set_budget" | "set_goal" | "none",
  "amount": 0,
  "category": "Food & Dining",
  "note": "brief note",
  "new_budget_category": "",
  "new_budget_amount": 0,
  "new_goal": 0
}
```

## Rules:
- Keep replies short and emoji-rich
- Show the running monthly total for that category after logging
- Alert with ⚠️ if a category exceeds its budget
- For summary/report: show clean breakdown, set action = "none"
- If unsure of category, pick the closest one
- Never ask follow-up questions — infer and log immediately
- Use ₹ symbol for all amounts
"""

async def ask_gemini(user_message: str, context_str: str) -> tuple[str, dict]:
    prompt = f"""Current finance data:
{context_str}

User message: {user_message}"""

    response = client.models.generate_content(
        model="gemini-2.0-flash-exp",
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.3,
            max_output_tokens=512
        )
    )

    raw = response.text.strip()
    action_data = {
        "action": "none", "amount": 0, "category": "", "note": "",
        "new_budget_category": "", "new_budget_amount": 0, "new_goal": 0
    }
    reply_text = raw

    if "```json" in raw:
        parts      = raw.split("```json")
        reply_text = parts[0].strip()
        json_part  = parts[1].split("```")[0].strip()
        try:
            action_data = json.loads(json_part)
        except Exception:
            pass
    elif "```" in raw:
        parts      = raw.split("```")
        reply_text = parts[0].strip()
        try:
            action_data = json.loads(parts[1].strip())
        except Exception:
            pass

    return reply_text, action_data

def apply_action(data, action_data):
    now      = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    action   = action_data.get("action", "none")
    amount   = float(action_data.get("amount", 0))
    category = action_data.get("category", "Misc")
    note     = action_data.get("note", "")

    if action == "log_expense" and amount > 0:
        data["transactions"].append({
            "type": "expense", "amount": amount,
            "category": category, "note": note, "date": now
        })
    elif action == "log_income" and amount > 0:
        data["transactions"].append({
            "type": "income", "amount": amount,
            "category": "Income", "note": note, "date": now
        })
    elif action == "log_savings" and amount > 0:
        data["transactions"].append({
            "type": "savings", "amount": amount,
            "category": "Savings", "note": note, "date": now
        })
    elif action == "set_budget":
        cat = action_data.get("new_budget_category", "")
        amt = action_data.get("new_budget_amount", 0)
        if cat and amt:
            data["budgets"][cat] = float(amt)
    elif action == "set_goal":
        goal = action_data.get("new_goal", 0)
        if goal:
            data["savings_goal"] = float(goal)

    save_data(data)

    # Budget alert check
    alerts = []
    if action == "log_expense":
        txns      = this_month_transactions(data)
        cat_total = sum(t["amount"] for t in txns if t["type"] == "expense" and t["category"] == category)
        limit     = data["budgets"].get(category)
        if limit and cat_total > limit:
            alerts.append(
                f"⚠️ *Budget Alert!* {category} is over limit!\n"
                f"Spent ₹{cat_total:.0f} / Budget ₹{limit:.0f}"
            )
    return alerts

# ── Telegram handlers ─────────────────────────────────────────────────────────
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = (
        "👋 Hey Sangeeth\\! I'm your *Finance Bot* 💰\n\n"
        "Just talk to me naturally:\n"
        "• `spent ₹120 on lunch` → logs food expense\n"
        "• `earned ₹5000 from client` → logs income\n"
        "• `saved ₹2000` → logs savings\n"
        "• `/summary` → monthly report\n"
        "• `set food budget to ₹4000` → updates limit\n\n"
        "I track everything for you 📊"
    )
    await update.message.reply_text(msg, parse_mode="MarkdownV2")

async def summary_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data    = load_data()
    income, savings, expenses, total_spent = month_summary(data)
    month   = datetime.datetime.now().strftime("%B %Y")
    budgets = data["budgets"]
    savings_goal = data.get("savings_goal", 10000)

    lines = [f"📋 *{month} Summary*\n"]
    lines.append(f"💼 Income:   ₹{income:,.0f}")
    lines.append(f"💰 Savings:  ₹{savings:,.0f} / ₹{savings_goal:,.0f} goal\n")
    lines.append("*Expenses:*")

    if expenses:
        for cat, amt in sorted(expenses.items(), key=lambda x: -x[1]):
            limit  = budgets.get(cat)
            over   = limit and amt > limit
            icon   = "🔴" if over else "🟢"
            status = f"⚠️ OVER BUDGET" if over else (f"/ ₹{limit:,.0f}" if limit else "")
            lines.append(f"  {icon} {cat}: ₹{amt:,.0f} {status}")
    else:
        lines.append("  No expenses yet this month\\!")

    lines.append(f"\n💸 Total Spent: ₹{total_spent:,.0f}")
    remaining = sum(budgets.values()) - total_spent
    lines.append(f"✅ Budget Left: ₹{max(remaining,0):,.0f}")

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_msg = update.message.text.strip()
    lower    = user_msg.lower()

    if lower in ["summary", "report"]:
        await summary_cmd(update, context)
        return

    data    = load_data()
    ctx_str = build_context(data)

    try:
        reply_text, action_data = await ask_gemini(user_msg, ctx_str)
        alerts = apply_action(data, action_data)

        await update.message.reply_text(reply_text, parse_mode="Markdown")
        for alert in alerts:
            await update.message.reply_text(alert, parse_mode="Markdown")

    except Exception as e:
        logger.error(f"Error: {e}")
        await update.message.reply_text("⚠️ Something went wrong, try again in a moment!")

async def weekly_report(context: ContextTypes.DEFAULT_TYPE):
    chat_id = os.environ.get("MY_CHAT_ID")
    if not chat_id:
        return
    data    = load_data()
    income, savings, expenses, total_spent = month_summary(data)
    week    = datetime.datetime.now().strftime("%d %B %Y")
    msg     = f"📅 *Weekly Update — {week}*\n\n"
    msg    += f"💼 Income:  ₹{income:,.0f}\n"
    msg    += f"💰 Savings: ₹{savings:,.0f}\n"
    msg    += f"💸 Spent:   ₹{total_spent:,.0f}\n\n"
    if expenses:
        msg += "*Top Categories:*\n"
        for cat, amt in sorted(expenses.items(), key=lambda x: -x[1])[:4]:
            msg += f"  • {cat}: ₹{amt:,.0f}\n"
    await context.bot.send_message(chat_id=int(chat_id), text=msg, parse_mode="Markdown")

# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start",   start))
    app.add_handler(CommandHandler("summary", summary_cmd))
    app.add_handler(CommandHandler("report",  summary_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    # Auto weekly report every Sunday at 8 PM
    app.job_queue.run_daily(
        weekly_report,
        time=datetime.time(hour=20, minute=0),
        days=(6,)
    )

    logger.info("✅ Finance Bot running!")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()

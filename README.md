# Singing Bowl Export Desk

A single-dashboard Flask app that searches the web for business leads (via
SerpAPI), scores and stores them in SQLite, and sends templated bulk
outreach emails with an attached PDF catalog via Gmail SMTP.

## Features
- **Header** — brand + Export CSV + Reset Database
- **Stats strip** — Total Leads, Contacted, Emails Sent, Failed
- **Connection status** — Search API (SerpAPI) and Send Mail (Gmail) indicators
- **Lead search** — keywords, countries, limit, seed URLs
- **Catalog upload** — PDF attached automatically to outreach emails
- **Compose panel** — editable subject + HTML template with merge tags:
  `{{ownerName}}`, `{{businessName}}`, `{{whatsappNumber}}`, `{{unsubscribeUrl}}`
- **Leads table** — Business/Website, Owner, Email, Phone, Country, Source,
  Score, Contacted, per-row Send + Delete
- **Live send status** — "Sending email to X..." updates as each email goes out
- **Settings page** — SerpAPI key, Gmail address + app password, sender name, WhatsApp number

## Run it locally

```bash
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Visit `http://127.0.0.1:5000`, then go to **Settings** and add:
- A free SerpAPI key from https://serpapi.com/ (100 searches/month free)
- Your Gmail address + a **Gmail App Password** (Google Account → Security →
  2-Step Verification → App passwords). Do NOT use your real Gmail password.

Leads are stored in `data/leads.db` (SQLite, created automatically). The
uploaded catalog is saved to `uploads/catalog.pdf`.

## Deploy for free (Render.com)

1. Push this project to a **public GitHub repo**.
2. Go to https://render.com → sign up free (no card required) → **New +** → **Web Service**.
3. Connect your GitHub repo.
4. Settings:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app`
5. Add Environment Variables (Render dashboard → Environment):
   - `SERPAPI_KEY` = your SerpAPI key
   - `EMAIL` = your Gmail address
   - `APP_PASS` = your Gmail app password
   - `WHATSAPP_NUMBER` = your WhatsApp contact number (optional)
   - `SENDER_NAME` = display name for outgoing emails (optional)
   - `FLASK_SECRET_KEY` = any random string
6. Click **Create Web Service**. Render builds it and gives you a public URL
   like `https://your-app.onrender.com` — that's your submission link.

Notes:
- The free tier sleeps after 15 minutes idle and takes ~30–50 seconds to wake
  on the next visit. Fine for demo/grading.
- SQLite on Render's free tier is **not guaranteed to persist** across
  deploys/restarts (ephemeral disk). That's fine for a class assignment; for
  real persistence later, switch to Render's free Postgres and swap `db.py`
  to use it instead of `sqlite3`.

# INSTA BOOST HUB — Telegram-only bot

Python + SQLite Telegram bot. No website and no Firebase.

## Features
- Reel promotion: ₹5 each, quantity 1–10
- Profile promotion: ₹49 each, quantity 1–5; approved profiles can be listed as Featured
- Collects Instagram URL and UPI transaction/reference ID
- Duplicate transaction IDs are blocked
- Admin receives order notifications with inline buttons
- Admin verifies payment manually, then approves/rejects promotion
- Customer can check recent orders and view featured profiles
- Contact details: Telegram @madhuxcode; Instagram @____madhu_patel____
- Admin numeric ID is configured as 588893056

This is a sponsored-discovery/advertising workflow. It does not sell or automate likes, followers, or views, and does not guarantee reach.

## Important hosting note: GitHub Actions is not 24/7 hosting
GitHub is suitable for storing the source code and running tests. GitHub Actions jobs are temporary and have time limits; a polling Telegram bot needs a continuously running process. Do not run this as a one-minute scheduled workflow: it can miss updates, hit limits, and cause duplicate polling.

Recommended:
1. Push this repository to GitHub.
2. Deploy the worker to an always-on Python host/VPS (Render background worker, Railway worker, or a VPS).
3. Set environment variables `BOT_TOKEN` and `ADMIN_ID=588893056`.
4. Attach persistent storage for `data/insta_boost_hub.sqlite3`.
5. Start command: `python run.py`.

GitHub Actions can still run CI/tests. The included workflow validates Python syntax.

## Run locally
Python 3.10+ recommended.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env`, set your BotFather token, then export variables (or use a dotenv runner; no dotenv dependency is included).

Linux/macOS:
```bash
export BOT_TOKEN="YOUR_BOT_TOKEN"
export ADMIN_ID="588893056"
python run.py
```

Windows PowerShell:
```powershell
$env:BOT_TOKEN="YOUR_BOT_TOKEN"
$env:ADMIN_ID="588893056"
python run.py
```

## Bot setup
1. Open Telegram and message `@BotFather`.
2. Run `/newbot`, choose a display name and unique username.
3. Copy the bot token.
4. Keep the token private. Add it only as a hosting secret named `BOT_TOKEN`.
5. Start your bot and send `/start`.
6. From the admin account (numeric ID 588893056), send `/admin`.

## Customer flow
`/start` → Promote Reel/Profile → Instagram URL → quantity → pay UPI → submit transaction ID.

UPI ID: `varshithapatel7@axl`.

The bot only records the transaction ID. Admin must independently check the payment in the receiving UPI app/bank account before pressing **Verify Payment**. A transaction ID by itself is not proof of payment. Never ask customers for UPI PINs or OTPs.

## Admin commands
- `/admin` — inline admin menu
- `/stats` — order and verified-revenue totals
- `/pending` — pending orders
- `/orders` — recent orders
- `/featured` — currently featured profiles
- `/help` — command list

Order buttons:
- Verify Payment / Reject Payment
- Approve Promotion / Reject Order
- Mark Featured (approved profile orders only)

## GitHub Actions
The workflow in `.github/workflows/ci.yml` checks syntax only. It intentionally does not run the bot continuously.

## Production checklist
- Use an always-on worker and persistent disk/volume for SQLite.
- Set a strong, private BotFather token in host secrets; never commit `.env`.
- Back up the SQLite database regularly.
- Restrict hosting dashboard access and rotate the token if exposed.
- Confirm payment in the actual receiving account before approval.
- Test with small test orders before public launch.

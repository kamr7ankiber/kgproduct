# KG PRODUCT HUNTER

Telegram bot starter for an automotive-accessories product research assistant.

## Railway environment variable

Set `TELEGRAM_BOT_TOKEN` to the token created with Telegram's official BotFather. Never commit the token to GitHub.

Optional:
- `DB_PATH` (default: `data.sqlite3`)
- `LOG_LEVEL` (default: `INFO`)

## Start command

```bash
python main.py
```

Users must send `/start` to the bot to subscribe. The starter schedules a 09:00 Asia/Baku daily status message. It intentionally does not invent product trends, supplier links, or prices; real trend and supplier data sources must be connected in the next development stage.

## Local run

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
# Set TELEGRAM_BOT_TOKEN in your environment, then:
python main.py
```

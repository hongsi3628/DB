"""Print the chat_id(s) of anyone who recently messaged the bot.

Send any message (e.g. /start) to your bot first, then run:
    python get_chat_id.py
Reads TELEGRAM_BOT_TOKEN from env or .env.
"""
import json
import os
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from send_telegram import load_dotenv  # noqa: E402

load_dotenv()
token = os.environ.get("TELEGRAM_BOT_TOKEN")
if not token:
    sys.exit("TELEGRAM_BOT_TOKEN not set (env or .env).")

try:
    with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/getUpdates", timeout=30) as r:
        data = json.load(r)
except urllib.error.HTTPError as e:
    sys.exit(f"Telegram API error: {e.code} {e.read().decode(errors='replace')} (401 = wrong token)")
except (urllib.error.URLError, TimeoutError) as e:
    sys.exit(f"Network error: {getattr(e, 'reason', e)}. Check the connection and retry.")

seen = {}
for u in data.get("result", []):
    msg = u.get("message") or u.get("channel_post") or {}
    chat = msg.get("chat")
    if chat:
        seen[chat["id"]] = chat.get("username") or chat.get("title") or chat.get("first_name")
if not seen:
    print("No messages found. Send /start to your bot in Telegram, then run this again.")
for cid, name in seen.items():
    print(f"chat_id={cid}  ({name})")

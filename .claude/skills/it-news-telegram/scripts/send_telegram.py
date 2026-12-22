"""Send a text message (and optionally a file) to Telegram.

Credentials come from environment variables, falling back to a .env file
in the current directory or any parent:
    TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

Usage:
    python send_telegram.py --text-file summary.txt [--document report.md]
    python send_telegram.py --text "hello"
    python send_telegram.py --check   # report whether credentials are set; sends nothing
"""
import argparse
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

MAX_LEN = 4000  # Telegram limit is 4096; leave headroom


def load_dotenv():
    for d in [Path.cwd(), *Path.cwd().parents]:
        env = d / ".env"
        if env.is_file():
            try:
                # utf-8-sig strips the BOM that PowerShell's Set-Content -Encoding UTF8 adds
                content = env.read_text(encoding="utf-8-sig")
            except UnicodeDecodeError:
                sys.exit(f"{env} is not UTF-8 (PowerShell 5.1 redirection writes UTF-16). "
                         "Re-save it as UTF-8 in Notepad or VS Code. See references/telegram-setup.md")
            for line in content.splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
            return


def api(token, method, data=None, files=None):
    url = f"https://api.telegram.org/bot{token}/{method}"
    if files:
        boundary = uuid.uuid4().hex
        body = b""
        for k, v in (data or {}).items():
            body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n").encode()
        for k, path in files.items():
            p = Path(path)
            ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
            body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"; "
                     f"filename=\"{p.name}\"\r\nContent-Type: {ctype}\r\n\r\n").encode()
            body += p.read_bytes() + b"\r\n"
        body += f"--{boundary}--\r\n".encode()
        req = urllib.request.Request(url, data=body, headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    else:
        req = urllib.request.Request(url, data=json.dumps(data or {}).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"Telegram API error ({method}): {e.code} {e.read().decode(errors='replace')}")
    except (urllib.error.URLError, TimeoutError) as e:
        reason = getattr(e, "reason", e)
        sys.exit(f"Network error ({method}): {reason}. Check the connection and retry.")


def split_text(text):
    chunks, cur = [], ""
    for para in text.split("\n"):
        while len(para) > MAX_LEN:
            if cur:
                chunks.append(cur); cur = ""
            chunks.append(para[:MAX_LEN]); para = para[MAX_LEN:]
        if len(cur) + len(para) + 1 > MAX_LEN:
            if cur:  # never queue an empty chunk; Telegram rejects empty text
                chunks.append(cur)
            cur = para
        else:
            cur = f"{cur}\n{para}" if cur else para
    if cur:
        chunks.append(cur)
    return chunks


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--text")
    g.add_argument("--text-file")
    ap.add_argument("--document", help="file to attach (e.g. the full .md report)")
    ap.add_argument("--caption", default="")
    ap.add_argument("--check", action="store_true",
                    help="only report whether credentials are set (values are not printed); sends nothing")
    a = ap.parse_args()

    load_dotenv()
    token, chat_id = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not a.check and a.text is None and not a.text_file and not a.document:
        ap.error("nothing to send: give --text, --text-file or --document (or --check)")
    if a.check:
        print(f"TELEGRAM_BOT_TOKEN: {'set' if token else 'missing'}")
        print(f"TELEGRAM_CHAT_ID: {'set' if chat_id else 'missing'}")
        sys.exit(0 if token and chat_id else 1)
    if not token or not chat_id:
        sys.exit("TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not set (env or .env). See references/telegram-setup.md")

    # Check every input before sending anything, so a missing attachment
    # doesn't fail after the summary is already sent (a retry would duplicate it).
    for label, path in (("--text-file", a.text_file), ("--document", a.document)):
        if path and not Path(path).is_file():
            print(f"{label} not found: {path}", file=sys.stderr)
            sys.exit(2)

    text = a.text if a.text is not None else (Path(a.text_file).read_text(encoding="utf-8") if a.text_file else None)
    sent = 0
    if text:
        for chunk in split_text(text.strip()):
            api(token, "sendMessage", {"chat_id": chat_id, "text": chunk, "disable_web_page_preview": True})
            sent += 1
    if a.document:
        api(token, "sendDocument", {"chat_id": chat_id, "caption": a.caption[:1000]}, {"document": a.document})
    print(f"OK: {sent} message(s)" + (f" + document {Path(a.document).name}" if a.document else ""))


if __name__ == "__main__":
    main()

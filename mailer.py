import os
import ssl
import smtplib
import time
import logging
from email.message import EmailMessage
import db
import json
import urllib.request

def deliver(item):
    if os.getenv("MAIL_PROVIDER", "brevo") == "brevo":
        payload = {"sender": {"email": os.environ["MAIL_FROM"]}, "to": [{"email": os.environ["MAIL_TO"]}], "subject": "LinkBox: nuevo enlace", "textContent": item["url"]}
        request = urllib.request.Request("https://api.brevo.com/v3/smtp/email", data=json.dumps(payload).encode(), headers={"api-key": os.environ["BREVO_API_KEY"], "Content-Type": "application/json", "Accept": "application/json"}, method="POST")
        with urllib.request.urlopen(request, timeout=20) as response:
            if response.status != 201:
                raise RuntimeError("Email provider did not accept message")
        return
    msg = EmailMessage()
    msg["From"] = os.environ["SMTP_USER"]
    msg["To"] = os.environ["MAIL_TO"]
    msg["Subject"] = "LinkBox: nuevo enlace"
    msg.set_content(item["url"])
    context = ssl.create_default_context()
    with smtplib.SMTP_SSL(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "465")), timeout=20, context=context) as smtp:
        smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        smtp.send_message(msg)

def process_one():
    item = db.claim()
    if item is None:
        return False
    try:
        deliver(item)
    except Exception:
        db.finish(item, False)
    else:
        db.finish(item, True)
    return True

def run():
    db.init()
    while True:
        try:
            if not process_one():
                time.sleep(15)
        except Exception:
            logging.warning("Queue temporarily unavailable")
            time.sleep(30)

if __name__ == "__main__":
    run()

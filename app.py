import os
import secrets
import html
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPBasic
from fastapi import Depends
from fastapi.security import HTTPBasicCredentials
import db
from linkbox_core import authorized, extract_links

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
basic = HTTPBasic()

@app.get("/health")
def health():
    with db.connect() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok"}

@app.post("/telegram")
async def telegram(request: Request):
    expected = os.getenv("TELEGRAM_WEBHOOK_SECRET", "")
    actual = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if not expected or not secrets.compare_digest(actual.encode(), expected.encode()):
        raise HTTPException(403)
    update = await request.json()
    if not authorized(update, os.getenv("TELEGRAM_USER_ID")):
        return {"ok": True}
    msg = update["message"]
    urls = extract_links(msg.get("text") or msg.get("caption") or "")
    from starlette.concurrency import run_in_threadpool
    count = await run_in_threadpool(db.save_links, urls)
    return {"method": "sendMessage", "chat_id": msg["chat"]["id"],
            "text": f"LinkBox: {count} enlaces nuevos guardados."}

@app.get("/", response_class=HTMLResponse)
def dashboard(credentials: HTTPBasicCredentials = Depends(basic)):
    password = os.getenv("PANEL_PASSWORD", "")
    if not password or not secrets.compare_digest(credentials.password.encode(), password.encode()):
        raise HTTPException(401, headers={"WWW-Authenticate": "Basic"})
    rows = []
    for item in db.recent():
        url = html.escape(item["url"], quote=True)
        status = "Enviado" if item["sent_at"] else "Pendiente"
        rows.append(f'<li><a rel="noopener noreferrer" href="{url}">{url}</a> — {status}</li>')
    return HTMLResponse('<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>LinkBox</title><h1>LinkBox</h1><ul>' + "".join(rows) + "</ul></html>", headers={"Cache-Control":"no-store","Content-Security-Policy":"default-src 'none'; frame-ancestors 'none'","Referrer-Policy":"no-referrer"})

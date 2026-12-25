import re
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

DOMAINS = ("instagram.com", "facebook.com", "fb.watch", "youtube.com", "youtu.be")
TRACKING = {"igsh", "igshid", "fbclid", "si", "feature", "mibextid"}

def canonicalize(raw):
    try:
        u = urlsplit(raw)
        host = (u.hostname or "").lower()
        if u.scheme != "https" or u.username or u.password or u.port not in (None, 443):
            return None
        if not any(host == d or host.endswith("." + d) for d in DOMAINS):
            return None
        params = [(k,v) for k,v in parse_qsl(u.query, keep_blank_values=True)
                  if k.lower() not in TRACKING and not k.lower().startswith("utm_")]
        return urlunsplit(("https", host, u.path or "/", urlencode(sorted(params)), ""))
    except ValueError:
        return None

def extract_links(message):
    return list(dict.fromkeys(link for raw in re.findall(r'https://[^\s<>"]+', message)
                              if (link := canonicalize(raw.rstrip(".,;!?)]}")))))

def authorized(update, allowed_id):
    msg = update.get("message") or {}
    return bool(allowed_id and msg.get("chat", {}).get("type") == "private"
                and str(msg.get("from", {}).get("id")) == str(allowed_id))

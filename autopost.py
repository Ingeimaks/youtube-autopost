"""Condivide i nuovi video YouTube (lunghi e Shorts) su Telegram e Facebook.

Legge il feed RSS pubblico del canale, confronta con state.json e pubblica
solo i video non ancora condivisi. Usa solo la libreria standard di Python.

Variabili d'ambiente:
  YT_CHANNEL_ID        ID del canale YouTube (inizia con UC)
  TELEGRAM_BOT_TOKEN   token del bot creato con @BotFather
  TELEGRAM_CHAT_ID     canale di destinazione, es. @Ingeimaks
  FB_PAGE_ID           ID della Pagina Facebook (facoltativo)
  FB_PAGE_TOKEN        token di accesso della Pagina (facoltativo)
  DRY_RUN=1            mostra cosa pubblicherebbe, senza pubblicare
"""

import html
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

STATE_FILE = Path(__file__).with_name("state.json")
FEED_URL = "https://www.youtube.com/feeds/videos.xml?channel_id={}"
NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
}
# Il feed contiene gli ultimi 15 video: ne ricordiamo di più per sicurezza.
MAX_REMEMBERED = 100


def message_for(video):
    """Testo del post Telegram (HTML). Modifica qui se vuoi un formato diverso."""
    title = html.escape(video["title"], quote=False)
    # Il link "watch" mostra sempre l'anteprima grande di YouTube su Telegram.
    url = f"https://www.youtube.com/watch?v={video['id']}"
    if video["is_short"]:
        return (
            "⚡ <b>NUOVO SHORT SUL CANALE</b> ⚡\n\n"
            f"🎬 <b>{title}</b>\n\n"
            f"▶️ Guardalo ora!\n{url}\n\n"
            "👍 Lascia un like e scrivimi cosa ne pensi nei commenti"
        )
    return (
        "📌 <b>È USCITO UN NUOVO VIDEO</b> 📌\n\n"
        f"🎬 <b>{title}</b>\n\n"
        f"▶️ Guardalo ora!\n{url}\n\n"
        "👍 Lascia un like e 🔔 attiva la campanella per non perdere i prossimi"
    )


def http_post(url, fields):
    """POST di un form. Restituisce (ok, corpo della risposta)."""
    data = urllib.parse.urlencode(fields).encode()
    request = urllib.request.Request(url, data=data)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return True, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return False, error.read().decode("utf-8", "replace")
    except urllib.error.URLError as error:
        return False, str(error.reason)


def fetch_videos(channel_id):
    """Video del feed, dal più vecchio al più recente."""
    url = FEED_URL.format(channel_id)
    last_error = None
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=30) as response:
                root = ET.fromstring(response.read())
            break
        except (urllib.error.URLError, ET.ParseError) as error:
            last_error = error
            time.sleep(5 * (attempt + 1))
    else:
        raise RuntimeError(f"Feed YouTube non raggiungibile: {last_error}")

    videos = []
    for entry in root.findall("atom:entry", NS):
        video_id = entry.findtext("yt:videoId", namespaces=NS)
        link = entry.find("atom:link[@rel='alternate']", NS)
        url = (
            link.get("href") if link is not None
            else f"https://www.youtube.com/watch?v={video_id}"
        )
        videos.append(
            {
                "id": video_id,
                "title": entry.findtext("atom:title", default="", namespaces=NS),
                "url": url,
                "is_short": "/shorts/" in url,
                "published": entry.findtext("atom:published", default="", namespaces=NS),
            }
        )
    videos.sort(key=lambda video: video["published"])
    return videos


def cover_for(video):
    """URL della copertina del video: la più grande disponibile."""
    for name in ("maxresdefault", "sddefault", "hqdefault"):
        url = f"https://i.ytimg.com/vi/{video['id']}/{name}.jpg"
        try:
            request = urllib.request.Request(url, method="HEAD")
            with urllib.request.urlopen(request, timeout=15) as response:
                if response.status == 200:
                    return url
        except urllib.error.URLError:
            continue
    return None


def post_telegram(video):
    """Invia la copertina come immagine con il testo sotto.

    L'anteprima automatica dei link YouTube su Telegram a volte non compare:
    con l'immagine allegata la copertina si vede sempre. Se l'immagine non
    si riesce a inviare, ripiega sul messaggio di solo testo.
    """
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    api = f"https://api.telegram.org/bot{token}"
    chat_id = os.environ["TELEGRAM_CHAT_ID"]
    text = message_for(video)

    cover = cover_for(video)
    if cover:
        ok, body = http_post(
            f"{api}/sendPhoto",
            {"chat_id": chat_id, "photo": cover, "caption": text, "parse_mode": "HTML"},
        )
        if ok:
            return ok, body
        print(f"[telegram] copertina non inviata ({body}), invio solo testo.")

    return http_post(
        f"{api}/sendMessage",
        {"chat_id": chat_id, "text": text, "parse_mode": "HTML"},
    )


def check_telegram():
    """Verifica token e permessi del bot SENZA inviare messaggi."""
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    api = f"https://api.telegram.org/bot{token}"
    ok, body = http_post(f"{api}/getMe", {})
    if not ok:
        return False, f"token non valido: {body}"
    bot = json.loads(body)["result"]
    ok, body = http_post(
        f"{api}/getChatMember",
        {"chat_id": os.environ["TELEGRAM_CHAT_ID"], "user_id": bot["id"]},
    )
    if not ok:
        return False, f"il bot @{bot['username']} non vede il canale: {body}"
    member = json.loads(body)["result"]
    can_post = member.get("status") == "creator" or member.get("can_post_messages", False)
    if not can_post:
        return False, f"il bot @{bot['username']} non ha il permesso di pubblicare nel canale"
    return True, f"bot @{bot['username']} collegato, può pubblicare nel canale"


def post_facebook(video):
    page_id = os.environ["FB_PAGE_ID"]
    return http_post(
        f"https://graph.facebook.com/{page_id}/feed",
        {
            "message": video["title"],
            "link": video["url"],
            "access_token": os.environ["FB_PAGE_TOKEN"],
        },
    )


DESTINATIONS = {
    "telegram": (post_telegram, ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID")),
    "facebook": (post_facebook, ("FB_PAGE_ID", "FB_PAGE_TOKEN")),
}

# Controlli eseguiti al primo avvio di una destinazione: non pubblicano nulla.
CHECKS = {"telegram": check_telegram}


def main():
    channel_id = os.environ.get("YT_CHANNEL_ID")
    if not channel_id:
        print("Manca YT_CHANNEL_ID.")
        return 1
    dry_run = os.environ.get("DRY_RUN") == "1"

    state = json.loads(STATE_FILE.read_text("utf-8")) if STATE_FILE.exists() else {}
    videos = fetch_videos(channel_id)
    print(f"Feed letto: {len(videos)} video.")
    failed = False

    for name, (post, required) in DESTINATIONS.items():
        if not all(os.environ.get(key) for key in required):
            print(f"[{name}] non configurato, salto.")
            continue

        # Primo avvio per questa destinazione: segna i video già esistenti
        # come condivisi, così non ripubblica quelli vecchi.
        if name not in state:
            if name in CHECKS:
                ok, detail = CHECKS[name]()
                print(f"[{name}] controllo: {detail}")
                if not ok:
                    failed = True
                    continue  # riprova il primo avvio al prossimo giro
            state[name] = [video["id"] for video in videos]
            print(f"[{name}] primo avvio: {len(videos)} video segnati come già condivisi.")
            continue

        seen = state[name]
        for video in videos:
            if video["id"] in seen:
                continue
            if dry_run:
                print(f"[{name}] PROVA, pubblicherei: {video['title']} -> {video['url']}")
                continue
            ok, body = post(video)
            if not ok:
                print(f"[{name}] ERRORE su {video['id']}: {body}")
                failed = True
                break  # riprova al prossimo giro, mantenendo l'ordine
            print(f"[{name}] pubblicato: {video['title']}")
            seen.append(video["id"])
        state[name] = seen[-MAX_REMEMBERED:]

    if dry_run and videos:
        # In prova mostra sempre come uscirebbe il post, senza inviarlo.
        examples = {video["is_short"]: video for video in videos}
        for video in examples.values():
            print("\n--- ANTEPRIMA del post Telegram (non inviato) ---")
            print(f"[immagine] {cover_for(video) or 'nessuna copertina, solo testo'}")
            print(message_for(video))

    if not dry_run:
        STATE_FILE.write_text(json.dumps(state, indent=2) + "\n", "utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

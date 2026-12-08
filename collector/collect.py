#!/usr/bin/env python3
"""Recolector de jugadores de Steam.

Cada corrida:
  1. Descarga el ranking oficial de los 100 juegos más jugados
     (ISteamChartsService/GetMostPlayedGames): puesto, puesto de la semana pasada
     y pico del día.
  2. Consulta los jugadores conectados ahora de cada uno
     (ISteamUserStats/GetNumberOfCurrentPlayers).
  3. Guarda todo en SQLite (data/telemetria.db) y exporta web/data/steam.json.

La API solo da el valor del momento: el historial se construye corriendo este
script cada cierto tiempo (cron/launchd o --loop). Con 100 juegos cada 15 min
son ~9,600 llamadas al día, lejos del límite de 100,000.

Uso:
  python3 collector/collect.py            # una corrida
  python3 collector/collect.py --loop 15  # cada 15 minutos, hasta Ctrl+C
"""
import argparse
import html
import json
import os
import re
import sqlite3
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from site_static import write_static

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "telemetria.db"
OUT_PATH = ROOT / "web" / "data" / "steam.json"
XBOX_OUT_PATH = ROOT / "web" / "data" / "xbox.json"
STORES_OUT_PATH = ROOT / "web" / "data" / "stores.json"

CHARTS_URL = "https://api.steampowered.com/ISteamChartsService/GetMostPlayedGames/v1/"
PLAYERS_URL = "https://api.steampowered.com/ISteamUserStats/GetNumberOfCurrentPlayers/v1/?appid={}"
DETAILS_URL = "https://store.steampowered.com/api/appdetails?appids={}&filters=basic&l=spanish"
STORE_CHARTS_URL = "https://store.steampowered.com/charts/"
XBOX_BROWSE_URL = "https://www.xbox.com/en-US/games/browse?PlayWith=XboxSeriesX%7CS&orderby={}"
XBOX_LISTS = {"most_popular": "MostPopular+desc", "most_wishlisted": "WishlistCountTotal+desc"}
TOP_SELLERS_API = "https://api.steampowered.com/IStoreTopSellersService/GetWeeklyTopSellers/v1/?input_json="


def top_sellers_url(country=None):
    """Más vendidos de la semana. El país va en el nivel superior: dentro de «context» Steam lo ignora y da la lista
    mundial. Steam solo publica algunos países (EE.UU., España, Brasil…); México, Argentina, Chile y Colombia no."""
    # Sin ningún país Steam responde vacío; con el país solo en «context» da la lista mundial.
    body = {"context": {"language": "english", "country_code": country or "US"}, "page_start": 0, "page_count": 50}
    if country:
        body["country_code"] = country
    return TOP_SELLERS_API + urllib.parse.quote(json.dumps(body))


PRICES_URL = "https://store.steampowered.com/api/appdetails?appids={}&cc={}&filters=price_overview"
PRICES_OUT_PATH = ROOT / "web" / "data" / "prices.json"
PRICES_EVERY = 6 * 3600   # Steam cambia precios una vez al día; se revisan cada 6 h
PRICE_COUNTRIES = ("mx", "us")
WISHLIST_URL = ("https://store.steampowered.com/search/results/?query&start=0&count=50"
                "&filter=popularwishlist&infinite=1&cc=us&l=english")
EPIC_FREE_URL = ("https://store-site-backend-static-ipv4.ak.epicgames.com/freeGamesPromotions"
                 "?locale=en-US&country=US&allowCountries=US")
STEAMSPY_URL = "https://steamspy.com/api.php?request=appdetails&appid={}"
INTEREST_OUT_PATH = ROOT / "web" / "data" / "interest.json"
HWSURVEY_OUT_PATH = ROOT / "web" / "data" / "hwsurvey.json"
TWITCH_OUT_PATH = ROOT / "web" / "data" / "twitch.json"
IGDB_OUT_PATH = ROOT / "web" / "data" / "igdb.json"
# Claves de una aplicación de Twitch (dev.twitch.tv/console). Sirven para Twitch y para IGDB.
# Se leen de variables de entorno (en GitHub: secretos del repositorio); nunca se guardan en el código.
TWITCH_CLIENT_ID = os.environ.get("TWITCH_CLIENT_ID", "").strip()
TWITCH_CLIENT_SECRET = os.environ.get("TWITCH_CLIENT_SECRET", "").strip()
TWITCH_TOP = 15          # juegos más vistos que se miden
TWITCH_PAGES = 3         # hasta 300 transmisiones por juego (las de más espectadores)
IGDB_EVERY = 12 * 3600
TWITCH_NOT_GAMES = {"Just Chatting", "IRL", "Music", "Art", "Talk Shows & Podcasts", "Sports", "Special Events", "ASMR",
                    "Travel & Outdoors", "Pools, Hot Tubs, and Beaches", "Software and Game Development", "Science & Technology",
                    "Makers & Crafting", "Food & Drink", "Slots", "Virtual Casino", "Politics", "Animals, Aquariums, and Zoos",
                    "Fitness & Health", "Beauty & Body Art", "Co-working & Studying", "Games + Demos", "Retro", "Always On"}
HWSURVEY_URL = "https://store.steampowered.com/hwsurvey/?platform=combined"
HWSURVEY_EVERY = 24 * 3600  # Valve la publica una vez al mes, en los primeros días
# Categorías de la encuesta: clave, nombre en la página, ¿orden natural (True) o por porcentaje?
HW_CATS = [("gpu", "Video Card Description", False), ("ram", "System RAM", True), ("vram", "VRAM", True),
           ("lang", "Language", False), ("res", "Primary Display Resolution", False), ("vr", "VR Headsets", False)]
# Artículos de Wikipedia (título en inglés; el de español sale de los enlaces entre idiomas)
WIKI_ITEMS = [
    ("console", "PlayStation 5"), ("console", "Nintendo Switch 2"), ("console", "Nintendo Switch"),
    ("console", "Xbox Series X and Series S"), ("console", "Steam Deck"),
    ("game", "Grand Theft Auto VI"), ("game", "Fortnite"), ("game", "Minecraft"), ("game", "Roblox"),
    ("game", "Call of Duty: Modern Warfare 4"), ("game", "EA Sports FC 27"), ("game", "Counter-Strike 2"),
    ("game", "Marvel Rivals"), ("game", "ARC Raiders"), ("game", "Battlefield 6"), ("game", "Mario Kart World"),
    ("game", "Pokémon Legends: Z-A"), ("game", "Hollow Knight: Silksong"), ("game", "Elden Ring"), ("game", "Grand Theft Auto V"),
]
WIKI_DAYS = 30
WIKI_EVERY = 20 * 3600
PAGEVIEWS_URL = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{}.wikipedia/all-access/user/{}/daily/{}/{}"
TRENDS_RSS = "https://trends.google.com/trending/rss?geo={}"
TRENDS_KEEP = 7 * 86400
# Palabras que marcan una búsqueda como de videojuegos (además de los juegos que sigue Ludoradar)
TREND_WORDS = ["playstation", "ps5", "ps4", "ps plus", "xbox", "game pass", "nintendo", "switch 2", "steam", "fortnite",
               "roblox", "minecraft", "gta", "grand theft auto", "free fire", "call of duty", "warzone", "pokemon", "pokémon",
               "videojuego", "videojuegos", "video game", "game awards", "twitch", "epic games", "zelda", "battlefield",
               "league of legends", "valorant", "genshin", "marvel rivals", "arc raiders", "elden ring", "hollow knight"]
IOS_URL = "https://itunes.apple.com/mx/rss/{}/limit=10/genre=6014/json"  # 6014 = Juegos; feed clásico de Apple
IOS_EVERY = 6 * 3600
FORTNITE_API = "https://api.fortnite.com/ecosystem/v1"
FORTNITE_OUT_PATH = ROOT / "web" / "data" / "fortnite.json"
FORTNITE_GENRES_EVERY = 3 * 3600  # el ranking de islas por género se renueva cada 3 h (la API limita peticiones)
FORTNITE_TOP = 3                   # islas por género
USER_AGENT = "GamePulse/0.3 (+https://github.com/RicardoAraoz/GamePulse)"  # Wikimedia pide un agente descriptivo

SERIES_TOP_N = 30  # juegos con serie temporal en el JSON


def make_ssl_context():
    """El Python de python.org en macOS no trae certificados raíz: usa certifi
    si está instalado o, si no, el paquete de certificados del sistema."""
    try:
        import certifi  # type: ignore

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        pass
    for cafile in ("/etc/ssl/cert.pem", "/opt/homebrew/etc/ca-certificates/cert.pem"):
        if os.path.exists(cafile):
            return ssl.create_default_context(cafile=cafile)
    return ssl.create_default_context()


SSL_CTX = make_ssl_context()


PROBLEMS = []  # fuentes que fallaron en esta corrida (para --strict)


def problem(msg):
    PROBLEMS.append(msg.strip(" !"))
    print(msg, file=sys.stderr)


def get_json(url, retries=3):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=20, context=SSL_CTX) as resp:
                return json.load(resp)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            # 4xx (p. ej. 404 en juegos sin estadísticas públicas): no reintentar
            no_retry = isinstance(exc, urllib.error.HTTPError) and 400 <= exc.code < 500 and exc.code != 429
            if no_retry or attempt == retries - 1:
                print(f"  ! falló {url}: {exc}", file=sys.stderr)
                return None
            time.sleep(2 * (attempt + 1))


def open_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS apps (
            appid INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            is_free INTEGER,
            fetched_at INTEGER
        );
        CREATE TABLE IF NOT EXISTS snapshots (
            ts INTEGER NOT NULL,
            appid INTEGER NOT NULL,
            players INTEGER NOT NULL,
            PRIMARY KEY (ts, appid)
        );
        CREATE TABLE IF NOT EXISTS charts (
            rollup_date INTEGER NOT NULL,
            appid INTEGER NOT NULL,
            rank INTEGER,
            last_week_rank INTEGER,
            peak_in_game INTEGER,
            PRIMARY KEY (rollup_date, appid)
        );
        CREATE TABLE IF NOT EXISTS online (
            ms INTEGER PRIMARY KEY,
            users INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS xbox_ranks (
            ts INTEGER NOT NULL,
            list TEXT NOT NULL,
            rank INTEGER NOT NULL,
            product_id TEXT NOT NULL,
            name TEXT NOT NULL,
            PRIMARY KEY (ts, list, rank)
        );
        CREATE TABLE IF NOT EXISTS online_peak (
            ms INTEGER PRIMARY KEY,
            peak INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS fortnite (
            ts INTEGER PRIMARY KEY,
            in_match INTEGER,
            in_client INTEGER
        );
        CREATE TABLE IF NOT EXISTS twitch (
            ts INTEGER NOT NULL,
            game_id TEXT NOT NULL,
            name TEXT,
            viewers INTEGER,
            streams INTEGER,
            es_viewers INTEGER,
            PRIMARY KEY (ts, game_id)
        );
        CREATE INDEX IF NOT EXISTS idx_snap_app ON snapshots (appid, ts);
        """
    )
    migrate_online_peak(db)
    return db


def migrate_online_peak(db):
    """Una sola vez: los picos de 72 h se guardaban con la hora de la captura; se pasan a la hora del punto más alto
    de esas 72 h, para que el resumen semanal cuente cada pico en la semana en que ocurrió."""
    if db.execute("PRAGMA user_version").fetchone()[0] >= 1:
        return
    fixed = {}
    for ms, peak in db.execute("SELECT ms, peak FROM online_peak").fetchall():
        row = db.execute("SELECT ms FROM online WHERE ms > ? AND ms <= ? ORDER BY users DESC, ms LIMIT 1",
                         (ms - 72 * 3600 * 1000, ms)).fetchone()
        at = row[0] if row else ms
        fixed[at] = max(peak, fixed.get(at, 0))
    db.execute("DELETE FROM online_peak")
    db.executemany("INSERT INTO online_peak VALUES (?, ?)", list(fixed.items()))
    db.execute("PRAGMA user_version = 1")
    db.commit()


def ensure_names(db, appids):
    # Los que quedaron como "App <id>" se reintentan
    known = {r[0] for r in db.execute("SELECT appid FROM apps WHERE name NOT LIKE 'App %'")}
    missing = [a for a in appids if a not in known]
    for appid in missing:
        data = get_json(DETAILS_URL.format(appid)) or {}
        info = (data.get(str(appid)) or {}).get("data") or {}
        name = info.get("name")
        if not name:
            # Juegos bloqueados por región en la tienda: SteamSpy sí trae el nombre
            spy = get_json(STEAMSPY_URL.format(appid)) or {}
            name = spy.get("name")
        name = name or f"App {appid}"
        db.execute(
            "INSERT OR REPLACE INTO apps VALUES (?, ?, ?, ?)",
            (appid, name, int(bool(info.get("is_free"))), int(time.time())),
        )
        time.sleep(1.6)  # la tienda tolera ~200 peticiones cada 5 min
    db.commit()
    if missing:
        print(f"  nombres nuevos: {len(missing)}")


def collect_online(db):
    """Usuarios conectados a toda la plataforma Steam.

    La página pública de charts de la tienda trae embebida la serie oficial
    (cada 30 min, últimas ~72 h) con el pico y el valor actual. La guardamos
    para acumular historial más allá de esas 72 h."""
    try:
        req = urllib.request.Request(STORE_CHARTS_URL, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as resp:
            page = resp.read().decode("utf-8", "ignore").replace('\\"', '"')
    except (urllib.error.URLError, TimeoutError) as exc:
        problem(f"  ! falló {STORE_CHARTS_URL}: {exc}")
        return
    start = page.find('"onlineUsers"')
    end = page.find('"nCurrent"', start)
    if start < 0 or end < 0:
        problem("  ! no se encontró la serie de usuarios conectados en la página de Steam")
        return
    block = page[start:end + 40]
    points = [(int(m), int(u)) for m, u in re.findall(r'"msDate":(\d+),"nUsers":(\d+)', block)]
    peak = re.search(r'"nPeak":(\d+)', block)
    db.executemany("INSERT OR REPLACE INTO online VALUES (?, ?)", points)
    if peak and points:
        # El pico de 72 h se guarda con la hora del punto más alto de la serie, no con la de la captura:
        # si no, un pico del domingo cuenta también para la semana siguiente en el resumen semanal.
        db.execute("INSERT OR REPLACE INTO online_peak VALUES (?, ?)", (max(points, key=lambda p: p[1])[0], int(peak.group(1))))
    db.commit()
    print(f"  usuarios conectados a Steam: {len(points)} puntos")


XBOX_EDITION = re.compile(
    r"\s*[:\-–]?\s*(?:(?:Ultimate|Standard|Deluxe|Gold|Premium|Complete|Definitive|Digital Deluxe|Cross-Gen)\s+Edition.*"
    r"|-\s*Free (?:Access|Starter Pack).*|-\s*Xbox$|\(Xbox[^)]*\)|\s+Lite$)$",
    re.IGNORECASE,
)


def clean_xbox_name(title):
    name = re.sub(r"[™®©]", "", title)
    for _ in range(2):
        name = XBOX_EDITION.sub("", name).strip()
    return re.sub(r"\s+", " ", name)


def fetch_xbox_list(order):
    """Ranking oficial de la tienda de Xbox (solo Series X|S, mercado EE.UU.).
    La página xbox.com trae embebido el orden y los datos de cada producto."""
    url = XBOX_BROWSE_URL.format(order)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (" + USER_AGENT + ")"})
        with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as resp:
            page = resp.read().decode("utf-8", "ignore")
    except (urllib.error.URLError, TimeoutError) as exc:
        problem(f"  ! falló {url}: {exc}")
        return None
    dec = json.JSONDecoder()
    m = re.search(r'"channelData":\{"BROWSE_CHANNELID=[^"]*":\{"type":2,"data":\{"products":', page)
    j = page.find('"productSummaries":')
    if not m or j < 0:
        problem(f"  ! la página de Xbox cambió de formato ({order})")
        return None
    products, _ = dec.raw_decode(page[m.end():])
    summaries, _ = dec.raw_decode(page[j + len('"productSummaries":'):])
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out, seen = [], set()
    for p in products:
        info = summaries.get(p["productId"], {})
        title = info.get("title")
        if not title:
            continue
        name = clean_xbox_name(title)
        if name.lower() in seen:  # misma obra en otra edición
            continue
        seen.add(name.lower())
        release = (info.get("releaseDate") or "")[:10]
        out.append({
            "rank": len(out) + 1,
            "name": name,
            "title": title,
            "product_id": p["productId"],
            "release_date": release or None,
            # solo con fecha futura; sin fecha no se sabe (p. ej. paquetes de un juego ya lanzado)
            "upcoming": bool(release) and release > today,
        })
    return {"url": url, "items": out}


def collect_xbox(db):
    ts = int(time.time())
    payload = {"generated_at": ts, "market": "en-US", "platform": "Xbox Series X|S"}
    for key, order in XBOX_LISTS.items():
        data = fetch_xbox_list(order)
        if not data:
            return
        payload[key] = data
        db.executemany(
            "INSERT OR REPLACE INTO xbox_ranks VALUES (?, ?, ?, ?, ?)",
            [(ts, key, it["rank"], it["product_id"], it["name"]) for it in data["items"]],
        )
    db.commit()
    XBOX_OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  Xbox: {len(payload['most_popular']['items'])} populares, {len(payload['most_wishlisted']['items'])} deseados")


def collect_steam_top_sellers(country=None):
    """Más vendidos de la semana en Steam por ingresos (mundial, o del país pedido). API pública sin key."""
    data = get_json(top_sellers_url(country))
    resp = (data or {}).get("response") or {}
    if not resp.get("ranks"):
        return None
    return {
        "week_start": resp.get("start_date"),
        "items": [{
            "rank": r["rank"], "appid": r["appid"], "name": re.sub(r"[™®]", "", r["item"].get("name") or ""),
            "last_week_rank": r.get("last_week_rank") or None,
            "weeks": r.get("consecutive_weeks"), "free": bool(r["item"].get("is_free")),
        } for r in resp["ranks"]],
    }


def collect_steam_wishlist():
    """Juegos más deseados de Steam (búsqueda «Top Wishlisted» de la tienda)."""
    data = get_json(WISHLIST_URL)
    page = (data or {}).get("results_html") or ""
    rows = re.findall(r'data-ds-appid="(\d+)".*?<span class="title">([^<]*)</span>.*?search_released[^>]*>\s*([^<]*?)\s*<',
                      page, re.S)
    if not rows:
        print("  ! la búsqueda de deseados de Steam cambió de formato", file=sys.stderr)
        return None
    return {"url": "https://store.steampowered.com/search/?filter=popularwishlist",
            "items": [{"rank": i + 1, "appid": int(a), "name": re.sub(r"[™®]", "", html.unescape(n)), "release": rel or None}
                      for i, (a, n, rel) in enumerate(rows)]}


def collect_epic_free():
    """Juegos gratis de la semana en la Epic Games Store, actuales y próximos."""
    data = get_json(EPIC_FREE_URL)
    try:
        elements = data["data"]["Catalog"]["searchStore"]["elements"]
    except (TypeError, KeyError):
        return None
    now = datetime.now(timezone.utc).isoformat()

    def offers(e, key):
        return [o for g in ((e.get("promotions") or {}).get(key) or []) for o in g.get("promotionalOffers", [])]

    def url(e):
        slug = ((e.get("catalogNs") or {}).get("mappings") or [{}])[0].get("pageSlug") or e.get("productSlug")
        return f"https://store.epicgames.com/en-US/p/{slug.split('/')[0]}" if slug else None

    current, upcoming = [], []
    for e in elements:
        for o in offers(e, "promotionalOffers"):
            if o["discountSetting"].get("discountPercentage") == 0 and o["startDate"] <= now < o["endDate"]:
                current.append({"name": e["title"], "url": url(e), "start": o["startDate"], "end": o["endDate"]})
        for o in offers(e, "upcomingPromotionalOffers"):
            if o["discountSetting"].get("discountPercentage") == 0:
                mystery = e["title"].lower().startswith("mystery game")
                upcoming.append({"name": "Juego sorpresa" if mystery else e["title"], "url": None if mystery else url(e),
                                 "start": o["startDate"], "end": o["endDate"]})
    return {"url": "https://store.epicgames.com/en-US/free-games",
            "current": current, "upcoming": sorted(upcoming, key=lambda x: x["start"])}


def collect_stores():
    """Escribe web/data/stores.json. Si una fuente falla se conserva su dato anterior
    (con su fecha), para que la página pueda marcarlo como atrasado."""
    try:
        prev = json.loads(STORES_OUT_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        prev = {}
    ts = int(time.time())
    out = {"generated_at": ts}
    for key, fn in (("steam_top_sellers", collect_steam_top_sellers),
                    ("steam_top_sellers_us", lambda: collect_steam_top_sellers("US")),
                    ("steam_top_sellers_es", lambda: collect_steam_top_sellers("ES")),
                    ("steam_wishlist", collect_steam_wishlist),
                    ("epic_free", collect_epic_free)):
        block = fn()
        if block:
            block["fetched_at"] = ts
            out[key] = block
        else:
            problem(f"  ! {key}: falló" + ("; se conserva el dato anterior" if key in prev else ""))
            if key in prev:
                out[key] = prev[key]
    STORES_OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  Tiendas: {len((out.get('steam_top_sellers') or {}).get('items', []))} más vendidos, "
          f"{len((out.get('steam_wishlist') or {}).get('items', []))} deseados, "
          f"{len((out.get('epic_free') or {}).get('current', []))} gratis en Epic")


def collect_prices(appids, names=None):
    """Precio y descuento en Steam México (MXN) y EE.UU. (USD) de los juegos que sigue Ludoradar.
    Endpoint público de la tienda; con filters=price_overview acepta varios juegos por llamada."""
    try:
        prev = json.loads(PRICES_OUT_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        prev = {}
    now = int(time.time())
    if (now - prev.get("fetched_at", 0) < PRICES_EVERY and prev.get("names")
            and set(map(str, appids)) <= set(prev.get("seen", []))):
        return
    out = {"fetched_at": now, "source": "https://store.steampowered.com/", "seen": sorted({str(a) for a in appids}),
           "names": {str(a): n for a, n in (names or {}).items() if n}}
    ok = 0
    for cc in PRICE_COUNTRIES:
        prices, free = {}, []
        ids = sorted(set(appids))
        for i in range(0, len(ids), 50):
            data = get_json(PRICES_URL.format(",".join(map(str, ids[i:i + 50])), cc)) or {}
            for a, v in data.items():
                if not (v or {}).get("success"):
                    continue
                po = (v.get("data") or {}).get("price_overview") if isinstance(v.get("data"), dict) else None
                if po:
                    prices[a] = [po["initial"] / 100, po["final"] / 100, po.get("discount_percent", 0)]
                else:
                    free.append(a)   # sin precio: gratuito o sin venta en la región
            time.sleep(1.5)
        if prices:
            ok += 1
            out[cc] = {"currency": "MXN" if cc == "mx" else "USD", "prices": prices, "no_price": free}
        elif cc in prev:
            out[cc] = prev[cc]
    if not ok:
        problem("  ! precios de Steam: fallaron" + ("; se conserva el dato anterior" if prev else ""))
        return
    PRICES_OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    mx = out.get("mx", {}).get("prices", {})
    print(f"  Precios de Steam: {len(mx)} juegos en MXN, {sum(1 for p in mx.values() if p[2] > 0)} con descuento")


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def collect_fortnite(db):
    """Fortnite Data API (oficial de Epic, pública y sin clave).

    - Jugadores de todo el ecosistema por hora: pico en partida (inMatch) y con el juego abierto (inClient).
      La API solo guarda 7 días, así que el historial vive en SQLite.
    - Islas de creadores mejor clasificadas en cada género (cada 3 h). Los modos propios de Epic (Battle Royale…)
      no están en esta API."""
    # Siempre se piden los 7 días que guarda Epic: así una corrida fallida no deja huecos en el historial
    since = datetime.fromtimestamp(time.time() - 7 * 86400 + 3600, timezone.utc).strftime("%Y-%m-%dT%H:00:00.000Z")
    data = get_json(f"{FORTNITE_API}/metrics/hour?from={since}")
    if not data or not data.get("inMatchPeakCCU"):
        problem("  ! Fortnite: sin datos del ecosistema")
        return
    client = {p["timestamp"]: p["value"] for p in data.get("inClientPeakCCU") or []}
    rows = []
    for p in data["inMatchPeakCCU"]:
        ts = int(datetime.strptime(p["timestamp"][:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp())
        if p["value"] is not None:
            rows.append((ts, p["value"], client.get(p["timestamp"])))
    db.executemany("INSERT OR REPLACE INTO fortnite VALUES (?, ?, ?)", rows)
    db.commit()

    prev = read_json(FORTNITE_OUT_PATH)
    genres, genres_at = prev.get("genres") or [], prev.get("genres_at") or 0
    now = int(time.time())
    if now - genres_at >= FORTNITE_GENRES_EVERY:
        titles = {i["code"]: i for g in genres for i in g.get("islands", [])}
        new_genres = []
        for g in (get_json(f"{FORTNITE_API}/genres") or {}).get("data", []):
            r = get_json(f"{FORTNITE_API}/genres/{g['slug']}/rankings?size={FORTNITE_TOP}") or {}
            islands = []
            for x in (r.get("data") or [])[:FORTNITE_TOP]:
                code = x["islandCode"]
                info = titles.get(code) or get_json(f"{FORTNITE_API}/islands/{code}") or {}
                m = get_json(f"{FORTNITE_API}/islands/{code}/metrics/hour/peak-ccu") or {}
                vals = [v["value"] for v in m.get("intervals") or [] if v.get("value") is not None]
                islands.append({"code": code, "rank": x.get("rank"), "title": info.get("title") or code,
                                "creator": info.get("creatorCode") or info.get("creator"),
                                "ccu": vals[-1] if vals else None, "peak_24h": max(vals) if vals else None})
                time.sleep(0.3)
            if islands:
                new_genres.append({"slug": g["slug"], "name": g.get("displayName") or g["slug"], "islands": islands})
        if new_genres:
            genres, genres_at = new_genres, now
        else:
            problem("  ! Fortnite: sin ranking de islas; se conserva el anterior")
    export_fortnite(db, genres, genres_at)
    print(f"  Fortnite: {rows[-1][1]:,} jugadores en partida (hora {datetime.fromtimestamp(rows[-1][0], timezone.utc):%H:%M} UTC)")


def export_fortnite(db, genres=None, genres_at=None):
    """web/data/fortnite.json: historial por hora (de SQLite), récord, pico de 24 h e islas por género."""
    if genres is None:
        prev = read_json(FORTNITE_OUT_PATH)
        genres, genres_at = prev.get("genres") or [], prev.get("genres_at") or 0
    rows = db.execute("SELECT ts, in_match, in_client FROM fortnite ORDER BY ts").fetchall()
    if not rows:
        return
    last = rows[-1]
    rec = max(rows, key=lambda r: r[1] or 0)
    day = [r[1] for r in rows if r[0] > last[0] - 86400 and r[1] is not None]
    payload = {
        "updated": last[0], "in_match": last[1], "in_client": last[2],
        "peak_24h": max(day) if day else None,
        "record": rec[1], "record_ts": rec[0], "history_since": rows[0][0],
        "history": [list(r) for r in rows[-24 * 120:]],  # hasta ~120 días por hora
        "genres_at": genres_at, "genres": genres,
        "source": "https://dev.epicgames.com/documentation/en-us/fortnite/using-fortnite-data-api-in-fortnite",
    }
    FORTNITE_OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def wiki_titles():
    """Título en español de cada artículo (enlaces entre idiomas de la Wikipedia en inglés)."""
    titles = [t for _, t in WIKI_ITEMS]
    d = get_json("https://en.wikipedia.org/w/api.php?action=query&format=json&redirects=1&prop=langlinks&lllang=es&lllimit=max&titles="
                 + urllib.parse.quote("|".join(titles))) or {}
    q = d.get("query") or {}
    redir = {r["from"]: r["to"] for r in q.get("redirects") or []}
    es = {p.get("title"): (p.get("langlinks") or [{}])[0].get("*") for p in (q.get("pages") or {}).values()}
    return {t: es.get(redir.get(t, t)) for t in titles}


def collect_wiki(prev):
    """Visitas diarias a artículos de consolas y juegos en Wikipedia en español e inglés (API de Wikimedia, sin clave)."""
    now = int(time.time())
    if now - (prev.get("wiki") or {}).get("fetched_at", 0) < WIKI_EVERY:
        return prev.get("wiki")
    end = datetime.fromtimestamp(now - 86400, timezone.utc)          # ayer: el día completo más reciente
    start = datetime.fromtimestamp(now - 86400 * WIKI_DAYS, timezone.utc)
    dates = [datetime.fromtimestamp(start.timestamp() + 86400 * i, timezone.utc).strftime("%Y-%m-%d") for i in range(WIKI_DAYS)]
    es_titles = wiki_titles()
    items = []
    for kind, en in WIKI_ITEMS:
        row = {"kind": kind, "name": en, "en_title": en, "es_title": es_titles.get(en)}
        for lang, title in (("en", en), ("es", es_titles.get(en))):
            if not title:
                row[lang] = None
                continue
            d = get_json(PAGEVIEWS_URL.format(lang, urllib.parse.quote(title.replace(" ", "_"), safe=""),
                                              start.strftime("%Y%m%d"), end.strftime("%Y%m%d"))) or {}
            by_day = {x["timestamp"][:8]: x["views"] for x in d.get("items") or []}
            row[lang] = [by_day.get(day.replace("-", ""), 0) for day in dates] if by_day else None
            time.sleep(0.2)
        items.append(row)
    if not any(r.get("en") for r in items):
        problem("  ! Wikipedia: sin visitas" + ("; se conservan las anteriores" if prev.get("wiki") else ""))
        return prev.get("wiki")
    print(f"  Wikipedia: {sum(1 for r in items if r.get('es'))} artículos en español, {sum(1 for r in items if r.get('en'))} en inglés")
    return {"fetched_at": now, "dates": dates, "items": items, "source": "https://wikimedia.org/api/rest_v1/"}


def trend_matcher():
    """Nombres de juegos que sigue Ludoradar + palabras de videojuegos, para quedarse solo con esas tendencias."""
    try:
        names = [k for k in json.loads((ROOT / "web" / "data" / "games.json").read_text(encoding="utf-8"))]
    except (OSError, json.JSONDecodeError):
        names = []
    words = [w.lower() for w in TREND_WORDS] + [n for n in names if len(n) >= 6]
    pat = re.compile(r"(?<![a-z0-9])(" + "|".join(re.escape(w) for w in sorted(set(words), key=len, reverse=True)) + r")(?![a-z0-9])")
    return pat


def norm_txt(t):
    import unicodedata
    t = unicodedata.normalize("NFKD", t.lower())
    return "".join(ch for ch in t if not unicodedata.combining(ch))


def collect_trends(prev):
    """Búsquedas en tendencia de Google (RSS público) en México y EE.UU., filtradas a videojuegos. Se guardan 7 días."""
    now = int(time.time())
    old = (prev.get("trends") or {}).get("items") or []
    pat = trend_matcher()
    keep = [x for x in old if now - x["last_seen"] < TRENDS_KEEP and pat.search(norm_txt(x["title"]))]
    seen_any = False
    for geo in ("MX", "US"):
        try:
            req = urllib.request.Request(TRENDS_RSS.format(geo), headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as resp:
                xml = resp.read().decode("utf-8", "ignore")
        except (urllib.error.URLError, TimeoutError) as exc:
            problem(f"  ! Google Trends {geo}: {exc}")
            continue
        seen_any = True
        for block in re.findall(r"<item>(.*?)</item>", xml, re.S):
            title = html.unescape((re.search(r"<title>(.*?)</title>", block, re.S) or [None, ""])[1]).strip()
            traffic = (re.search(r"<ht:approx_traffic>(.*?)</ht:approx_traffic>", block) or [None, ""])[1]
            # Solo el título de la búsqueda: las noticias asociadas mencionan de todo y dan falsos positivos
            if not title or not pat.search(norm_txt(title)):
                continue
            hit = next((x for x in keep if x["geo"] == geo and x["title"].lower() == title.lower()), None)
            if hit:
                hit["last_seen"], hit["traffic"] = now, traffic or hit["traffic"]
            else:
                keep.append({"geo": geo, "title": title, "traffic": traffic, "first_seen": now, "last_seen": now})
    if not seen_any:
        return prev.get("trends")
    keep.sort(key=lambda x: -x["last_seen"])
    print(f"  Google Trends: {len(keep)} búsquedas de videojuegos en los últimos 7 días")
    return {"fetched_at": now, "items": keep, "source": "https://trends.google.com/trending?geo=MX"}


def collect_ios(prev):
    """Top 10 de juegos para iPhone en México (gratis y por ingresos), del feed de Apple."""
    now = int(time.time())
    if now - (prev.get("ios") or {}).get("fetched_at", 0) < IOS_EVERY:
        return prev.get("ios")
    out = {"fetched_at": now, "source": "https://apps.apple.com/mx/charts/iphone/games-apps/6014"}
    for key, feed in (("free", "topfreeapplications"), ("grossing", "topgrossingapplications")):
        d = get_json(IOS_URL.format(feed)) or {}
        entries = (d.get("feed") or {}).get("entry") or []
        out[key] = [{"name": e["im:name"]["label"], "artist": (e.get("im:artist") or {}).get("label"),
                     "url": (e.get("id") or {}).get("label")} for e in entries]
    if not out["free"] and not out["grossing"]:
        problem("  ! App Store México: sin datos" + ("; se conservan los anteriores" if prev.get("ios") else ""))
        return prev.get("ios")
    print(f"  App Store México: {len(out['free'])} gratis, {len(out['grossing'])} por ingresos")
    return out


def collect_interest():
    prev = read_json(INTEREST_OUT_PATH)
    out = {"wiki": collect_wiki(prev), "trends": collect_trends(prev), "ios": collect_ios(prev)}
    INTEREST_OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def get_text(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US"})
        with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as resp:
            return resp.read().decode("utf-8", "ignore")
    except (urllib.error.URLError, TimeoutError) as exc:
        problem(f"  ! falló {url}: {exc}")
        return None


def parse_hwsurvey(page):
    """Lee la página pública de la Encuesta de hardware y software de Steam (HTML de Valve, sin API)."""
    page = re.sub(r"<!--.*?-->", "", page, flags=re.S)
    clean = lambda x: html.unescape(re.sub(r"<[^>]+>", "", x)).strip()
    pct = lambda x: float(clean(x).replace("%", "").replace("+", "") or 0)
    m = re.search(r"Steam Hardware &amp; Software Survey: ([A-Z][a-z]+ \d{4})|Steam Hardware & Software Survey: ([A-Z][a-z]+ \d{4})", page)
    if not m:
        return None
    month = datetime.strptime(m.group(1) or m.group(2), "%B %Y").strftime("%Y-%m")
    names = {k: clean(n) for k, n in re.findall(r'id="cat(\d+)_stats_row"[^>]*>.*?<div class="stats_col_left">(.*?)</div>', page, re.S)}
    row_re = re.compile(r'<div class="stats_col_mid data_row">(.*?)</div>\s*<div class="stats_col_right data_row">(.*?)</div>\s*'
                        r'<div class="stats_col_right2 data_row">(.*?)</div>', re.S)
    parts = re.split(r'id="(cat\d+|osversion)_details"', page)
    raw = {}
    os_totals = {}
    for k in range(1, len(parts), 2):
        key, body = parts[k], parts[k + 1].split("stats_hr_clear")[0]
        rows = [(clean(a), pct(b), pct(c)) for a, b, c in row_re.findall(body)]
        if key == "osversion":
            raw["OS"] = rows
            for g, v, ch in re.findall(r'<div class="stats_col_mid" style="[^"]*">(.*?)</div>\s*<div class="stats_col_right">(.*?)</div>\s*'
                                       r'<div class="stats_col_right2"><span[^>]*>(.*?)</span>', body, re.S):
                os_totals[{"OSX": "macOS"}.get(clean(g), clean(g))] = [pct(v), pct(ch)]
        else:
            raw[names.get(key[3:], key)] = rows
    cats = {}
    for key, name, ordinal in HW_CATS:
        rows = [r for r in raw.get(name, []) if r[1] > 0 and r[0] not in ("Unspecified", "Other")]
        if not ordinal:
            rows = sorted(rows, key=lambda r: -r[1])[:15]
        cats[key] = [{"name": n, "pct": v, "change": c} for n, v, c in rows]
    osver = sorted(raw.get("OS", []), key=lambda r: -r[1])[:8]
    cats["os"] = [{"name": n, "pct": v, "change": c} for n, v, c in osver]
    if not os_totals or not cats["gpu"]:
        return None
    lang = {r["name"]: r["pct"] for r in cats["lang"]}
    oses = dict((n, v) for n, v, _ in raw.get("OS", []))
    point = {"windows": os_totals.get("Windows", [None])[0], "macos": os_totals.get("macOS", [None])[0],
             "linux": os_totals.get("Linux", [None])[0], "steamos": oses.get("SteamOS 64 bit"),
             "win11": oses.get("Windows 11 64 bit"), "es_es": lang.get("Spanish - Spain"), "es_la": lang.get("Spanish - Latin America"),
             "en": lang.get("English"), "zh": lang.get("Simplified Chinese")}
    return month, os_totals, cats, point


def collect_hwsurvey():
    """Encuesta mensual de hardware y software de Steam (página pública de Valve). Guarda el mes actual y un historial."""
    prev = read_json(HWSURVEY_OUT_PATH)
    now = int(time.time())
    if now - prev.get("fetched_at", 0) < HWSURVEY_EVERY:
        return
    page = get_text(HWSURVEY_URL)
    parsed = parse_hwsurvey(page) if page else None
    if not parsed:
        problem("  ! Encuesta de Steam: no se pudo leer" + ("; se conserva la anterior" if prev else ""))
        return
    month, os_totals, cats, point = parsed
    history = prev.get("history") or {}
    history[month] = point
    out = {"fetched_at": now, "month": month, "os_totals": os_totals, "cats": cats,
           "history": dict(sorted(history.items())), "source": "https://store.steampowered.com/hwsurvey/"}
    HWSURVEY_OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  Encuesta de Steam ({month}): Windows {os_totals.get('Windows', ['?'])[0]} %, Linux {os_totals.get('Linux', ['?'])[0]} %")


_TWITCH_TOKEN = None


def twitch_token():
    """Token de aplicación (client credentials). Dura semanas; se pide uno por corrida."""
    global _TWITCH_TOKEN
    if _TWITCH_TOKEN is None:
        body = urllib.parse.urlencode({"client_id": TWITCH_CLIENT_ID, "client_secret": TWITCH_CLIENT_SECRET,
                                       "grant_type": "client_credentials"}).encode()
        try:
            req = urllib.request.Request("https://id.twitch.tv/oauth2/token", data=body, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=20, context=SSL_CTX) as resp:
                _TWITCH_TOKEN = json.load(resp).get("access_token") or ""
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            problem(f"  ! Twitch: no se pudo obtener el token ({exc}); revisa TWITCH_CLIENT_ID y TWITCH_CLIENT_SECRET")
            _TWITCH_TOKEN = ""
    return _TWITCH_TOKEN


def twitch_get(path, params):
    url = "https://api.twitch.tv/helix/" + path + "?" + urllib.parse.urlencode(params, doseq=True)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Client-Id": TWITCH_CLIENT_ID,
                                                   "Authorization": "Bearer " + twitch_token()})
        with urllib.request.urlopen(req, timeout=20, context=SSL_CTX) as resp:
            return json.load(resp)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        problem(f"  ! Twitch {path}: {exc}")
        return None


def igdb_query(endpoint, body):
    try:
        req = urllib.request.Request("https://api.igdb.com/v4/" + endpoint, data=body.encode(),
                                     headers={"User-Agent": USER_AGENT, "Client-ID": TWITCH_CLIENT_ID,
                                              "Authorization": "Bearer " + twitch_token(), "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as resp:
            return json.load(resp)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        problem(f"  ! IGDB {endpoint}: {exc}")
        return None


def collect_twitch(db):
    """Juegos más vistos en Twitch ahora: espectadores y transmisiones (API Helix). Se guarda cada hora en SQLite."""
    if not (TWITCH_CLIENT_ID and TWITCH_CLIENT_SECRET):
        print("  Twitch e IGDB: sin claves (TWITCH_CLIENT_ID / TWITCH_CLIENT_SECRET); se omiten")
        return
    if not twitch_token():
        return
    # La lista de Twitch mezcla categorías que no son juegos (Just Chatting, música, casino…): se quitan
    top = (twitch_get("games/top", {"first": 40}) or {}).get("data") or []
    top = [g for g in top if g.get("igdb_id") and g.get("name") not in TWITCH_NOT_GAMES][:TWITCH_TOP]
    ts = int(time.time()) // 3600 * 3600
    rows = []
    for g in top:
        viewers = streams = es = 0
        cursor = None
        for _ in range(TWITCH_PAGES):
            params = {"game_id": g["id"], "first": 100}
            if cursor:
                params["after"] = cursor
            d = twitch_get("streams", params) or {}
            data = d.get("data") or []
            for st in data:
                v = st.get("viewer_count") or 0
                viewers += v
                streams += 1
                if st.get("language") == "es":
                    es += v
            cursor = (d.get("pagination") or {}).get("cursor")
            if not cursor or len(data) < 100:
                break
        rows.append((ts, g["id"], g.get("name"), viewers, streams, es))
    if not rows:
        problem("  ! Twitch: sin datos")
        return
    db.executemany("INSERT OR REPLACE INTO twitch VALUES (?,?,?,?,?,?)", rows)
    db.commit()
    meta = {g["id"]: {"igdb_id": g.get("igdb_id"), "box": g.get("box_art_url")} for g in top}
    prev = read_json(TWITCH_OUT_PATH)
    prev_meta = prev.get("meta") or {}
    prev_meta.update(meta)
    TWITCH_OUT_PATH.write_text(json.dumps({"meta": prev_meta}, ensure_ascii=False), encoding="utf-8")
    print(f"  Twitch: {len(rows)} juegos, {sum(r[3] for r in rows):,} espectadores en sus transmisiones principales")


def export_twitch(db):
    """web/data/twitch.json: foto de la última hora, promedio de 7 días e historial por hora de los más vistos."""
    last = db.execute("SELECT MAX(ts) FROM twitch").fetchone()[0]
    if not last:
        return
    prev = read_json(TWITCH_OUT_PATH)
    meta = prev.get("meta") or {}
    now_rows = db.execute("SELECT game_id, name, viewers, streams, es_viewers FROM twitch WHERE ts = ? ORDER BY viewers DESC", (last,)).fetchall()
    week = dict(db.execute("SELECT game_id, CAST(AVG(viewers) AS INTEGER) FROM twitch WHERE ts > ? GROUP BY game_id", (last - 7 * 86400,)).fetchall())
    hist_ids = [r[0] for r in now_rows[:6]]
    hist = {}
    for gid in hist_ids:
        hist[gid] = db.execute("SELECT ts, viewers FROM twitch WHERE game_id = ? AND ts > ? ORDER BY ts", (gid, last - 7 * 86400)).fetchall()
    games = [{"id": gid, "name": name, "viewers": v, "streams": n, "es_viewers": es, "avg_7d": week.get(gid),
              "igdb_id": (meta.get(gid) or {}).get("igdb_id")} for gid, name, v, n, es in now_rows]
    out = {"meta": meta, "updated": last, "games": games, "history": {gid: [list(r) for r in rows] for gid, rows in hist.items()},
           "history_since": db.execute("SELECT MIN(ts) FROM twitch").fetchone()[0],
           "pages": TWITCH_PAGES, "source": "https://dev.twitch.tv/docs/api/reference/#get-streams"}
    TWITCH_OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def collect_igdb():
    """IGDB (de Twitch): próximos lanzamientos con más seguidores y juegos más agregados a «Quiero jugar»."""
    if not (TWITCH_CLIENT_ID and TWITCH_CLIENT_SECRET):
        return
    prev = read_json(IGDB_OUT_PATH)
    now = int(time.time())
    if now - prev.get("fetched_at", 0) < IGDB_EVERY or not twitch_token():
        return
    rel = igdb_query("release_dates", f"fields date,platform.name,game.id,game.name,game.slug,game.hypes;"
                     f" where date >= {now} & date < {now + 45 * 86400} & game != null; sort date asc; limit 500;") or []
    by_game = {}
    for r in rel:
        g = r.get("game") or {}
        if not g.get("id"):
            continue
        e = by_game.setdefault(g["id"], {"name": g.get("name"), "slug": g.get("slug"), "hypes": g.get("hypes") or 0,
                                         "date": r.get("date"), "platforms": []})
        e["date"] = min(e["date"] or r.get("date"), r.get("date") or e["date"])
        pl = (r.get("platform") or {}).get("name")
        if pl and pl not in e["platforms"]:
            e["platforms"].append(pl)
    upcoming = sorted((g for g in by_game.values() if g["hypes"] > 0), key=lambda g: -g["hypes"])[:15]
    upcoming.sort(key=lambda g: g["date"] or 0)
    # PopScore de IGDB: el id del tipo «Want to Play» se busca por nombre
    types = igdb_query("popularity_types", "fields id,name,popularity_source; limit 100;") or []
    want_id = next((t["id"] for t in types if "want to play" in (t.get("name") or "").lower()), None)
    want = []
    if want_id:
        prim = igdb_query("popularity_primitives", f"fields game_id,value; where popularity_type = {want_id}; sort value desc; limit 15;") or []
        ids = [p["game_id"] for p in prim if p.get("game_id")]
        names = {g["id"]: g for g in (igdb_query("games", f"fields name,slug,first_release_date; where id = ({','.join(map(str, ids))}); limit 15;") or [])} if ids else {}
        want = [{"name": (names.get(p["game_id"]) or {}).get("name"), "slug": (names.get(p["game_id"]) or {}).get("slug"),
                 "release": (names.get(p["game_id"]) or {}).get("first_release_date"), "value": p.get("value")}
                for p in prim if names.get(p["game_id"])]
    if not upcoming and not want:
        problem("  ! IGDB: sin datos" + ("; se conservan los anteriores" if prev else ""))
        return
    IGDB_OUT_PATH.write_text(json.dumps({"fetched_at": now, "upcoming": upcoming, "want": want, "source": "https://www.igdb.com/"},
                                        ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  IGDB: {len(upcoming)} próximos lanzamientos, {len(want)} en «Quiero jugar»")


def collect(db):
    ts = int(time.time())
    charts = get_json(CHARTS_URL)
    ranks = ((charts or {}).get("response") or {}).get("ranks") or []
    if not ranks:
        problem("  ! sin ranking de Steam; se omite esta corrida")
        return False
    collect_online(db)
    collect_xbox(db)
    collect_stores()
    rollup = charts["response"].get("rollup_date", ts)
    db.executemany(
        "INSERT OR REPLACE INTO charts VALUES (?, ?, ?, ?, ?)",
        [
            (rollup, r["appid"], r.get("rank"), r.get("last_week_rank"), r.get("peak_in_game"))
            for r in ranks
        ],
    )
    appids = [r["appid"] for r in ranks]
    ensure_names(db, appids)
    try:
        st = json.loads(STORES_OUT_PATH.read_text(encoding="utf-8"))
        items = [i for k in ("steam_top_sellers", "steam_top_sellers_us", "steam_top_sellers_es", "steam_wishlist")
                 for i in (st.get(k) or {}).get("items", [])]
    except (OSError, json.JSONDecodeError):
        items = []
    names = {i["appid"]: i.get("name") for i in items}
    if appids:
        names.update(dict(db.execute(f"SELECT appid, name FROM apps WHERE appid IN ({','.join('?' * len(appids))})", appids)))
    collect_prices(appids + [i["appid"] for i in items], names)
    collect_fortnite(db)
    collect_interest()
    collect_hwsurvey()
    collect_twitch(db)
    collect_igdb()

    rows = []
    for appid in appids:
        data = get_json(PLAYERS_URL.format(appid)) or {}
        resp = data.get("response") or {}
        if resp.get("result") == 1 and "player_count" in resp:
            rows.append((ts, appid, int(resp["player_count"])))
        time.sleep(0.1)
    db.executemany("INSERT OR REPLACE INTO snapshots VALUES (?, ?, ?)", rows)
    db.commit()
    print(f"  {datetime.now():%Y-%m-%d %H:%M} · {len(rows)} juegos guardados")
    return True


def downsample(points, max_points=400):
    """Agrupa en cubetas tomando el máximo, para no mandar miles de puntos."""
    if len(points) <= max_points:
        return points
    span = points[-1][0] - points[0][0]
    bucket = max(1, span // max_points)
    out = {}
    for t, v in points:
        k = t - (t % bucket)
        if k not in out or v > out[k]:
            out[k] = v
    return sorted(out.items())


def export(db):
    latest_rollup = db.execute("SELECT MAX(rollup_date) FROM charts").fetchone()[0]
    latest_ts = db.execute("SELECT MAX(ts) FROM snapshots").fetchone()[0]
    first_ts = db.execute("SELECT MIN(ts) FROM snapshots").fetchone()[0]
    if latest_rollup is None or latest_ts is None:
        return

    current = dict(db.execute("SELECT appid, players FROM snapshots WHERE ts = ?", (latest_ts,)))
    records = {
        appid: (players, ts)
        for appid, players, ts in db.execute(
            """SELECT appid, players, ts FROM snapshots s
               WHERE players = (SELECT MAX(players) FROM snapshots WHERE appid = s.appid)
               GROUP BY appid"""
        )
    }
    # pico de las últimas 24 h con las capturas de Ludoradar
    peak24 = dict(db.execute("SELECT appid, MAX(players) FROM snapshots WHERE ts > ? GROUP BY appid", (latest_ts - 86400,)))
    games = []
    for appid, rank, lw, peak, name in db.execute(
        """SELECT c.appid, c.rank, c.last_week_rank, c.peak_in_game, a.name
           FROM charts c JOIN apps a USING (appid)
           WHERE c.rollup_date = ? ORDER BY c.rank""",
        (latest_rollup,),
    ):
        rec = records.get(appid)
        games.append(
            {
                "appid": appid,
                "name": name,
                "rank": rank,
                "last_week_rank": lw if lw and lw > 0 else None,  # Steam usa -1/0 para "nuevo"
                "peak_today": peak,
                "current": current.get(appid),
                "peak_24h": peak24.get(appid),
                "record": rec[0] if rec else None,
                "record_ts": rec[1] if rec else None,
            }
        )

    series = {}
    for g in games[:SERIES_TOP_N]:
        pts = db.execute(
            "SELECT ts, players FROM snapshots WHERE appid = ? ORDER BY ts", (g["appid"],)
        ).fetchall()
        series[g["appid"]] = downsample(pts)

    totals = downsample(
        db.execute("SELECT ts, SUM(players) FROM snapshots GROUP BY ts ORDER BY ts").fetchall()
    )

    online_pts = db.execute("SELECT ms, users FROM online ORDER BY ms").fetchall()
    peak_row = db.execute("SELECT peak FROM online_peak ORDER BY ms DESC LIMIT 1").fetchone()

    payload = {
        "generated_at": latest_ts,
        "history_since": first_ts,
        "snapshots": db.execute("SELECT COUNT(DISTINCT ts) FROM snapshots").fetchone()[0],
        "rollup_date": latest_rollup,
        "games": games,
        "series": series,
        "totals": totals,
        "online": {
            "current": online_pts[-1][1] if online_pts else None,
            "current_ms": online_pts[-1][0] if online_pts else None,
            "peak_72h": peak_row[0] if peak_row else None,  # pico que reporta Steam en su ventana
            "history": downsample([(m // 1000, u) for m, u in online_pts], 800),
            "source": STORE_CHARTS_URL,
        },
        "source": {
            "ranking": CHARTS_URL,
            "players": "https://api.steampowered.com/ISteamUserStats/GetNumberOfCurrentPlayers/v1/",
        },
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(OUT_PATH)
    export_fortnite(db)
    export_twitch(db)
    print(f"  exportado {OUT_PATH.relative_to(ROOT)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--loop", type=float, metavar="MIN", help="repetir cada MIN minutos")
    parser.add_argument("--export-only", action="store_true", help="solo regenerar el JSON")
    parser.add_argument("--strict", action="store_true",
                        help="terminar con error si alguna fuente falló (para que GitHub Actions avise por correo)")
    args = parser.parse_args()

    db = open_db()
    if args.export_only:
        export(db)
        return
    while True:
        if collect(db):
            export(db)
        write_static()  # siempre: si una corrida falla, las páginas se arman con el último dato bueno
        if not args.loop:
            break
        PROBLEMS.clear()
        time.sleep(args.loop * 60)
    if args.strict and PROBLEMS:
        sys.exit("Fuentes con problemas: " + "; ".join(PROBLEMS))


if __name__ == "__main__":
    main()

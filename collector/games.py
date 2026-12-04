"""Páginas por juego de Ludoradar.

Junta, por nombre normalizado, lo que cada tienda publica de un juego (Steam, Xbox,
PlayStation Store, Nintendo) y escribe:
  - web/juego/<slug>/index.html  una página estática por juego (HTML con los datos en
                                 texto, para buscadores y asistentes de IA),
  - web/juegos/index.html        el índice de todos los juegos,
  - web/data/games.json          nombre normalizado -> slug, para enlazar desde la portada.

Todo sale de los JSON que ya exporta el recolector; no hace llamadas de red.
"""
import html
import json
import re
import shutil
import unicodedata
from datetime import datetime, timezone

import i18n
import ogimg
from i18n import T

SUFFIX = re.compile(r"\s+(x|enhanced|remastered|definitive edition|game of the year edition)$")
PS_CAT = {"ps5": "PS5", "ps4": "PS4", "psvr2": "PS VR2", "f2p": "gratuitos"}
PS_CAT_EN = {"ps5": "PS5", "ps4": "PS4", "psvr2": "PS VR2", "f2p": "free-to-play"}
PS_REGION = {"us": "EE.UU./Canadá", "eu": "Europa"}
PS_REGION_EN = {"us": "US/Canada", "eu": "Europe"}
NIN_ORDER = {"switch2": 0, "switch": 1, "wiiu": 2, "3ds": 3}


def e(s):
    return html.escape(str(s))


def clean(name):
    return re.sub(r"[™®©]", "", name or "").strip()


def norm(name):
    """Misma normalización que app.js: sirve para emparejar el juego entre tiendas."""
    n = unicodedata.normalize("NFKD", re.sub(r"[™®©]", "", name))  # antes de NFKD, que vuelve ™ en "TM"
    n = "".join(c for c in n if not unicodedata.combining(c)).lower()
    n = re.sub(r"[’`]", "'", n)
    n = re.sub(r"^tom clancy's\s+", "", n)
    n = re.sub(r"[^a-z0-9']+", " ", n).replace("'", "").strip()
    return SUFFIX.sub("", n)


def slugify(name):
    return re.sub(r"\s+", "-", norm(name)) or "juego"


def fdate(iso, lang=None):
    return i18n.fdate(iso, lang)


def fts(ts, lang=None):
    return fdate(datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d"), lang)


def num(v):
    return f"{v:,}"


def mill(v, lang=None):
    return i18n.mill(v, 2, lang)


def tx(en, k):
    """Texto de una entrada en el idioma activo (las entradas guardan español y, al lado, la versión _en)."""
    return en.get(k + "_en", en[k]) if i18n.is_en() else en[k]


def has_en(it):
    return all("list_en" in en for en in it["entries"])


def console_of(en):
    return en.get("console") or en["list"].replace("Más vendidos de ", "").replace(" (acumulado)", "")


# ---------------------------------------------------------------- reunir datos

def collect_games(steam, stores, xbox, plat, nin, known=None):
    games = {}

    def g(name):
        k = norm(name)
        if not k:
            return None
        if k not in games:
            games[k] = {"key": k, "name": clean(name), "entries": [], "appid": None,
                        "xbox_id": None, "steam": None, "series": None, "score": 0}
        return games[k]

    if steam:
        for x in steam["games"]:
            it = g(x["name"])
            it["name"] = clean(x["name"])  # el nombre de Steam manda
            it["appid"] = x["appid"]
            it["steam"] = x
            it["series"] = (steam.get("series") or {}).get(str(x["appid"]))
            it["score"] += 3
            it["entries"].append({
                "store": "Steam", "list": "Más jugados (top 100)", "pos": x["rank"],
                "detail": (f"{num(x['current'])} jugadores conectados" if x.get("current") else "Sin conteo público en vivo"),
                "when": fts(steam["generated_at"], "es"), "src": "https://store.steampowered.com/charts/mostplayed",
                "list_en": "Most played (top 100)",
                "detail_en": (f"{num(x['current'])} players online" if x.get("current") else "No public live count"),
                "when_en": fts(steam["generated_at"], "en")})
    if stores and stores.get("steam_top_sellers"):
        t = stores["steam_top_sellers"]
        for x in t["items"]:
            it = g(x["name"])
            it["appid"] = it["appid"] or x["appid"]
            it["score"] += 2
            prev = x.get("last_week_rank")
            move = ("nuevo en la lista" if prev is None else
                    f"subió {prev - x['rank']} puestos" if prev > x["rank"] else
                    f"bajó {x['rank'] - prev} puestos" if prev < x["rank"] else "mismo puesto que la semana anterior")
            move_en = ("new on the list" if prev is None else
                       f"up {prev - x['rank']} places" if prev > x["rank"] else
                       f"down {x['rank'] - prev} places" if prev < x["rank"] else "same place as the previous week")
            it["entries"].append({
                "store": "Steam", "list": "Más vendidos de la semana (mundial)", "pos": x["rank"],
                "detail": move + (" · gratuito, cuenta lo que vende dentro del juego" if x.get("free") else ""),
                "when": f"semana del {fts(t['week_start'], 'es')}", "src": "https://store.steampowered.com/charts/topselling/global",
                "list_en": "Weekly top sellers (worldwide)",
                "detail_en": move_en + (" · free-to-play, counts in-game sales" if x.get("free") else ""),
                "when_en": f"week of {fts(t['week_start'], 'en')}"})
    if stores and stores.get("steam_wishlist"):
        w = stores["steam_wishlist"]
        for x in w["items"]:
            it = g(x["name"])
            it["appid"] = it["appid"] or x["appid"]
            it["score"] += 1
            rel = x.get("release")
            tba = not rel or re.search(r"to be announced|coming soon", rel, re.I)
            it["entries"].append({
                "store": "Steam", "list": "Más deseados", "pos": x["rank"],
                "detail": "sin fecha anunciada" if tba else f"lanzamiento: {rel}",
                "when": fts(w["fetched_at"], "es"), "src": w["url"],
                "list_en": "Most wishlisted", "detail_en": "no release date announced" if tba else f"release: {rel}",
                "when_en": fts(w["fetched_at"], "en")})
    if xbox:
        for key, label, label_en in (("most_popular", "Más populares (Series X|S, EE.UU.)", "Most popular (Series X|S, US)"),
                                     ("most_wishlisted", "Más deseados (Series X|S, EE.UU.)", "Most wishlisted (Series X|S, US)")):
            for x in (xbox.get(key) or {}).get("items", []):
                it = g(x["name"])
                it["xbox_id"] = it["xbox_id"] or x.get("product_id")
                it["score"] += 2 if key == "most_popular" else 1
                det = det_en = ""
                if x.get("upcoming") and x.get("release_date"):
                    det = f"sale el {fdate(x['release_date'], 'es')}"
                    det_en = f"out {fdate(x['release_date'], 'en')}"
                it["entries"].append({
                    "store": "Xbox", "list": label, "pos": x["rank"], "detail": det,
                    "when": fts(xbox["generated_at"], "es"), "src": xbox[key]["url"],
                    "list_en": label_en, "detail_en": det_en, "when_en": fts(xbox["generated_at"], "en")})
    if plat and plat.get("ps_store"):
        ps = plat["ps_store"]
        for cat in ps["categories"]:
            for region in ("us", "eu"):
                for i, name in enumerate(cat.get(region) or []):
                    it = g(name)
                    it["score"] += 1
                    it["entries"].append({
                        "store": "PlayStation", "list": f"Más descargados {PS_CAT.get(cat['id'], cat['id'])} · {PS_REGION[region]}",
                        "pos": i + 1, "detail": "", "when": fdate(ps["month"], "es"), "src": ps["source"],
                        "list_en": f"Most downloaded {PS_CAT_EN.get(cat['id'], cat['id'])} · {PS_REGION_EN[region]}",
                        "detail_en": "", "when_en": fdate(ps["month"], "en")})
    if nin:
        for p in sorted(nin["platforms"], key=lambda p: NIN_ORDER.get(p["id"], 9)):
            for i, t in enumerate(p["titles"]):
                it = g(t["name"])
                it["score"] += 2
                it["entries"].append({
                    "store": "Nintendo", "list": f"Más vendidos de {p['name']} (acumulado)", "pos": i + 1,
                    "detail": f"{mill(t['units'], 'es')} de unidades vendidas", "units": t["units"],
                    "when": f"al {fdate(p['as_of'], 'es')}", "src": nin["source"], "console": p["name"],
                    "list_en": f"{p['name']} best sellers (lifetime)", "detail_en": f"{mill(t['units'], 'en')} units sold",
                    "when_en": f"as of {fdate(p['as_of'], 'en')}"})

    # slugs únicos y estables: un juego ya publicado conserva su dirección
    known = known or {}
    used = set(known.values())
    for it in sorted(games.values(), key=lambda x: -x["score"]):
        if it["key"] in known:
            it["slug"] = known[it["key"]]
            continue
        base_slug = slugify(it["name"])
        slug, n = base_slug, 2
        while slug in used:
            slug, n = f"{base_slug}-{n}", n + 1
        used.add(slug)
        it["slug"] = slug
    return games


# ---------------------------------------------------------------- HTML

HEAD = """<!doctype html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self' https://gc.zgo.at 'sha256-Wle35vBIL9sHTTEr4idGoZK1qdTZLsGG/OJS0sBm5GQ='; style-src 'self' 'unsafe-inline'; img-src 'self' data: https://gamepulse.goatcounter.com; connect-src 'self' https://gamepulse.goatcounter.com; font-src 'self'; object-src 'none'; base-uri 'self'; form-action 'none'; upgrade-insecure-requests">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <title>{title}</title>
  <meta name="description" content="{desc}">
  <link rel="canonical" href="{url}">
{alts}  <meta property="og:type" content="website">
  <meta property="og:locale" content="{locale}">
  <meta property="og:site_name" content="Ludoradar">
  <meta property="og:title" content="{title}">
  <meta property="og:description" content="{desc}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="{img}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:image" content="{img}">
  <link rel="icon" href="{root}favicon.svg" type="image/svg+xml">
  <link rel="apple-touch-icon" href="{root}apple-touch-icon.png">
  <link rel="stylesheet" href="{root}styles.css">
  <script>try{{var t=localStorage.getItem("theme");if(t)document.documentElement.dataset.theme=t}}catch(_){{}}</script>
{extra_head}</head>
<body>
  <header class="topbar">
    <div class="wrap topbar-inner">
      <a class="brand" href="{rel}" aria-label="{home_label}">
        <span class="brand-mark" aria-hidden="true"><svg viewBox="0 0 20 20"><path d="M2 14 L6 9 L9 12 L13 5 L18 10" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg></span>
        Ludoradar
      </a>
      <nav class="nav" aria-label="{nav_label}">
{nav}      </nav>
      {switch}
      <button class="theme-toggle" id="themeToggle" type="button" aria-label="{theme_label}">
        <svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="4" fill="currentColor"/><path d="M10 1.5v2M10 16.5v2M1.5 10h2M16.5 10h2M4 4l1.4 1.4M14.6 14.6 16 16M4 16l1.4-1.4M14.6 5.4 16 4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>
      </button>
    </div>
  </header>
"""


def ld_json(ld):
    """JSON-LD seguro dentro de <script>: «<» como \\u003c para que ningún nombre pueda cerrar la etiqueta."""
    return json.dumps(ld, ensure_ascii=False).replace("<", "\\u003c")


def head_html(title, desc, es_path, base, extra_head="", img=None):
    """Cabecera común de las páginas generadas, en el idioma activo. es_path: la ruta en español ("juego/x/")."""
    root, rel = i18n.rels(es_path)
    links = [("#consolas", T("Consolas", "Consoles")), ("#populares", T("Lo más popular", "Most popular")),
             ("#vendidos", T("Más vendidos", "Top sellers")), (i18n.seg("juegos") + "/", T("Juegos", "Games")),
             ("fortnite/", "Fortnite"), (i18n.seg("semana") + "/", T("Semana", "Week")), (i18n.seg("comparar") + "/", T("Comparar", "Compare"))]
    nav = "".join(f'        <a href="{rel}{h}">{t}</a>\n' for h, t in links)
    return HEAD.format(
        lang=i18n.LANG, locale=T("es_MX", "en_US"), title=html.escape(title), desc=html.escape(desc),
        url=base + i18n.to_lang(es_path), alts=i18n.alternates(base, es_path), root=root, rel=rel,
        extra_head=extra_head + ANALYTICS, img=img or f"{base}og.png", nav=nav, switch=i18n.switch_link(es_path),
        home_label=T("Ludoradar, inicio", "Ludoradar, home"), nav_label=T("Secciones", "Sections"),
        theme_label=T("Cambiar tema", "Toggle theme"))


def foot_html(es_path):
    root, rel = i18n.rels(es_path)
    s = i18n.seg
    return (f'  <footer class="wrap site-foot">\n'
            f'    <p>{T("Ludoradar junta los datos que publica cada plataforma, con su fuente y su fecha. Las tiendas solo publican posiciones; las cifras vienen de Steam (jugadores) y Nintendo (unidades vendidas).", "Ludoradar gathers the data each platform publishes, with its source and date. Stores only publish positions; the figures come from Steam (players) and Nintendo (units sold).")}</p>\n'
            f'    <p><a href="{rel}">{T("Inicio", "Home")}</a> · <a href="{rel}{s("juegos")}/">{T("Juegos", "Games")}</a> · '
            f'<a href="{rel}fortnite/">{T("Jugadores de Fortnite", "Fortnite players")}</a> · <a href="{rel}{s("semana")}/">{T("Resumen semanal", "Weekly summary")}</a> · <a href="{rel}{s("comparar")}/">{T("Comparaciones", "Comparisons")}</a> · '
            f'<a href="{rel}{s("acerca")}/">{T("Acerca de y metodología", "About and methodology")}</a> · '
            f'<a href="{rel}{s("legal")}/">{T("Aviso legal y privacidad", "Legal notice and privacy")}</a></p>\n'
            f'    <p class="fine">{T("© 2026 Ludoradar. Todos los derechos reservados sobre el diseño, los textos, las gráficas y el código. Los datos son de sus fuentes y los nombres de juegos y marcas, de sus dueños.", "© 2026 Ludoradar. All rights reserved on the design, text, charts and code. The data belongs to its sources and game names and trademarks to their owners.")}</p>\n'
            f'  </footer>\n  <script src="{root}game.js" defer></script>\n</body>\n</html>\n')


BRAND = {"Steam": "steam", "Xbox": "xbox", "PlayStation": "playstation", "Nintendo": "nintendo"}
STORE_ORDER = ["Steam", "Xbox", "PlayStation", "Nintendo"]


def is_played(en):
    return en["store"] == "Steam" and en["list"].startswith("Más jugados")


def lower1(txt):
    return txt[0].lower() + txt[1:]


STEAM_SINCE = None  # inicio del historial de Ludoradar (timestamp); lo pone write_game_pages


def since_txt():
    return T(f"desde el {fts(STEAM_SINCE)}", f"since {fts(STEAM_SINCE)}") if STEAM_SINCE else ""


def record_when(s):
    """«4 de diciembre de 2026» o «4 de diciembre de 2026 · desde el 1 de diciembre de 2026» si el historial empezó antes."""
    when = fts(s["record_ts"])
    if STEAM_SINCE and fts(STEAM_SINCE) != when:
        return when, since_txt()
    return when, ""


def new_record(s):
    """El máximo histórico es distinto del pico de 24 h (si no, son el mismo dato y no se repite)."""
    return bool(s.get("record") and s.get("record_ts") and s["record"] > (s.get("peak_24h") or 0))


def kpis(it):
    tiles = []
    s = it["steam"]
    if s and s.get("current"):
        tiles.append(("steam", "Steam", f"{num(s['current'])}", T("Jugadores conectados ahora", "Players online now"),
                      T(f"Puesto {s['rank']} de los más jugados", f"Rank {s['rank']} among the most played")))
        if s.get("peak_24h"):
            tiles.append(("steam", "Steam", num(s["peak_24h"]), T("Pico de las últimas 24 h", "Peak in the last 24 h"),
                          T("Capturas de Ludoradar", "Ludoradar snapshots")))
        if new_record(s):
            tiles.append(("steam", "Steam", num(s["record"]), T("Máximo registrado", "Highest recorded"),
                          " · ".join(x for x in record_when(s) if x)))
    elif s:
        tiles.append(("steam", "Steam", f"#{s['rank']}", T("Más jugados en Steam", "Most played on Steam"),
                      T("Sin conteo público de jugadores en vivo", "No public live player count")))
    best = {}
    for en in it["entries"]:
        if is_played(en):
            continue
        b = best.get(en["store"])
        if not b or en["pos"] < b["pos"]:
            best[en["store"]] = en
    for store in STORE_ORDER:
        en = best.get(store)
        if not en or (store == "Steam" and s and len(tiles) >= 1 and en["list"].startswith("Más deseados") and s.get("current")):
            continue
        if store == "Nintendo":
            tiles.append(("nintendo", "Nintendo", f"{en['units']:,.2f}".rstrip("0").rstrip(".") + " M",
                          T("Unidades vendidas", "Units sold"), console_of(en) + T(f" · puesto {en['pos']}", f" · rank {en['pos']}")))
        else:
            tiles.append((BRAND[store], store, f"#{en['pos']}", tx(en, "list"), tx(en, "when")))
    return tiles[:4]


PRICES = {}  # web/data/prices.json; lo pone write_game_pages


def money(v, cur):
    txt = f"{v:,.2f}".replace(".00", "")
    return f"${txt} MXN" if cur == "MXN" else f"US${txt}"


def price_text(it):
    """Precio en Steam México (y EE.UU.) con su descuento, si Ludoradar lo tiene."""
    a = str(it["appid"]) if it["appid"] else None
    mx = ((PRICES.get("mx") or {}).get("prices") or {}).get(a) if a else None
    if not mx or not PRICES.get("fetched_at"):
        return []
    us = ((PRICES.get("us") or {}).get("prices") or {}).get(a)
    ini, fin, off = mx
    when = fts(PRICES["fetched_at"])
    if off > 0:
        es = f"En Steam México cuesta {money(fin, 'MXN')} con {off}% de descuento (precio normal: {money(ini, 'MXN')})"
        en = f"On Steam Mexico it costs {money(fin, 'MXN')} with a {off}% discount (regular price: {money(ini, 'MXN')})"
    else:
        es, en = f"En Steam México cuesta {money(fin, 'MXN')}", f"On Steam Mexico it costs {money(fin, 'MXN')}"
    if us:
        es += f"; en la tienda de EE.UU., {money(us[1], 'USD')}" + (f" (−{us[2]}%)" if us[2] else "")
        en += f"; in the US store, {money(us[1], 'USD')}" + (f" (−{us[2]}%)" if us[2] else "")
    return [T(f"{es}. Precio consultado el {when}.", f"{en}. Price checked on {when}.")]


def facts_text(it):
    out = []
    s = it["steam"]
    if s:
        lw = s.get("last_week_rank")
        if s.get("current"):
            out.append(T(f"En Steam tiene {num(s['current'])} jugadores conectados y ocupa el puesto {s['rank']} de los juegos más jugados"
                         + (f" (la semana anterior estaba en el {lw})" if lw else "") + ".",
                         f"On Steam it has {num(s['current'])} players online and ranks #{s['rank']} among the most played games"
                         + (f" (it was #{lw} the previous week)" if lw else "") + "."))
        else:
            out.append(T(f"Ocupa el puesto {s['rank']} de los juegos más jugados de Steam; Steam no publica su conteo en vivo.",
                         f"It ranks #{s['rank']} among Steam's most played games; Steam doesn't publish its live count."))
        if s.get("peak_today"):
            out.append(T(f"Su pico reportado en el último corte diario de Steam fue de {num(s['peak_today'])} jugadores.",
                         f"Its reported peak in Steam's latest daily snapshot was {num(s['peak_today'])} players."))
    out += price_text(it)
    for en in it["entries"]:
        if is_played(en):
            continue
        if en["store"] == "Nintendo":
            out.append(T(f"Nintendo reporta {en['detail']} en {console_of(en)} ({en['when']}); es su puesto {en['pos']} entre los más vendidos de esa consola.",
                         f"Nintendo reports {tx(en, 'detail')} on {console_of(en)} ({tx(en, 'when')}); it's number {en['pos']} among that console's best sellers."))
        else:
            d = tx(en, "detail")
            extra = f" ({d})" if d else ""
            out.append(T(f"{en['store']}: puesto {en['pos']} en {lower1(en['list'])}{extra}, {en['when']}.",
                         f"{en['store']}: number {en['pos']} in {lower1(tx(en, 'list'))}{extra}, {tx(en, 'when')}."))
    return out


def store_links(it):
    links = []
    if it["appid"]:
        links.append(f'<a href="https://store.steampowered.com/app/{it["appid"]}/" target="_blank" rel="noopener">{T("Ver en Steam", "View on Steam")}</a>')
    if it["xbox_id"]:
        links.append(f'<a href="https://www.xbox.com/en-US/games/store/x/{e(it["xbox_id"])}" target="_blank" rel="noopener">{T("Ver en la tienda de Xbox", "View on the Xbox Store")}</a>')
    return links


def platforms_of(it):
    p = []
    for en in it["entries"]:
        name = {"Steam": "PC (Steam)", "Xbox": "Xbox Series X|S", "PlayStation": "PlayStation"}.get(en["store"])
        if en["store"] == "Nintendo":
            name = console_of(en)
        if name and name not in p:
            p.append(name)
    return p


def indexable(it):
    """Solo se indexan páginas con una cifra propia o presencia en varias listas; las demás serían páginas casi vacías."""
    s = it["steam"]
    return bool((s and (s.get("current") or s.get("peak_today"))) or any(en.get("units") for en in it["entries"])
                or len(it["entries"]) >= 2)


def answer(it, was=False):
    """La respuesta directa: el dato principal del juego en una frase que se entiende sola (en pasado si ya no está en las listas)."""
    name, s = it["name"], it["steam"]
    if s and s.get("current") and not was and s.get("peak_24h"):
        head = T(f"{name} tiene {num(s['current'])} jugadores conectados en Steam ahora y es el número {s['rank']} de los más jugados. ",
                 f"{name} has {num(s['current'])} players online on Steam right now and is number {s['rank']} among the most played. ")
        if new_record(s):
            when = ", ".join(x for x in record_when(s) if x)
            return head + T(f"En las últimas 24 horas llegó a {num(s['peak_24h'])}; su máximo registrado por Ludoradar es {num(s['record'])} ({when}).",
                            f"In the last 24 hours it reached {num(s['peak_24h'])}; its highest count recorded by Ludoradar is {num(s['record'])} ({when}).")
        since = f" ({since_txt()})" if since_txt() else ""
        return head + T(f"En las últimas 24 horas llegó a {num(s['peak_24h'])}, el máximo que Ludoradar le ha registrado{since}.",
                        f"In the last 24 hours it reached {num(s['peak_24h'])}, the highest Ludoradar has recorded for it{since}.")
    if s and s.get("current"):
        return T(f"{name} {'tenía' if was else 'tiene'} {num(s['current'])} jugadores conectados en Steam y {'era' if was else 'es'} el número {s['rank']} "
                 "de los juegos más jugados de Steam.",
                 f"{name} {'had' if was else 'has'} {num(s['current'])} players online on Steam and {'was' if was else 'is'} number {s['rank']} "
                 "among Steam's most played games.")
    nin = next((en for en in it["entries"] if en["store"] == "Nintendo"), None)
    if nin:
        return T(f"Nintendo {'reportaba' if was else 'reporta'} {nin['detail']} de {name} en {console_of(nin)} ({nin['when']}).",
                 f"Nintendo {'reported' if was else 'reports'} {tx(nin, 'detail')} for {name} on {console_of(nin)} ({tx(nin, 'when')}).")
    en = min(it["entries"], key=lambda x: x["pos"])
    return T(f"{name} {'estaba' if was else 'está'} en el puesto {en['pos']} de {en['store']}: {lower1(en['list'])} ({en['when']}).",
             f"{name} {'was' if was else 'is'} number {en['pos']} on {en['store']}: {lower1(tx(en, 'list'))} ({tx(en, 'when')}).")


def join_and(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + T(" y ", " and ") + items[-1]


def game_page(it, base, updated, related, updated_iso, img=None, stale=None):
    es_path = f"juego/{it['slug']}/"
    root, rel = i18n.rels(es_path)
    G, GS = i18n.seg("juego"), i18n.seg("juegos")
    url = base + i18n.to_lang(es_path)
    name = it["name"]
    stores = sorted({en["store"] for en in it["entries"]}, key=STORE_ORDER.index)
    s = it["steam"]
    lead = []
    if s and s.get("current"):
        lead.append(T(f"{num(s['current'])} jugadores en Steam ahora", f"{num(s['current'])} players on Steam now"))
    nin = next((en for en in it["entries"] if en["store"] == "Nintendo"), None)
    if nin:
        lead.append(T(f"{mill(nin['units'])} vendidas en {console_of(nin)}", f"{mill(nin['units'])} sold on {console_of(nin)}"))
    what = ([T("jugadores", "players")] if s and s.get("current") else []) + ([T("ventas", "sales")] if nin else []) + [T("ranking", "rankings")]
    title = f"{name}: {join_and(what)} {T('en', 'on')} {', '.join(stores)} | Ludoradar"
    if s and s.get("current") and not stale:
        # formato de lo que más se busca: «jugadores de X hoy» / «X player count»
        title = T(f"{name}: jugadores en Steam hoy, pico y récord | Ludoradar", f"{name} player count today: Steam players, peak and record | Ludoradar")
    desc = (T(f"{name} en datos oficiales: ", f"{name} in official data: ") + ("; ".join(lead) + "; " if lead else "") +
            T(f"su posición en los rankings de {', '.join(stores)}, con fuente y fecha.",
              f"its position in the {', '.join(stores)} rankings, with source and date."))[:300]
    if s and s.get("current") and not stale and s.get("peak_24h"):
        desc = T(f"¿Cuántos jugadores tiene {name}? {num(s['current'])} en Steam ahora, pico de {num(s['peak_24h'])} en 24 horas"
                 + (f" y máximo registrado de {num(s['record'])}" if s.get("record") else "") + ". Datos oficiales de Steam con fecha e historial.",
                 f"How many people play {name}? {num(s['current'])} on Steam right now, a 24-hour peak of {num(s['peak_24h'])}"
                 + (f" and a recorded high of {num(s['record'])}" if s.get("record") else "") + ". Official Steam data with date and history.")
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "@id": f"{url}#page", "url": url, "name": title, "description": desc, "inLanguage": i18n.LANG,
         "dateModified": updated_iso, "isPartOf": {"@type": "WebSite", "@id": f"{base}#site", "name": "Ludoradar", "url": base},
         "publisher": {"@type": "Organization", "@id": f"{base}#org", "name": "Ludoradar", "url": base},
         "about": {"@id": f"{url}#game"}, "breadcrumb": {"@id": f"{url}#crumbs"}},
        {"@type": "VideoGame", "@id": f"{url}#game", "name": name, "url": url,
         "gamePlatform": platforms_of(it),
         **({"sameAs": [f"https://store.steampowered.com/app/{it['appid']}/"]} if it["appid"] else {})},
        {"@type": "BreadcrumbList", "@id": f"{url}#crumbs", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Ludoradar", "item": base + i18n.to_lang("")},
            {"@type": "ListItem", "position": 2, "name": T("Juegos", "Games"), "item": base + i18n.to_lang("juegos/")},
            {"@type": "ListItem", "position": 3, "name": name, "item": url}]},
    ]}
    extra = f'  <script type="application/ld+json">{ld_json(ld)}</script>\n'
    # sin indexar: páginas casi vacías, o en inglés con texto que solo existe en español (juegos que salieron antes de la versión en inglés)
    if not indexable(it) or (i18n.is_en() and not has_en(it)):
        extra += '  <meta name="robots" content="noindex, follow">\n'
    if it["series"] and not stale:
        extra += f'  <script src="{root}vendor/echarts-5.5.1.min.js" defer></script>\n'
    out = [head_html(title, desc, es_path, base, extra, img)]
    out.append('  <main class="wrap game">\n')
    out.append(f'    <nav class="crumbs" aria-label="{T("Ruta", "Breadcrumb")}"><a href="{rel}">Ludoradar</a> › <a href="{rel}{GS}/">{T("Juegos", "Games")}</a> › <span>{e(name)}</span></nav>\n')
    out.append(f'    <section class="game-hero">\n      <h1>{e(name)}</h1>\n')
    if stale:
        out.append(T(f'      <p class="lede">{e(name)} ya no aparece en ninguna de las listas oficiales que sigue Ludoradar desde el '
                     f'<time datetime="{stale}">{fdate(stale)}</time>. Su último dato registrado: {e(answer(it, was=True))}</p>\n',
                     f'      <p class="lede">{e(name)} hasn\'t appeared on any of the official lists Ludoradar follows since '
                     f'<time datetime="{stale}">{fdate(stale)}</time>. Its last recorded figure: {e(answer(it, was=True))}</p>\n'))
    else:
        out.append(f'      <p class="lede">{e(answer(it))} {T("Datos oficiales de", "Official data from")} {e(join_and(stores))}, '
                   f'{T("actualizados el", "updated")} <time datetime="{updated_iso}">{updated}</time>.</p>\n')
    links = store_links(it)
    if links:
        out.append(f'      <p class="game-links">{" · ".join(links)}</p>\n')
    out.append("    </section>\n")
    tiles = [] if stale else kpis(it)
    if tiles:
        out.append('    <div class="kpis game-kpis">\n')
        for br, plat, val, metric, note in tiles:
            out.append(f'      <div class="kpi" data-brand="{br}"><div class="kpi-platform">{plat}</div>'
                       f'<div class="kpi-value">{e(val)}</div><div class="kpi-metric">{e(metric)}</div>'
                       f'<div class="kpi-note">{e(note)}</div></div>\n')
        out.append("    </div>\n")
    if it["series"] and not stale:
        pts = it["series"]
        out.append(f'    <section class="card">\n      <header class="card-head"><div><h2>{T(f"Historial de jugadores de {e(name)} en Steam", f"{e(name)} player count history on Steam")}</h2>'
                   f'<p class="sub">{T(f"Jugadores conectados en cada captura de Ludoradar, desde el {fts(pts[0][0])}.", f"Players online in each Ludoradar snapshot, since {fts(pts[0][0])}.")}</p></div>'
                   f'<span class="badge badge-real">{T("Oficial", "Official")} · Steam Web API</span></header>\n'
                   f'      <div class="chart" id="gameChart" role="img" aria-label="{T("Línea con los jugadores conectados en Steam a lo largo del tiempo", "Line with players online on Steam over time")}"></div>\n'
                   f'      <script type="application/json" id="gameSeries">{json.dumps(pts)}</script>\n'
                   f'      <footer class="card-foot"><span>{T("El historial empieza cuando Ludoradar comenzó a registrar este juego; se llena con el tiempo.", "The history starts when Ludoradar began tracking this game; it fills in over time.")}</span></footer>\n'
                   "    </section>\n")
    # Dónde aparece (tabla sin colores, bordes simples)
    h2 = T("Dónde aparecía", "Where it appeared") if stale else T("Dónde aparece", "Where it appears")
    out.append(f'    <section class="card">\n      <header class="card-head"><div><h2>{h2}</h2>'
               f'<p class="sub">{T("Su posición en cada lista oficial. Las tiendas publican el orden, no las cifras de venta.", "Its position on each official list. Stores publish the order, not sales figures.")}</p></div></header>\n'
               f'      <div class="table-plain"><table><thead><tr><th>{T("Tienda", "Store")}</th><th>{T("Lista", "List")}</th><th class="num">{T("Puesto", "Rank")}</th>'
               f'<th>{T("Detalle", "Detail")}</th><th>{T("Fecha del dato", "Data date")}</th></tr></thead><tbody>\n')
    for en in it["entries"]:
        out.append(f'        <tr><td>{e(en["store"])}</td><td><a href="{e(en["src"])}" target="_blank" rel="noopener">{e(tx(en, "list"))}</a></td>'
                   f'<td class="num">{en["pos"]}</td><td>{e(tx(en, "detail")) or "—"}</td><td>{e(tx(en, "when"))}</td></tr>\n')
    out.append("      </tbody></table></div>\n    </section>\n")
    # Datos clave en texto
    out.append(f'    <section class="card">\n      <header class="card-head"><div><h2>{T("Datos clave", "Key facts")}</h2></div></header>\n      <ul class="facts">\n')
    for f in facts_text(it):
        out.append(f"        <li>{e(f)}</li>\n")
    out.append("      </ul>\n    </section>\n")
    if related:
        out.append(f'    <section class="card">\n      <header class="card-head"><div><h2>{T("Otros juegos", "Other games")}</h2></div></header>\n      <ul class="related">\n')
        for r in related:
            out.append(f'        <li><a href="{rel}{G}/{r["slug"]}/">{e(r["name"])}</a></li>\n')
        out.append("      </ul>\n    </section>\n")
    out.append("  </main>\n")
    out.append(foot_html(es_path))
    return "".join(out)


def index_page(games, base, updated, updated_iso, gone=()):
    es_path = "juegos/"
    root, rel = i18n.rels(es_path)
    G = i18n.seg("juego")
    title = T("Todos los juegos: jugadores, ventas y rankings | Ludoradar", "All games: players, sales and rankings | Ludoradar")
    desc = T("Índice de juegos con sus datos oficiales en Steam, Xbox, PlayStation Store y Nintendo: jugadores, unidades vendidas y posiciones en cada tienda.",
             "Index of games with their official data on Steam, Xbox, PlayStation Store and Nintendo: players, units sold and positions on each store.")
    url = base + i18n.to_lang(es_path)
    ordered = sorted(games, key=lambda x: norm(x["name"]))
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "@id": f"{url}#page", "url": url, "name": title, "description": desc, "inLanguage": i18n.LANG,
         "dateModified": updated_iso, "isPartOf": {"@type": "WebSite", "@id": f"{base}#site", "name": "Ludoradar", "url": base},
         "publisher": {"@type": "Organization", "@id": f"{base}#org", "name": "Ludoradar", "url": base},
         "breadcrumb": {"@id": f"{url}#crumbs"}, "mainEntity": {"@id": f"{url}#list"}},
        {"@type": "ItemList", "@id": f"{url}#list", "numberOfItems": len(ordered), "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": it["name"], "url": f"{base}{i18n.to_lang('juego/' + it['slug'] + '/')}"}
            for i, it in enumerate(ordered)]},
        {"@type": "BreadcrumbList", "@id": f"{url}#crumbs", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Ludoradar", "item": base + i18n.to_lang("")},
            {"@type": "ListItem", "position": 2, "name": T("Juegos", "Games"), "item": url}]},
    ]}
    extra = f'  <script type="application/ld+json">{ld_json(ld)}</script>\n'
    out = [head_html(title, desc, es_path, base, extra)]
    out.append('  <main class="wrap game">\n')
    out.append(f'    <nav class="crumbs" aria-label="{T("Ruta", "Breadcrumb")}"><a href="{rel}">Ludoradar</a> › <span>{T("Juegos", "Games")}</span></nav>\n')
    out.append(f'    <section class="game-hero">\n      <h1>{T("Juegos", "Games")}</h1>\n      <p class="lede">'
               + T(f'{len(games)} juegos aparecen hoy en alguna lista oficial de Steam, Xbox, PlayStation Store o Nintendo. Actualizado el <time datetime="{updated_iso}">{updated}</time>.',
                   f'{len(games)} games appear today on an official Steam, Xbox, PlayStation Store or Nintendo list. Updated <time datetime="{updated_iso}">{updated}</time>.')
               + '</p>\n')
    ph = T("Buscar un juego", "Search for a game")
    out.append(f'      <input class="search" id="gameSearch" type="search" placeholder="{ph}" aria-label="{ph}">\n    </section>\n')
    out.append(f'    <section class="card">\n      <header class="card-head"><div><h2>{T("De la A a la Z", "From A to Z")}</h2>'
               f'<p class="sub">{T("Los puntos de color indican en qué tiendas aparece cada juego.", "The colored dots show which stores each game appears on.")}</p></div></header>\n'
               '      <ul class="game-index" id="gameIndex">\n')
    for it in ordered:
        stores = sorted({en["store"] for en in it["entries"]}, key=STORE_ORDER.index)
        dots = "".join(f'<i class="sdot" data-brand="{BRAND[st]}" title="{st}"></i>' for st in stores)
        out.append(f'        <li data-n="{e(norm(it["name"]))}"><a href="{rel}{G}/{it["slug"]}/">{e(it["name"])}</a><span class="sdots" aria-label="{e(", ".join(stores))}">{dots}</span></li>\n')
    out.append("      </ul>\n"
               f'      <p class="index-note">{T("Fuentes", "Sources")}: <a href="https://store.steampowered.com/charts/" target="_blank" rel="noopener">Steam Charts</a>, '
               f'<a href="https://www.xbox.com/en-US/games/browse" target="_blank" rel="noopener">{T("tienda de Xbox", "Xbox Store")}</a>, '
               f'<a href="https://blog.playstation.com/" target="_blank" rel="noopener">PlayStation Blog</a> ({T("más descargados del mes", "monthly most downloaded")}) {T("y", "and")} '
               '<a href="https://www.nintendo.co.jp/ir/en/finance/software/index.html" target="_blank" rel="noopener">Nintendo IR</a>. '
               f'{T("Detalle de cada fuente en", "Details for each source in")} <a href="{rel}#fuentes">{T("Fuentes", "Sources")}</a>.</p>\n'
               "    </section>\n")
    if gone:
        out.append(f'    <section class="card">\n      <header class="card-head"><div><h2>{T("Ya no están en las listas", "No longer on the lists")}</h2>'
                   f'<p class="sub">{T("Juegos que salieron de todas las listas oficiales. Su página conserva el último dato.", "Games that dropped off every official list. Their page keeps the last figure.")}</p></div></header>\n'
                   '      <ul class="related">\n')
        for it, last in sorted(gone, key=lambda x: x[1], reverse=True):
            out.append(f'        <li><a href="{rel}{G}/{it["slug"]}/">{e(it["name"])}</a> <span class="sub">· {T("hasta el", "until")} {fdate(last)}</span></li>\n')
        out.append("      </ul>\n    </section>\n")
    out.append("  </main>\n")
    out.append(foot_html(es_path))
    return "".join(out)


ANALYTICS = ""  # etiqueta de GoatCounter; la pone write_game_pages


def og_for(it, path, updated, stale=None):
    """Imagen para compartir del juego: su cifra principal y dónde aparece."""
    tiles = kpis(it)
    stores = sorted({en["store"] for en in it["entries"]}, key=STORE_ORDER.index)
    if tiles:
        _, plat, value, metric, _ = tiles[0]
        metric = f"{metric} · {plat}" if plat not in metric else metric
    else:
        value, metric = "", ""
    rows = [(br, plat, f"{val} · {met[:22]}") for br, plat, val, met, _ in tiles[1:5]]
    foot = T(f"Último dato · {fdate(stale)}", f"Last figure · {fdate(stale)}") if stale else T(f"Datos oficiales · {updated}", f"Official data · {updated}")
    return ogimg.render(path, it["name"], value, metric, rows=rows, kicker=" · ".join(stores), foot=foot)


STALE_INDEX_DAYS = 180  # un juego que salió de las listas se sigue indexando este tiempo


def write_game_pages(web, base, load, analytics="", state_dir=None):
    """Escribe las páginas de juegos en español (web/juego/) y en inglés (web/en/game/). Devuelve las rutas indexables
    en español; la misma ruta existe en inglés (i18n.to_lang)."""
    global ANALYTICS, STEAM_SINCE, PRICES
    ANALYTICS = analytics
    i18n.set_lang("es")
    steam, stores, xbox = load("steam.json"), load("stores.json"), load("xbox.json")
    PRICES = load("prices.json") or {}
    plat, nin = load("platforms.json"), load("nintendo.json")
    STEAM_SINCE = (steam or {}).get("history_since")
    updated_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # Registro de todos los juegos que han tenido página, para no romper sus direcciones
    seen_path = state_dir / "juegos.json" if state_dir else None
    seen = {}
    if seen_path and seen_path.exists():
        try:
            seen = json.loads(seen_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            seen = {}
    games = collect_games(steam, stores, xbox, plat, nin, known={k: v["slug"] for k, v in seen.items()})
    for k, it in games.items():
        prev = seen.get(k, {})
        seen[k] = {"slug": it["slug"], "name": it["name"], "first_seen": prev.get("first_seen", updated_iso),
                   "last_seen": updated_iso, "item": {kk: vv for kk, vv in it.items() if kk != "series"}}
    gone = [(dict(v["item"], series=None), v["last_seen"]) for k, v in seen.items() if k not in games]
    for it, last in gone:
        days = (datetime.fromisoformat(updated_iso) - datetime.fromisoformat(last)).days
        it["_index"] = indexable(it) and days <= STALE_INDEX_DAYS
    top = sorted(games.values(), key=lambda x: -x["score"])
    images = ogimg.available()

    for lang in ("es", "en"):
        i18n.set_lang(lang)
        updated = fdate(updated_iso)
        G, GS = i18n.seg("juego"), i18n.seg("juegos")
        out_dir = web / i18n.to_lang("juego/").rstrip("/")
        if out_dir.exists():
            shutil.rmtree(out_dir)
        img_base = base + i18n.to_lang("juego/")
        for it in games.values():
            mine = {en["store"] for en in it["entries"]}
            related = [r for r in top if r is not it and mine & {en["store"] for en in r["entries"]}][:8]
            d = out_dir / it["slug"]
            d.mkdir(parents=True, exist_ok=True)
            img = f"{img_base}{it['slug']}/og.png" if images and og_for(it, d / "og.png", updated) else None
            (d / "index.html").write_text(game_page(it, base, updated, related, updated_iso, img=img), encoding="utf-8")
        for it, last in gone:
            mine = {en["store"] for en in it["entries"]}
            related = [r for r in top if mine & {en["store"] for en in r["entries"]}][:8]
            d = out_dir / it["slug"]
            d.mkdir(parents=True, exist_ok=True)
            img = f"{img_base}{it['slug']}/og.png" if images and og_for(it, d / "og.png", updated, stale=last) else None
            page = game_page(it, base, updated, related, updated_iso, img=img, stale=last)
            if not it["_index"] and "noindex" not in page:
                page = page.replace("</head>", '  <meta name="robots" content="noindex, follow">\n</head>', 1)
            (d / "index.html").write_text(page, encoding="utf-8")
        idx = web / i18n.to_lang("juegos/")
        idx.mkdir(parents=True, exist_ok=True)
        (idx / "index.html").write_text(index_page(list(games.values()), base, updated, updated_iso, gone=gone), encoding="utf-8")
    i18n.set_lang("es")
    (web / "data" / "games.json").write_text(
        json.dumps({k: v["slug"] for k, v in seen.items()}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    if seen_path:
        seen_path.parent.mkdir(parents=True, exist_ok=True)
        seen_path.write_text(json.dumps(seen, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    # el sitemap solo lleva las indexables (en inglés, además, las que tienen su texto traducido)
    paths = ([(f"juego/{it['slug']}/", True) for it in top if indexable(it)] +
             [(f"juego/{it['slug']}/", has_en(it)) for it, _ in gone if it["_index"]])
    return paths

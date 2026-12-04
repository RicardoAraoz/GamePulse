"""Genera las partes estáticas de la página para buscadores y asistentes de IA.

Muchos rastreadores no ejecutan JavaScript, así que las gráficas no les sirven.
Este módulo escribe, con los JSON ya exportados:
  - el bloque «Datos clave» en texto plano dentro de web/index.html,
  - la fecha de actualización en el JSON-LD, y la URL del sitio en canonical/og:url,
  - web/robots.txt y web/sitemap.xml.

La URL pública sale de la variable de entorno SITE_URL o de site.json en la raíz
del proyecto ({"url": "https://usuario.github.io/repo/"}).
"""
import html
import urllib.parse
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

import home_en
import i18n
from games import write_game_pages
from pages import write_pages

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
DATA = WEB / "data"
MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
          "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July",
             "August", "September", "October", "November", "December"]
LANG = "es"   # idioma de los textos que se generan; write_static() lo cambia a "en" para /en/


def T(es, en):
    return en if LANG == "en" else es


def site_url():
    url = os.environ.get("SITE_URL")
    if not url:
        try:
            url = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))["url"]
        except (OSError, KeyError, json.JSONDecodeError):
            url = "https://TU-USUARIO.github.io/GamePulse/"
    return url.rstrip("/") + "/"


def write_headers():
    """web/_headers: cabeceras de seguridad para Cloudflare Pages. La CSP se copia del <meta> de la portada
    para que las dos nunca difieran (GitHub Pages ignora este archivo)."""
    m = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', (WEB / "index.html").read_text(encoding="utf-8"))
    if not m:
        return
    (WEB / "_headers").write_text(
        "# Generado por collector/site_static.py: cabeceras de seguridad para Cloudflare Pages\n"
        "/*\n"
        f"  Content-Security-Policy: {html.unescape(m.group(1))}; frame-ancestors 'none'\n"
        "  X-Content-Type-Options: nosniff\n"
        "  X-Frame-Options: DENY\n"
        "  Referrer-Policy: strict-origin-when-cross-origin\n"
        "  Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=(), usb=()\n"
        "  Cross-Origin-Opener-Policy: same-origin\n"
        # HSTS empieza corto; súbelo a 63072000 (2 años) cuando el dominio propio funcione bien en HTTPS
        "  Strict-Transport-Security: max-age=300\n"
        "\n"
        "/data/*\n"
        "  Cache-Control: public, max-age=300\n", encoding="utf-8")


def write_404(base):
    """web/404.html: página de «no existe» con estado 404 (sin ella, Cloudflare Pages responde con la portada)."""
    m = re.search(r'<meta http-equiv="Content-Security-Policy" content="[^"]+">', (WEB / "index.html").read_text(encoding="utf-8"))
    csp = m.group(0) if m else ""
    base = urllib.parse.urlparse(base).path or "/"  # rutas desde la raíz: mismo origen, funciona con la CSP
    (WEB / "404.html").write_text(f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  {csp}
  <meta name="robots" content="noindex">
  <title>Página no encontrada · Ludoradar</title>
  <link rel="icon" href="{base}favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="{base}styles.css">
</head>
<body>
  <main class="wrap" style="padding:96px 0;text-align:center">
    <h1>Esta página no existe</h1>
    <p class="lede">Puede que el enlace esté mal escrito o que la página se haya movido.</p>
    <p><a href="{base}">Ir a la portada de Ludoradar</a> · <a href="{base}juegos/">Ver todos los juegos</a></p>
    <p class="fine" lang="en">This page doesn't exist. <a href="{base}en/">Go to the Ludoradar homepage</a>.</p>
  </main>
</body>
</html>
""", encoding="utf-8")


def site_config():
    try:
        return json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def analytics_tag():
    """GoatCounter: cuenta visitas y de dónde llegan (Google, ChatGPT, Perplexity…) sin cookies ni datos personales.
    Se activa poniendo el código de la cuenta en site.json → "goatcounter" (p. ej. "gamepulse" para gamepulse.goatcounter.com)."""
    code = (os.environ.get("GOATCOUNTER") or site_config().get("goatcounter") or "").strip()
    if not re.fullmatch(r"[a-z0-9-]{2,50}", code):
        return ""
    return (f'  <script data-goatcounter="https://{code}.goatcounter.com/count" '
            'async src="https://gc.zgo.at/count.js"></script>\n')


VERIFY_TAGS = {"google_verification": "google-site-verification", "bing_verification": "msvalidate.01"}


def verification_tags(page):
    """Inserta (o actualiza) las metaetiquetas de verificación de Search Console y Bing
    con los códigos de site.json. Sin código, no pone nada."""
    cfg = site_config()
    for key, meta in VERIFY_TAGS.items():
        code = (cfg.get(key) or "").strip()
        pat = re.compile(rf'\n  <meta name="{re.escape(meta)}" content="[^"]*">')
        page = pat.sub("", page)
        if code:
            page = page.replace('<meta name="viewport"', f'<meta name="{meta}" content="{html.escape(code)}">\n  <meta name="viewport"', 1)
    return page


def load(name):
    try:
        return json.loads((DATA / name).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def fdate(iso):
    y, m, d = (iso.split("-") + ["", ""])[:3]
    if LANG == "en":
        return f"{MONTHS_EN[int(m) - 1]} {int(d)}, {y}" if d else f"{MONTHS_EN[int(m) - 1]} {y}"
    if d:
        return f"{int(d)} de {MONTHS[int(m) - 1]} de {y}"
    return f"{MONTHS[int(m) - 1]} de {y}"


def mill(v, dec=1):
    txt = f"{v:,.{dec}f}"
    if "." in txt:
        txt = txt.rstrip("0").rstrip(".")
    return txt + T(" millones", " million")


def e(s):
    return html.escape(str(s))


def qa_pairs():
    """Preguntas que la gente hace a buscadores y asistentes, respondidas con el dato oficial más reciente.
    Cada respuesta se entiende sola (nombra el sujeto, la cifra, la fecha y la fuente). Usa LANG."""
    steam, plat, stores, nin = load("steam.json"), load("platforms.json"), load("stores.json"), load("nintendo.json")
    qa = []
    if steam:
        on = steam.get("online") or {}
        games = sorted([g for g in steam["games"] if g.get("current")], key=lambda g: -g["current"])[:5]
        when = datetime.fromtimestamp(steam["generated_at"], timezone.utc).strftime("%Y-%m-%d")
        if on.get("current"):
            qa.append((T("¿Cuántas personas están conectadas a Steam ahora?", "How many people are online on Steam right now?"),
                       T(f"Steam tenía {mill(on['current'] / 1e6)} de usuarios conectados el {fdate(when)}, con un pico de "
                         f"{mill(on['peak_72h'] / 1e6)} en las 72 horas anteriores. Fuente: Steam (store.steampowered.com/charts).",
                         f"Steam had {mill(on['current'] / 1e6)} users online on {fdate(when)}, with a peak of "
                         f"{mill(on['peak_72h'] / 1e6)} in the previous 72 hours. Source: Steam (store.steampowered.com/charts).")))
        if games:
            g0 = games[0]
            rest = ", ".join(f"{g['name']} ({g['current']:,})" for g in games[1:])
            qa.append((T("¿Cuál es el juego más jugado en Steam ahora?", "What is the most played game on Steam right now?"),
                       T(f"El juego más jugado en Steam el {fdate(when)} era {g0['name']}, con {g0['current']:,} jugadores conectados. "
                         f"Le seguían {rest}. Fuente: Steam Web API (GetNumberOfCurrentPlayers).",
                         f"The most played game on Steam on {fdate(when)} was {g0['name']}, with {g0['current']:,} players online. "
                         f"It was followed by {rest}. Source: Steam Web API (GetNumberOfCurrentPlayers).")))
    if stores and stores.get("steam_top_sellers"):
        t = stores["steam_top_sellers"]
        top = ", ".join(i["name"] for i in t["items"][:5])
        qa.append((T("¿Cuáles son los juegos más vendidos en Steam esta semana?", "What are the best-selling games on Steam this week?"),
                   T(f"Los cinco juegos con más ingresos en Steam en todo el mundo en la semana más reciente fueron: {top}. "
                     "Steam publica el orden, no las unidades vendidas. Fuente: Steam Top Sellers.",
                     f"The five highest-grossing games on Steam worldwide in the latest week were: {top}. "
                     "Steam publishes the order, not units sold. Source: Steam Top Sellers.")))
    if stores and stores.get("steam_wishlist"):
        top = ", ".join(i["name"] for i in stores["steam_wishlist"]["items"][:5])
        qa.append((T("¿Cuáles son los juegos más deseados en Steam?", "What are the most wishlisted games on Steam?"),
                   T(f"Los juegos con más listas de deseos en Steam son: {top}. Fuente: Steam Top Wishlisted.",
                     f"The games on the most Steam wishlists are: {top}. Source: Steam Top Wishlisted.")))
    if plat:
        hw = {h["id"]: h for h in plat["hardware"]}
        if "ps5" in hw:
            h = hw["ps5"]
            val = T(f"más de {mill(h['units'], 0)}", f"more than {mill(h['units'], 0)}") if h.get("approx") else mill(h["units"], 2)
            qa.append((T("¿Cuántas PS5 se han vendido?", "How many PS5 consoles have been sold?"),
                       T(f"Sony reporta {val} de consolas PlayStation 5 vendidas en el mundo al {fdate(h['as_of'])}. Fuente: Sony Interactive Entertainment.",
                         f"Sony reports {val} PlayStation 5 consoles sold worldwide as of {fdate(h['as_of'])}. Source: Sony Interactive Entertainment.")))
        if "switch" in hw:
            h = hw["switch"]
            extra = ""
            if "switch2" in hw:
                h2 = hw["switch2"]
                extra = T(f" Nintendo Switch 2 suma {mill(h2['units'], 2)} a la misma fecha.",
                          f" Nintendo Switch 2 adds {mill(h2['units'], 2)} as of the same date.")
            qa.append((T("¿Cuántas Nintendo Switch se han vendido?", "How many Nintendo Switch consoles have been sold?"),
                       T(f"Nintendo reporta {mill(h['units'], 2)} de consolas Nintendo Switch vendidas al {fdate(h['as_of'])}.{extra} Fuente: Nintendo IR.",
                         f"Nintendo reports {mill(h['units'], 2)} Nintendo Switch consoles sold as of {fdate(h['as_of'])}.{extra} Source: Nintendo IR.")))
        if "xsx" in hw:
            qa.append((T("¿Cuántas Xbox Series X|S se han vendido?", "How many Xbox Series X|S consoles have been sold?"),
                       T(f"Microsoft no publica ventas de Xbox Series X|S. Los analistas estiman unos {mill(hw['xsx']['units'], 0)} "
                         "(John Welfare y VGChartz, 2026); es una estimación, no un dato oficial.",
                         f"Microsoft doesn't publish Xbox Series X|S sales. Analysts estimate about {mill(hw['xsx']['units'], 0)} "
                         "(John Welfare and VGChartz, 2026); it's an estimate, not an official figure.")))
        psn = next((u for u in plat.get("users", []) if u["id"] == "psn"), None)
        if psn:
            qa.append((T("¿Cuántos usuarios activos tiene PlayStation?", "How many active users does PlayStation have?"),
                       T(f"PlayStation tuvo {mill(psn['value'], 0)} de usuarios activos al mes en {fdate(psn['as_of'])}, "
                         "contando cuentas de PS4 y PS5. Fuente: Sony.",
                         f"PlayStation had {mill(psn['value'], 0)} monthly active users in {fdate(psn['as_of'])}, "
                         "counting PS4 and PS5 accounts. Source: Sony.")))
        gp = ((plat.get("xbox") or {}).get("estimates") or {}).get("game_pass") or []
        if gp:
            parts = []
            for g in gp:
                if g["kind"] == "official":
                    parts.append(T(f"{mill(g['value'], 0)} según Microsoft en {fdate(g['as_of'][:7])}",
                                   f"{mill(g['value'], 0)} according to Microsoft in {fdate(g['as_of'][:7])}"))
                else:
                    who = g["who"].split(" (")[0]
                    parts.append(T(f"unos {mill(g['value'], 0)} en {fdate(g['as_of'][:7])} según {who}, sin confirmar por Microsoft",
                                   f"about {mill(g['value'], 0)} in {fdate(g['as_of'][:7])} according to {who}, unconfirmed by Microsoft"))
            qa.append((T("¿Cuántos suscriptores tiene Xbox Game Pass?", "How many subscribers does Xbox Game Pass have?"),
                       T("Xbox Game Pass tenía ", "Xbox Game Pass had ") + "; ".join(parts)
                       + T(". Es la última cifra pública de Game Pass.", ". These are the latest public Game Pass figures.")))
    if nin:
        sw2 = next((p for p in nin["platforms"] if p["id"] == "switch2"), None)
        if sw2 and sw2["titles"]:
            t = sw2["titles"][0]
            qa.append((T("¿Cuál es el juego más vendido de Nintendo Switch 2?", "What is the best-selling Nintendo Switch 2 game?"),
                       T(f"{t['name']} es el juego más vendido de Nintendo Switch 2, con {mill(t['units'], 2)} de unidades "
                         f"al {fdate(sw2['as_of'])}. Fuente: Nintendo IR.",
                         f"{t['name']} is the best-selling Nintendo Switch 2 game, with {mill(t['units'], 2)} units "
                         f"as of {fdate(sw2['as_of'])}. Source: Nintendo IR.")))
    pub = {r["id"]: r for r in ((plat or {}).get("publishers") or {}).get("rows", [])}
    if "gta5" in pub and "gta6" in pub:
        g5, g6 = pub["gta5"], pub["gta6"]
        qa.append((T("¿Cuántas copias ha vendido GTA V?", "How many copies has GTA V sold?"),
                   T(f"Take-Two reporta casi 235 millones de unidades de Grand Theft Auto V al {fdate(g5['as_of'])}. "
                     "GTA VI vendió 32.5 millones antes de su lanzamiento, el 19 de noviembre de 2026. Fuente: Take-Two (comunicado ante la SEC).",
                     f"Take-Two reports nearly 235 million units of Grand Theft Auto V as of {fdate(g5['as_of'])}. "
                     "GTA VI sold 32.5 million before its November 19, 2026 launch. Source: Take-Two (SEC filing).")))
    if stores and stores.get("epic_free") and stores["epic_free"]["current"]:
        names = T(" y ", " and ").join(g["name"] for g in stores["epic_free"]["current"])
        g = stores["epic_free"]["current"][0]
        qa.append((T("¿Qué juego está gratis en Epic Games Store esta semana?", "What game is free on the Epic Games Store this week?"),
                   T(f"{names} se puede obtener gratis en Epic Games Store hasta el {fdate(g['end'][:10])}. Fuente: Epic Games Store.",
                     f"{names} can be claimed for free on the Epic Games Store until {fdate(g['end'][:10])}. Source: Epic Games Store.")))
    return qa


def summary_html(now, qa):
    items = "\n".join(f'      <div class="qa"><h3>{e(q)}</h3><p>{e(a)}</p></div>' for q, a in qa)
    return (T(f'<p class="sub">Actualizado el <time datetime="{now}">{fdate(now)}</time>. '
              'Las respuestas en texto de las gráficas de esta página, con su fuente.</p>\n',
              f'<p class="sub">Updated <time datetime="{now}">{fdate(now)}</time>. '
              'The answers behind this page\'s charts, in plain text, with their source.</p>\n') + items)


def home_ld(url, now, qa, page_url=None):
    page_url = page_url or url
    lang = LANG
    org = {"@type": "Organization", "@id": f"{url}#org", "name": "Ludoradar", "url": url,
           "logo": {"@type": "ImageObject", "url": f"{url}apple-touch-icon.png", "width": 180, "height": 180},
           "description": T("Ludoradar compara Steam, PlayStation, Xbox, Nintendo y Epic con los datos que publica cada plataforma, con fuente y fecha.",
                            "Ludoradar compares Steam, PlayStation, Xbox, Nintendo and Epic using the data each platform publishes, with source and date."),
           "sameAs": ["https://github.com/RicardoAraoz/GamePulse"]}
    files = ["steam", "platforms", "stores", "xbox", "nintendo"]
    graph = [
        org,
        {"@type": "WebSite", "@id": f"{url}#site", "url": url, "name": "Ludoradar", "inLanguage": ["es", "en"],
         "publisher": {"@id": f"{url}#org"}},
        {"@type": "WebPage", "@id": f"{page_url}#page", "url": page_url, "inLanguage": lang,
         "name": T("Ludoradar · Juegos más jugados y consolas vendidas", "Ludoradar · Most played games and consoles sold"),
         "isPartOf": {"@id": f"{url}#site"}, "about": {"@id": f"{page_url}#dataset"},
         "dateModified": now, "image": f"{url}og.png"},
        {"@type": "Dataset", "@id": f"{page_url}#dataset", "url": page_url,
         "name": T("Jugadores, ventas y rankings de videojuegos por plataforma", "Video game players, sales and rankings by platform"),
         "description": T("Jugadores conectados a Steam, juegos más jugados, más vendidos y más deseados en Steam y Xbox, juegos gratis de Epic, "
                          "consolas vendidas de Nintendo y PlayStation, usuarios activos de PlayStation e ingresos de Xbox. Cada cifra viene de la "
                          "fuente oficial que se indica; los estimados de Xbox están marcados como tales.",
                          "Steam users online, most played, best-selling and most wishlisted games on Steam and Xbox, Epic free games, "
                          "Nintendo and PlayStation consoles sold, PlayStation active users and Xbox revenue. Every figure comes from the "
                          "official source shown; Xbox estimates are marked as such."),
         "inLanguage": lang, "isAccessibleForFree": True, "dateModified": now,
         "creator": {"@id": f"{url}#org"},
         "keywords": T(["videojuegos", "Steam", "PlayStation", "Xbox", "Nintendo Switch", "Epic Games", "juegos más jugados", "consolas más vendidas"],
                       ["video games", "Steam", "PlayStation", "Xbox", "Nintendo Switch", "Epic Games", "most played games", "best-selling consoles"]),
         "variableMeasured": T(["Usuarios conectados a Steam", "Jugadores por juego", "Consolas vendidas", "Usuarios activos al mes", "Ingresos de Xbox"],
                               ["Steam users online", "Players per game", "Consoles sold", "Monthly active users", "Xbox revenue"]),
         "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": f"{url}data/{f}.json"} for f in files]},
    ]
    if qa:
        graph.append({"@type": "FAQPage", "@id": f"{page_url}#faq", "isPartOf": {"@id": f"{page_url}#page"},
                      "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]})
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, indent=1)


def alternates(url, es_path="", en_path="en/"):
    """Etiquetas hreflang: la misma página en español, en inglés y la versión por defecto."""
    return (f'  <link rel="alternate" hreflang="es" href="{url}{es_path}">\n'
            f'  <link rel="alternate" hreflang="en" href="{url}{en_path}">\n'
            f'  <link rel="alternate" hreflang="x-default" href="{url}{es_path}">\n')


def fill_home(page, url, page_url, now):
    """Rellena resumen, JSON-LD, canonical/og:url, hreflang, verificación y analítica en la portada (idioma LANG)."""
    qa = qa_pairs()
    page = re.sub(r"(<!-- RESUMEN:INICIO -->).*?(<!-- RESUMEN:FIN -->)",
                  lambda m: f"{m.group(1)}\n      {summary_html(now, qa)}\n      {m.group(2)}", page, flags=re.S)
    page = re.sub(r'(<script type="application/ld\+json">).*?(</script>)',
                  lambda m: f"{m.group(1)}\n{home_ld(url, now, qa, page_url)}\n  {m.group(2)}", page, count=1, flags=re.S)
    page = re.sub(r'(<(?:link|meta) data-site [^>]*?(?:href|content)=")[^"]*', lambda m: m.group(1) + page_url, page)
    page = re.sub(r'(<meta data-site-img [^>]*?content=")[^"]*', lambda m: m.group(1) + url + "og.png", page)
    page = re.sub(r'  <link rel="alternate" hreflang="[^"]*" href="[^"]*">\n', "", page)
    page = re.sub(r'(  <link data-site rel="canonical"[^>]*>\n)', lambda m: m.group(1) + alternates(url), page, count=1)
    page = verification_tags(page)
    tag = analytics_tag()
    page = re.sub(r"(<!-- ANALITICA:INICIO -->\n).*?(  <!-- ANALITICA:FIN -->)",
                  lambda m: m.group(1) + tag + m.group(2), page, flags=re.S)
    return page


def write_static():
    global LANG
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    url = site_url()
    index = WEB / "index.html"
    LANG = "es"
    page = fill_home(index.read_text(encoding="utf-8"), url, url, now)
    index.write_text(page, encoding="utf-8")
    LANG = "en"
    en = fill_home(home_en.build(page), url, url + "en/", now)
    (WEB / "en").mkdir(exist_ok=True)
    (WEB / "en" / "index.html").write_text(en, encoding="utf-8")
    LANG = "es"
    tag = analytics_tag()

    write_headers()
    write_404(url)
    (WEB / "robots.txt").write_text(
        "# Buscadores y asistentes de IA (visibilidad en respuestas)\n"
        "User-agent: Googlebot\nUser-agent: Bingbot\nUser-agent: OAI-SearchBot\nUser-agent: ChatGPT-User\n"
        "User-agent: PerplexityBot\nUser-agent: Perplexity-User\nUser-agent: Claude-SearchBot\nUser-agent: Claude-User\n"
        "User-agent: Applebot\nAllow: /\n\n"
        "# Entrenamiento de modelos: decisión del dueño. Bloquearlos NO quita visibilidad en búsqueda.\n"
        "# User-agent: GPTBot\n# User-agent: ClaudeBot\n# User-agent: Google-Extended\n"
        "# User-agent: Applebot-Extended\n# User-agent: CCBot\n# Disallow: /\n\n"
        f"User-agent: *\nAllow: /\n\nSitemap: {url}sitemap.xml\n", encoding="utf-8")
    pages = write_game_pages(WEB, url, load, tag, state_dir=ROOT / "data" / "estado")
    extra = write_pages(WEB, url, load, ROOT, tag)
    # Cada página existe en español y en inglés (i18n.to_lang); el sitemap lleva las dos con sus alternativas hreflang
    entries = [("", True), ("juegos/", True)] + [(p, True) for p in extra] + list(pages)
    rows = []
    for es_path, en_ok in entries:
        es_u, en_u = url + i18n.to_lang(es_path, "es"), url + i18n.to_lang(es_path, "en")
        alts = (f'<xhtml:link rel="alternate" hreflang="es" href="{html.escape(es_u)}"/>'
                + (f'<xhtml:link rel="alternate" hreflang="en" href="{html.escape(en_u)}"/>' if en_ok else "")
                + f'<xhtml:link rel="alternate" hreflang="x-default" href="{html.escape(es_u)}"/>')
        for u in ([es_u, en_u] if en_ok else [es_u]):
            rows.append(f"  <url><loc>{html.escape(u)}</loc><lastmod>{now}</lastmod>{alts}</url>\n")
    (WEB / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "".join(rows) + "</urlset>\n", encoding="utf-8")
    print(f"  página estática actualizada ({url}), {len(pages)} páginas de juegos indexables, {len(rows)} URLs en el sitemap (es + en)")


if __name__ == "__main__":
    write_static()

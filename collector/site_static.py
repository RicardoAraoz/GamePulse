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
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from games import write_game_pages
from pages import write_pages

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
DATA = WEB / "data"
MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
          "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def site_url():
    url = os.environ.get("SITE_URL")
    if not url:
        try:
            url = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))["url"]
        except (OSError, KeyError, json.JSONDecodeError):
            url = "https://TU-USUARIO.github.io/GamePulse/"
    return url.rstrip("/") + "/"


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
    if d:
        return f"{int(d)} de {MONTHS[int(m) - 1]} de {y}"
    return f"{MONTHS[int(m) - 1]} de {y}"


def mill(v, dec=1):
    txt = f"{v:,.{dec}f}"
    if "." in txt:
        txt = txt.rstrip("0").rstrip(".")
    return txt + " millones"


def e(s):
    return html.escape(str(s))


def qa_pairs():
    """Preguntas que la gente hace a buscadores y asistentes, respondidas con el dato oficial más reciente.
    Cada respuesta se entiende sola (nombra el sujeto, la cifra, la fecha y la fuente)."""
    steam, plat, stores, nin = load("steam.json"), load("platforms.json"), load("stores.json"), load("nintendo.json")
    qa = []
    if steam:
        on = steam.get("online") or {}
        games = sorted([g for g in steam["games"] if g.get("current")], key=lambda g: -g["current"])[:5]
        when = datetime.fromtimestamp(steam["generated_at"], timezone.utc).strftime("%Y-%m-%d")
        if on.get("current"):
            qa.append(("¿Cuántas personas están conectadas a Steam ahora?",
                       f"Steam tenía {mill(on['current'] / 1e6)} de usuarios conectados el {fdate(when)}, con un pico de "
                       f"{mill(on['peak_72h'] / 1e6)} en las 72 horas anteriores. Fuente: Steam (store.steampowered.com/charts)."))
        if games:
            g0 = games[0]
            rest = ", ".join(f"{g['name']} ({g['current']:,})" for g in games[1:])
            qa.append(("¿Cuál es el juego más jugado en Steam ahora?",
                       f"El juego más jugado en Steam el {fdate(when)} era {g0['name']}, con {g0['current']:,} jugadores conectados. "
                       f"Le seguían {rest}. Fuente: Steam Web API (GetNumberOfCurrentPlayers)."))
    if stores and stores.get("steam_top_sellers"):
        t = stores["steam_top_sellers"]
        top = ", ".join(i["name"] for i in t["items"][:5])
        qa.append(("¿Cuáles son los juegos más vendidos en Steam esta semana?",
                   f"Los cinco juegos con más ingresos en Steam (EE.UU.) en la semana más reciente fueron: {top}. "
                   "Steam publica el orden, no las unidades vendidas. Fuente: Steam Top Sellers."))
    if stores and stores.get("steam_wishlist"):
        top = ", ".join(i["name"] for i in stores["steam_wishlist"]["items"][:5])
        qa.append(("¿Cuáles son los juegos más deseados en Steam?",
                   f"Los juegos con más listas de deseos en Steam son: {top}. Fuente: Steam Top Wishlisted."))
    if plat:
        hw = {h["id"]: h for h in plat["hardware"]}
        if "ps5" in hw:
            h = hw["ps5"]
            val = f"más de {mill(h['units'], 0)}" if h.get("approx") else mill(h["units"], 2)
            qa.append(("¿Cuántas PS5 se han vendido?",
                       f"Sony reporta {val} de consolas PlayStation 5 vendidas en el mundo al {fdate(h['as_of'])}. Fuente: Sony Interactive Entertainment."))
        if "switch" in hw:
            h = hw["switch"]
            extra = ""
            if "switch2" in hw:
                h2 = hw["switch2"]
                extra = f" Nintendo Switch 2 suma {mill(h2['units'], 2)} a la misma fecha."
            qa.append(("¿Cuántas Nintendo Switch se han vendido?",
                       f"Nintendo reporta {mill(h['units'], 2)} de consolas Nintendo Switch vendidas al {fdate(h['as_of'])}.{extra} "
                       "Fuente: Nintendo IR."))
        if "xsx" in hw:
            qa.append(("¿Cuántas Xbox Series X|S se han vendido?",
                       f"Microsoft no publica ventas de Xbox Series X|S. Los analistas estiman unos {mill(hw['xsx']['units'], 0)} "
                       "(John Welfare y VGChartz, 2026); es una estimación, no un dato oficial."))
        psn = next((u for u in plat.get("users", []) if u["id"] == "psn"), None)
        if psn:
            qa.append(("¿Cuántos usuarios activos tiene PlayStation?",
                       f"PlayStation tuvo {mill(psn['value'], 0)} de usuarios activos al mes en {fdate(psn['as_of'])}, "
                       "contando cuentas de PS4 y PS5. Fuente: Sony."))
        gp = ((plat.get("xbox") or {}).get("estimates") or {}).get("game_pass") or []
        if gp:
            qa.append(("¿Cuántos suscriptores tiene Xbox Game Pass?", "Xbox Game Pass tenía " + "; ".join(
                f"{mill(g['value'], 0)} según Microsoft en {fdate(g['as_of'][:7])}" if g["kind"] == "official"
                else f"unos {mill(g['value'], 0)} en {fdate(g['as_of'][:7])} según {g['who'].split(' (')[0]}, sin confirmar por Microsoft"
                for g in gp) + ". Es la última cifra pública de Game Pass."))
    if nin:
        sw2 = next((p for p in nin["platforms"] if p["id"] == "switch2"), None)
        if sw2 and sw2["titles"]:
            t = sw2["titles"][0]
            qa.append(("¿Cuál es el juego más vendido de Nintendo Switch 2?",
                       f"{t['name']} es el juego más vendido de Nintendo Switch 2, con {mill(t['units'], 2)} de unidades "
                       f"al {fdate(sw2['as_of'])}. Fuente: Nintendo IR."))
    if stores and stores.get("epic_free") and stores["epic_free"]["current"]:
        names = " y ".join(g["name"] for g in stores["epic_free"]["current"])
        g = stores["epic_free"]["current"][0]
        qa.append(("¿Qué juego está gratis en Epic Games Store esta semana?",
                   f"{names} se puede obtener gratis en Epic Games Store hasta el {fdate(g['end'][:10])}. Fuente: Epic Games Store."))
    return qa


def summary_html(now, qa):
    items = "\n".join(f'      <div class="qa"><h3>{e(q)}</h3><p>{e(a)}</p></div>' for q, a in qa)
    return (f'<p class="sub">Actualizado el <time datetime="{now}">{fdate(now)}</time>. '
            'Las respuestas en texto de las gráficas de esta página, con su fuente.</p>\n' + items)


def home_ld(url, now, qa):
    org = {"@type": "Organization", "@id": f"{url}#org", "name": "GamePulse", "url": url,
           "logo": {"@type": "ImageObject", "url": f"{url}apple-touch-icon.png", "width": 180, "height": 180},
           "description": "GamePulse compara Steam, PlayStation, Xbox, Nintendo y Epic con los datos que publica cada plataforma, con fuente y fecha.",
           "sameAs": ["https://github.com/RicardoAraoz/GamePulse"]}
    files = ["steam", "platforms", "stores", "xbox", "nintendo"]
    graph = [
        org,
        {"@type": "WebSite", "@id": f"{url}#site", "url": url, "name": "GamePulse", "inLanguage": "es",
         "publisher": {"@id": f"{url}#org"}},
        {"@type": "WebPage", "@id": f"{url}#page", "url": url, "inLanguage": "es",
         "name": "GamePulse · Juegos más jugados y consolas vendidas",
         "isPartOf": {"@id": f"{url}#site"}, "about": {"@id": f"{url}#dataset"},
         "dateModified": now, "image": f"{url}og.png"},
        {"@type": "Dataset", "@id": f"{url}#dataset", "url": url,
         "name": "Jugadores, ventas y rankings de videojuegos por plataforma",
         "description": "Jugadores conectados a Steam, juegos más jugados, más vendidos y más deseados en Steam y Xbox, juegos gratis de Epic, "
                        "consolas vendidas de Nintendo y PlayStation, usuarios activos de PlayStation e ingresos de Xbox. Cada cifra viene de la "
                        "fuente oficial que se indica; los estimados de Xbox están marcados como tales.",
         "inLanguage": "es", "isAccessibleForFree": True, "dateModified": now,
         "creator": {"@id": f"{url}#org"},
         "keywords": ["videojuegos", "Steam", "PlayStation", "Xbox", "Nintendo Switch", "Epic Games", "juegos más jugados", "consolas más vendidas"],
         "variableMeasured": ["Usuarios conectados a Steam", "Jugadores por juego", "Consolas vendidas", "Usuarios activos al mes", "Ingresos de Xbox"],
         "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": f"{url}data/{f}.json"} for f in files]},
    ]
    if qa:
        graph.append({"@type": "FAQPage", "@id": f"{url}#faq", "isPartOf": {"@id": f"{url}#page"},
                      "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]})
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, indent=1)


def write_static():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    url = site_url()
    index = WEB / "index.html"
    page = index.read_text(encoding="utf-8")
    qa = qa_pairs()
    page = re.sub(r"(<!-- RESUMEN:INICIO -->).*?(<!-- RESUMEN:FIN -->)",
                  lambda m: f"{m.group(1)}\n      {summary_html(now, qa)}\n      {m.group(2)}", page, flags=re.S)
    page = re.sub(r'(<script type="application/ld\+json">).*?(</script>)',
                  lambda m: f"{m.group(1)}\n{home_ld(url, now, qa)}\n  {m.group(2)}", page, count=1, flags=re.S)
    page = re.sub(r'(<(?:link|meta) data-site [^>]*?(?:href|content)=")[^"]*', lambda m: m.group(1) + url, page)
    page = re.sub(r'(<meta data-site-img [^>]*?content=")[^"]*', lambda m: m.group(1) + url + "og.png", page)
    page = verification_tags(page)
    tag = analytics_tag()
    page = re.sub(r"(<!-- ANALITICA:INICIO -->\n).*?(  <!-- ANALITICA:FIN -->)",
                  lambda m: m.group(1) + tag + m.group(2), page, flags=re.S)
    index.write_text(page, encoding="utf-8")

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
    locs = [url, f"{url}juegos/"] + [url + p for p in extra] + [url + p for p in pages]
    (WEB / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{html.escape(u)}</loc><lastmod>{now}</lastmod></url>\n" for u in locs)
        + "</urlset>\n", encoding="utf-8")
    print(f"  página estática actualizada ({url}), {len(pages)} páginas de juegos")


if __name__ == "__main__":
    write_static()

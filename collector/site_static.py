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


def summary_html(now):
    steam, plat, stores, nin = load("steam.json"), load("platforms.json"), load("stores.json"), load("nintendo.json")
    items = []
    if steam:
        on = steam.get("online") or {}
        games = sorted([g for g in steam["games"] if g.get("current")], key=lambda g: -g["current"])[:5]
        when = datetime.fromtimestamp(steam["generated_at"], timezone.utc).strftime("%Y-%m-%d")
        if on.get("current"):
            items.append(f"<li><b>Steam:</b> {mill(on['current'] / 1e6)} de usuarios conectados al {fdate(when)} "
                         f"(pico de {mill(on['peak_72h'] / 1e6)} en las últimas 72 horas). Fuente: Steam.</li>")
        if games:
            top = ", ".join(f"{e(g['name'])} ({g['current']:,} jugadores)" for g in games)
            items.append(f"<li><b>Juegos más jugados en Steam ahora:</b> {top}. Fuente: Steam Web API.</li>")
    if stores and stores.get("steam_top_sellers"):
        top = ", ".join(e(i["name"]) for i in stores["steam_top_sellers"]["items"][:5])
        items.append(f"<li><b>Más vendidos de la semana en Steam (EE.UU.):</b> {top}. Fuente: Steam Top Sellers.</li>")
    if stores and stores.get("steam_wishlist"):
        top = ", ".join(e(i["name"]) for i in stores["steam_wishlist"]["items"][:5])
        items.append(f"<li><b>Más deseados en Steam:</b> {top}. Fuente: Steam Top Wishlisted.</li>")
    if plat:
        hw = {h["id"]: h for h in plat["hardware"]}
        parts = []
        for k in ("switch", "ps5", "switch2"):
            if k in hw:
                h = hw[k]
                val = f"más de {mill(h['units'], 0)}" if h.get("approx") else mill(h["units"], 2)
                parts.append(f"{e(h['name'])}: {val} (al {fdate(h['as_of'])})")
        items.append(f"<li><b>Consolas vendidas:</b> {'; '.join(parts)}. Fuentes: Nintendo IR y Sony Interactive.</li>")
        if "xsx" in hw:
            items.append(f"<li><b>Xbox Series X|S:</b> Microsoft no publica ventas; los analistas estiman unos "
                         f"{mill(hw['xsx']['units'], 0)} (John Welfare y VGChartz, 2026).</li>")
        psn = next((u for u in plat.get("users", []) if u["id"] == "psn"), None)
        if psn:
            items.append(f"<li><b>PlayStation:</b> {mill(psn['value'], 0)} de usuarios activos al mes "
                         f"({fdate(psn['as_of'])}). Fuente: Sony.</li>")
        gp = ((plat.get("xbox") or {}).get("estimates") or {}).get("game_pass") or []
        if gp:
            items.append("<li><b>Suscriptores de Game Pass:</b> " + "; ".join(
                f"{mill(g['value'], 0)} oficiales en {fdate(g['as_of'][:7])}" if g["kind"] == "official"
                else f"unos {mill(g['value'], 0)} en {fdate(g['as_of'][:7])} según {e(g['who'].split(' (')[0])}, sin confirmar por Microsoft"
                for g in gp) + ".</li>")
    if nin:
        sw2 = next((p for p in nin["platforms"] if p["id"] == "switch2"), None)
        if sw2 and sw2["titles"]:
            t = sw2["titles"][0]
            items.append(f"<li><b>Juego más vendido de Switch 2:</b> {e(t['name'])}, {mill(t['units'], 2)} "
                         f"(al {fdate(sw2['as_of'])}). Fuente: Nintendo IR.</li>")
    if stores and stores.get("epic_free") and stores["epic_free"]["current"]:
        g = stores["epic_free"]["current"][0]
        items.append(f"<li><b>Gratis en Epic Games Store:</b> {e(g['name'])}, hasta el {fdate(g['end'][:10])}.</li>")
    return (f'<p class="sub">Actualizado el {fdate(now)}. Resumen en texto de las gráficas de esta página.</p>\n'
            f'      <ul class="facts">\n        ' + "\n        ".join(items) + "\n      </ul>")


def write_static():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    url = site_url()
    index = WEB / "index.html"
    page = index.read_text(encoding="utf-8")
    page = re.sub(r"(<!-- RESUMEN:INICIO -->).*?(<!-- RESUMEN:FIN -->)",
                  lambda m: f"{m.group(1)}\n      {summary_html(now)}\n      {m.group(2)}", page, flags=re.S)
    page = re.sub(r'(<(?:link|meta) data-site [^>]*?(?:href|content)=")[^"]*', lambda m: m.group(1) + url, page)
    page = re.sub(r'(<meta data-site-img [^>]*?content=")[^"]*', lambda m: m.group(1) + url + "og.png", page)
    page = re.sub(r'"dateModified": "[^"]*"', f'"dateModified": "{now}"', page)
    page = re.sub(r'("url": ")[^"]*(", "@id": "site")', lambda m: m.group(1) + url + m.group(2), page)
    page = verification_tags(page)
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
    pages = write_game_pages(WEB, url, load)
    locs = [url, f"{url}juegos/"] + [url + p for p in pages]
    (WEB / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{html.escape(u)}</loc><lastmod>{now}</lastmod></url>\n" for u in locs)
        + "</urlset>\n", encoding="utf-8")
    print(f"  página estática actualizada ({url}), {len(pages)} páginas de juegos")


if __name__ == "__main__":
    write_static()

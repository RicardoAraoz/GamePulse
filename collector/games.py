"""Páginas por juego de GamePulse.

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

import ogimg

MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
          "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
SUFFIX = re.compile(r"\s+(x|enhanced|remastered|definitive edition|game of the year edition)$")
PS_CAT = {"ps5": "PS5", "ps4": "PS4", "psvr2": "PS VR2", "f2p": "gratuitos"}
PS_REGION = {"us": "EE.UU./Canadá", "eu": "Europa"}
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


def fdate(iso):
    y, m, *d = iso.split("-")
    return f"{int(d[0])} de {MONTHS[int(m) - 1]} de {y}" if d else f"{MONTHS[int(m) - 1]} de {y}"


def fts(ts):
    return fdate(datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d"))


def num(v):
    return f"{v:,}"


def mill(v):
    txt = f"{v:,.2f}".rstrip("0").rstrip(".")
    return f"{txt} millones"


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
                "when": fts(steam["generated_at"]), "src": "https://store.steampowered.com/charts/mostplayed"})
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
            it["entries"].append({
                "store": "Steam", "list": "Más vendidos de la semana (EE.UU.)", "pos": x["rank"],
                "detail": move + (" · gratuito, cuenta lo que vende dentro del juego" if x.get("free") else ""),
                "when": f"semana del {fts(t['week_start'])}", "src": "https://store.steampowered.com/charts/topsellers/US"})
    if stores and stores.get("steam_wishlist"):
        w = stores["steam_wishlist"]
        for x in w["items"]:
            it = g(x["name"])
            it["appid"] = it["appid"] or x["appid"]
            it["score"] += 1
            rel = x.get("release")
            rel_txt = ("sin fecha anunciada" if not rel or re.search(r"to be announced|coming soon", rel, re.I)
                       else f"lanzamiento: {rel}")
            it["entries"].append({
                "store": "Steam", "list": "Más deseados", "pos": x["rank"], "detail": rel_txt,
                "when": fts(w["fetched_at"]), "src": w["url"]})
    if xbox:
        for key, label in (("most_popular", "Más populares (Series X|S, EE.UU.)"),
                           ("most_wishlisted", "Más deseados (Series X|S, EE.UU.)")):
            for x in (xbox.get(key) or {}).get("items", []):
                it = g(x["name"])
                it["xbox_id"] = it["xbox_id"] or x.get("product_id")
                it["score"] += 2 if key == "most_popular" else 1
                det = ""
                if x.get("upcoming") and x.get("release_date"):
                    det = f"sale el {fdate(x['release_date'])}"
                it["entries"].append({
                    "store": "Xbox", "list": label, "pos": x["rank"], "detail": det,
                    "when": fts(xbox["generated_at"]), "src": xbox[key]["url"]})
    if plat and plat.get("ps_store"):
        ps = plat["ps_store"]
        for cat in ps["categories"]:
            for region in ("us", "eu"):
                for i, name in enumerate(cat.get(region) or []):
                    it = g(name)
                    it["score"] += 1
                    it["entries"].append({
                        "store": "PlayStation", "list": f"Más descargados {PS_CAT.get(cat['id'], cat['id'])} · {PS_REGION[region]}",
                        "pos": i + 1, "detail": "", "when": fdate(ps["month"]), "src": ps["source"]})
    if nin:
        for p in sorted(nin["platforms"], key=lambda p: NIN_ORDER.get(p["id"], 9)):
            for i, t in enumerate(p["titles"]):
                it = g(t["name"])
                it["score"] += 2
                it["entries"].append({
                    "store": "Nintendo", "list": f"Más vendidos de {p['name']} (acumulado)", "pos": i + 1,
                    "detail": f"{mill(t['units'])} de unidades vendidas", "units": t["units"],
                    "when": f"al {fdate(p['as_of'])}", "src": nin["source"]})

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
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <meta name="description" content="{desc}">
  <link rel="canonical" href="{url}">
  <meta property="og:type" content="website">
  <meta property="og:locale" content="es_MX">
  <meta property="og:site_name" content="GamePulse">
  <meta property="og:title" content="{title}">
  <meta property="og:description" content="{desc}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="{img}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:image" content="{img}">
  <link rel="icon" href="{rel}favicon.svg" type="image/svg+xml">
  <link rel="apple-touch-icon" href="{rel}apple-touch-icon.png">
  <link rel="stylesheet" href="{rel}styles.css">
  <script>try{{var t=localStorage.getItem("theme");if(t)document.documentElement.dataset.theme=t}}catch(_){{}}</script>
{extra_head}</head>
<body>
  <header class="topbar">
    <div class="wrap topbar-inner">
      <a class="brand" href="{rel}" aria-label="GamePulse, inicio">
        <span class="brand-mark" aria-hidden="true"><svg viewBox="0 0 20 20"><path d="M2 14 L6 9 L9 12 L13 5 L18 10" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg></span>
        GamePulse
      </a>
      <nav class="nav" aria-label="Secciones">
        <a href="{rel}#consolas">Consolas</a>
        <a href="{rel}#populares">Lo más popular</a>
        <a href="{rel}#vendidos">Más vendidos</a>
        <a href="{rel}juegos/">Juegos</a>
        <a href="{rel}semana/">Semana</a>
        <a href="{rel}comparar/">Comparar</a>
      </nav>
      <button class="theme-toggle" id="themeToggle" type="button" aria-label="Cambiar tema">
        <svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="4" fill="currentColor"/><path d="M10 1.5v2M10 16.5v2M1.5 10h2M16.5 10h2M4 4l1.4 1.4M14.6 14.6 16 16M4 16l1.4-1.4M14.6 5.4 16 4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>
      </button>
    </div>
  </header>
"""

FOOT = """  <footer class="wrap site-foot">
    <p>GamePulse junta los datos que publica cada plataforma, con su fuente y su fecha. Las tiendas solo publican posiciones; las cifras vienen de Steam (jugadores) y Nintendo (unidades vendidas).</p>
    <p><a href="{rel}">Inicio</a> · <a href="{rel}juegos/">Juegos</a> · <a href="{rel}semana/">Resumen semanal</a> · <a href="{rel}comparar/">Comparaciones</a> · <a href="{rel}acerca/">Acerca de y metodología</a></p>
  </footer>
  <script src="{rel}game.js" defer></script>
</body>
</html>
"""

BRAND = {"Steam": "steam", "Xbox": "xbox", "PlayStation": "playstation", "Nintendo": "nintendo"}


def kpis(it):
    tiles = []
    s = it["steam"]
    if s and s.get("current"):
        tiles.append(("steam", "Steam", f"{num(s['current'])}", "Jugadores conectados ahora",
                      f"Puesto {s['rank']} de los más jugados"))
    elif s:
        tiles.append(("steam", "Steam", f"#{s['rank']}", "Más jugados en Steam", "Sin conteo público de jugadores en vivo"))
    best = {}
    for en in it["entries"]:
        if en["store"] == "Steam" and en["list"].startswith("Más jugados"):
            continue
        b = best.get(en["store"])
        if not b or en["pos"] < b["pos"]:
            best[en["store"]] = en
    for store in ("Steam", "Xbox", "PlayStation", "Nintendo"):
        en = best.get(store)
        if not en or (store == "Steam" and s and len(tiles) >= 1 and en["list"].startswith("Más deseados") and s.get("current")):
            continue
        if store == "Nintendo":
            tiles.append(("nintendo", "Nintendo", f"{en['units']:,.2f}".rstrip("0").rstrip(".") + " M",
                          "Unidades vendidas", en["list"].replace("Más vendidos de ", "").replace(" (acumulado)", "") + f" · puesto {en['pos']}"))
        else:
            tiles.append((BRAND[store], store, f"#{en['pos']}", en["list"], en["when"]))
    return tiles[:4]


def facts_text(it):
    out = []
    s = it["steam"]
    if s:
        if s.get("current"):
            out.append(f"En Steam tiene {num(s['current'])} jugadores conectados y ocupa el puesto {s['rank']} "
                       f"de los juegos más jugados" + (f" (la semana anterior estaba en el {s['last_week_rank']})" if s.get("last_week_rank") else "") + ".")
        else:
            out.append(f"Ocupa el puesto {s['rank']} de los juegos más jugados de Steam; Steam no publica su conteo en vivo.")
        if s.get("peak_today"):
            out.append(f"Su pico reportado en el último corte diario de Steam fue de {num(s['peak_today'])} jugadores.")
    for en in it["entries"]:
        if en["store"] == "Steam" and en["list"].startswith("Más jugados"):
            continue
        if en["store"] == "Nintendo":
            out.append(f"Nintendo reporta {en['detail']} en {en['list'].replace('Más vendidos de ', '').replace(' (acumulado)', '')} "
                       f"({en['when']}); es su puesto {en['pos']} entre los más vendidos de esa consola.")
        else:
            extra = f" ({en['detail']})" if en["detail"] else ""
            out.append(f"{en['store']}: puesto {en['pos']} en {en['list'][0].lower() + en['list'][1:]}{extra}, {en['when']}.")
    return out


def store_links(it):
    links = []
    if it["appid"]:
        links.append(f'<a href="https://store.steampowered.com/app/{it["appid"]}/" target="_blank" rel="noopener">Ver en Steam</a>')
    if it["xbox_id"]:
        links.append(f'<a href="https://www.xbox.com/en-US/games/store/x/{e(it["xbox_id"])}" target="_blank" rel="noopener">Ver en la tienda de Xbox</a>')
    return links


def platforms_of(it):
    p = []
    for en in it["entries"]:
        name = {"Steam": "PC (Steam)", "Xbox": "Xbox Series X|S", "PlayStation": "PlayStation"}.get(en["store"])
        if en["store"] == "Nintendo":
            name = en["list"].replace("Más vendidos de ", "").replace(" (acumulado)", "")
        if name and name not in p:
            p.append(name)
    return p


def indexable(it):
    """Solo se indexan páginas con una cifra propia o presencia en varias listas; las demás serían páginas casi vacías."""
    s = it["steam"]
    return bool((s and (s.get("current") or s.get("peak_today"))) or any(en.get("units") for en in it["entries"])
                or len(it["entries"]) >= 2)


def answer(it):
    """La respuesta directa: el dato principal del juego en una frase que se entiende sola."""
    name, s = it["name"], it["steam"]
    if s and s.get("current"):
        return (f"{name} tiene {num(s['current'])} jugadores conectados en Steam y es el número {s['rank']} "
                "de los juegos más jugados de Steam.")
    nin = next((en for en in it["entries"] if en["store"] == "Nintendo"), None)
    if nin:
        console = nin["list"].replace("Más vendidos de ", "").replace(" (acumulado)", "")
        return f"Nintendo reporta {nin['detail']} de {name} en {console} ({nin['when']})."
    en = min(it["entries"], key=lambda x: x["pos"])
    return f"{name} está en el puesto {en['pos']} de {en['store']}: {en['list'][0].lower() + en['list'][1:]} ({en['when']})."


def past(txt):
    """La respuesta en pasado, para juegos que ya no están en las listas."""
    for x, y in ((" tiene ", " tenía "), (" y es el ", " y era el "), (" está en ", " estaba en "), ("Nintendo reporta ", "Nintendo reportaba ")):
        txt = txt.replace(x, y)
    return txt


def game_page(it, base, updated, related, updated_iso, img=None, stale=None):
    rel = "../../"
    url = f"{base}juego/{it['slug']}/"
    name = it["name"]
    stores = sorted({en["store"] for en in it["entries"]}, key=["Steam", "Xbox", "PlayStation", "Nintendo"].index)
    s = it["steam"]
    lead = []
    if s and s.get("current"):
        lead.append(f"{num(s['current'])} jugadores en Steam ahora")
    nin = next((en for en in it["entries"] if en["store"] == "Nintendo"), None)
    if nin:
        lead.append(f"{mill(nin['units'])} vendidas en {nin['list'].replace('Más vendidos de ', '').replace(' (acumulado)', '')}")
    what = (["jugadores"] if s and s.get("current") else []) + (["ventas"] if nin else []) + ["ranking"]
    title = f"{name}: {', '.join(what[:-1]) + ' y ' + what[-1] if len(what) > 1 else what[0]} en {', '.join(stores)} | GamePulse"
    desc = (f"{name} en datos oficiales: " + ("; ".join(lead) + "; " if lead else "") +
            f"su posición en los rankings de {', '.join(stores)}, con fuente y fecha.")[:300]
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "@id": f"{url}#page", "url": url, "name": title, "description": desc, "inLanguage": "es",
         "dateModified": updated_iso, "isPartOf": {"@type": "WebSite", "@id": f"{base}#site", "name": "GamePulse", "url": base},
         "publisher": {"@type": "Organization", "@id": f"{base}#org", "name": "GamePulse", "url": base},
         "about": {"@id": f"{url}#game"}, "breadcrumb": {"@id": f"{url}#crumbs"}},
        {"@type": "VideoGame", "@id": f"{url}#game", "name": name, "url": url,
         "gamePlatform": platforms_of(it),
         **({"sameAs": [f"https://store.steampowered.com/app/{it['appid']}/"]} if it["appid"] else {})},
        {"@type": "BreadcrumbList", "@id": f"{url}#crumbs", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "GamePulse", "item": base},
            {"@type": "ListItem", "position": 2, "name": "Juegos", "item": f"{base}juegos/"},
            {"@type": "ListItem", "position": 3, "name": name, "item": url}]},
    ]}
    extra = f'  <script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n'
    if not indexable(it):
        extra += '  <meta name="robots" content="noindex, follow">\n'
    if it["series"] and not stale:
        extra += f'  <script src="{rel}vendor/echarts-5.5.1.min.js" defer></script>\n'
    out = [HEAD.format(title=e(title), desc=e(desc), url=url, base=base, rel=rel, extra_head=extra + ANALYTICS, img=img or f"{base}og.png")]
    out.append('  <main class="wrap game">\n')
    out.append(f'    <nav class="crumbs" aria-label="Ruta"><a href="{rel}">GamePulse</a> › <a href="{rel}juegos/">Juegos</a> › <span>{e(name)}</span></nav>\n')
    out.append(f'    <section class="game-hero">\n      <h1>{e(name)}</h1>\n')
    who = stores[0] if len(stores) == 1 else ", ".join(stores[:-1]) + " y " + stores[-1]
    if stale:
        out.append(f'      <p class="lede">{e(name)} ya no aparece en ninguna de las listas oficiales que sigue GamePulse desde el '
                   f'<time datetime="{stale}">{fdate(stale)}</time>. Su último dato registrado: {e(past(answer(it)))}</p>\n')
    else:
        out.append(f'      <p class="lede">{e(answer(it))} Datos oficiales de {e(who)}, actualizados el '
                   f'<time datetime="{updated_iso}">{updated}</time>.</p>\n')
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
        out.append('    <section class="card">\n      <header class="card-head"><div><h2>Jugadores en Steam</h2>'
                   f'<p class="sub">Jugadores conectados en cada captura de GamePulse, desde el {fts(pts[0][0])}.</p></div>'
                   '<span class="badge badge-real">Oficial · Steam Web API</span></header>\n'
                   '      <div class="chart" id="gameChart" role="img" aria-label="Línea con los jugadores conectados en Steam a lo largo del tiempo"></div>\n'
                   f'      <script type="application/json" id="gameSeries">{json.dumps(pts)}</script>\n'
                   '      <footer class="card-foot"><span>El historial empieza cuando GamePulse comenzó a registrar este juego; se llena con el tiempo.</span></footer>\n'
                   "    </section>\n")
    # Dónde aparece (tabla sin colores, bordes simples)
    out.append(f'    <section class="card">\n      <header class="card-head"><div><h2>{"Dónde aparecía" if stale else "Dónde aparece"}</h2>'
               '<p class="sub">Su posición en cada lista oficial. Las tiendas publican el orden, no las cifras de venta.</p></div></header>\n'
               '      <div class="table-plain"><table><thead><tr><th>Tienda</th><th>Lista</th><th class="num">Puesto</th><th>Detalle</th><th>Fecha del dato</th></tr></thead><tbody>\n')
    for en in it["entries"]:
        out.append(f'        <tr><td>{e(en["store"])}</td><td><a href="{e(en["src"])}" target="_blank" rel="noopener">{e(en["list"])}</a></td>'
                   f'<td class="num">{en["pos"]}</td><td>{e(en["detail"]) or "—"}</td><td>{e(en["when"])}</td></tr>\n')
    out.append("      </tbody></table></div>\n    </section>\n")
    # Datos clave en texto
    out.append('    <section class="card">\n      <header class="card-head"><div><h2>Datos clave</h2></div></header>\n      <ul class="facts">\n')
    for f in facts_text(it):
        out.append(f"        <li>{e(f)}</li>\n")
    out.append("      </ul>\n    </section>\n")
    if related:
        out.append('    <section class="card">\n      <header class="card-head"><div><h2>Otros juegos</h2></div></header>\n      <ul class="related">\n')
        for r in related:
            out.append(f'        <li><a href="{rel}juego/{r["slug"]}/">{e(r["name"])}</a></li>\n')
        out.append("      </ul>\n    </section>\n")
    out.append("  </main>\n")
    out.append(FOOT.format(rel=rel))
    return "".join(out)


def index_page(games, base, updated, updated_iso, gone=()):
    rel = "../"
    title = "Todos los juegos: jugadores, ventas y rankings | GamePulse"
    desc = "Índice de juegos con sus datos oficiales en Steam, Xbox, PlayStation Store y Nintendo: jugadores, unidades vendidas y posiciones en cada tienda."
    url = f"{base}juegos/"
    ordered = sorted(games, key=lambda x: norm(x["name"]))
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "@id": f"{url}#page", "url": url, "name": title, "description": desc, "inLanguage": "es",
         "dateModified": updated_iso, "isPartOf": {"@type": "WebSite", "@id": f"{base}#site", "name": "GamePulse", "url": base},
         "publisher": {"@type": "Organization", "@id": f"{base}#org", "name": "GamePulse", "url": base},
         "breadcrumb": {"@id": f"{url}#crumbs"}, "mainEntity": {"@id": f"{url}#list"}},
        {"@type": "ItemList", "@id": f"{url}#list", "numberOfItems": len(ordered), "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": it["name"], "url": f"{base}juego/{it['slug']}/"} for i, it in enumerate(ordered)]},
        {"@type": "BreadcrumbList", "@id": f"{url}#crumbs", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "GamePulse", "item": base},
            {"@type": "ListItem", "position": 2, "name": "Juegos", "item": url}]},
    ]}
    extra = f'  <script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n'
    out = [HEAD.format(title=e(title), desc=e(desc), url=url, base=base, rel=rel, extra_head=extra + ANALYTICS, img=f"{base}og.png")]
    out.append('  <main class="wrap game">\n')
    out.append(f'    <nav class="crumbs" aria-label="Ruta"><a href="{rel}">GamePulse</a> › <span>Juegos</span></nav>\n')
    out.append(f'    <section class="game-hero">\n      <h1>Juegos</h1>\n      <p class="lede">{len(games)} juegos aparecen hoy en alguna lista oficial de Steam, Xbox, PlayStation Store o Nintendo. Actualizado el <time datetime="{updated_iso}">{updated}</time>.</p>\n')
    out.append('      <input class="search" id="gameSearch" type="search" placeholder="Buscar un juego" aria-label="Buscar un juego">\n    </section>\n')
    out.append('    <section class="card">\n      <header class="card-head"><div><h2>De la A a la Z</h2>'
               '<p class="sub">Los puntos de color indican en qué tiendas aparece cada juego.</p></div></header>\n'
               '      <ul class="game-index" id="gameIndex">\n')
    for it in ordered:
        stores = sorted({en["store"] for en in it["entries"]}, key=["Steam", "Xbox", "PlayStation", "Nintendo"].index)
        dots = "".join(f'<i class="sdot" data-brand="{BRAND[st]}" title="{st}"></i>' for st in stores)
        out.append(f'        <li data-n="{e(norm(it["name"]))}"><a href="{rel}juego/{it["slug"]}/">{e(it["name"])}</a><span class="sdots" aria-label="{e(", ".join(stores))}">{dots}</span></li>\n')
    out.append("      </ul>\n"
               '      <p class="index-note">Fuentes: <a href="https://store.steampowered.com/charts/" target="_blank" rel="noopener">Steam Charts</a>, '
               '<a href="https://www.xbox.com/en-US/games/browse" target="_blank" rel="noopener">tienda de Xbox</a>, '
               '<a href="https://blog.playstation.com/" target="_blank" rel="noopener">PlayStation Blog</a> (más descargados del mes) y '
               '<a href="https://www.nintendo.co.jp/ir/en/finance/software/index.html" target="_blank" rel="noopener">Nintendo IR</a>. '
               f'Detalle de cada fuente en <a href="{rel}#fuentes">Fuentes</a>.</p>\n'
               "    </section>\n")
    if gone:
        out.append('    <section class="card">\n      <header class="card-head"><div><h2>Ya no están en las listas</h2>'
                   '<p class="sub">Juegos que salieron de todas las listas oficiales. Su página conserva el último dato.</p></div></header>\n'
                   '      <ul class="related">\n')
        for it, last in sorted(gone, key=lambda x: x[1], reverse=True):
            out.append(f'        <li><a href="{rel}juego/{it["slug"]}/">{e(it["name"])}</a> <span class="sub">· hasta el {fdate(last)}</span></li>\n')
        out.append("      </ul>\n    </section>\n")
    out.append("  </main>\n")
    out.append(FOOT.format(rel=rel))
    return "".join(out)


ANALYTICS = ""  # etiqueta de GoatCounter; la pone write_game_pages


def og_for(it, path, updated, stale=None):
    """Imagen para compartir del juego: su cifra principal y dónde aparece."""
    tiles = kpis(it)
    stores = sorted({en["store"] for en in it["entries"]}, key=["Steam", "Xbox", "PlayStation", "Nintendo"].index)
    if tiles:
        _, plat, value, metric, _ = tiles[0]
        metric = f"{metric} · {plat}" if plat not in metric else metric
    else:
        value, metric = "", ""
    rows = [(br, plat, f"{val} · {met[:22]}") for br, plat, val, met, _ in tiles[1:5]]
    foot = f"Último dato · {fdate(stale)}" if stale else f"Datos oficiales · {updated}"
    return ogimg.render(path, it["name"], value, metric, rows=rows, kicker=" · ".join(stores), foot=foot)


STALE_INDEX_DAYS = 180  # un juego que salió de las listas se sigue indexando este tiempo


def write_game_pages(web, base, load, analytics="", state_dir=None):
    global ANALYTICS
    ANALYTICS = analytics
    steam, stores, xbox = load("steam.json"), load("stores.json"), load("xbox.json")
    plat, nin = load("platforms.json"), load("nintendo.json")
    updated_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    updated = fdate(updated_iso)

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
    top = sorted(games.values(), key=lambda x: -x["score"])
    images = ogimg.available()

    out_dir = web / "juego"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    sitemap = []
    for it in games.values():
        mine = {en["store"] for en in it["entries"]}
        related = [r for r in top if r is not it and mine & {en["store"] for en in r["entries"]}][:8]
        d = out_dir / it["slug"]
        d.mkdir(parents=True, exist_ok=True)
        img = f"{base}juego/{it['slug']}/og.png" if images and og_for(it, d / "og.png", updated) else None
        (d / "index.html").write_text(game_page(it, base, updated, related, updated_iso, img=img), encoding="utf-8")
    for it, last in gone:
        days = (datetime.fromisoformat(updated_iso) - datetime.fromisoformat(last)).days
        it["_index"] = indexable(it) and days <= STALE_INDEX_DAYS
        mine = {en["store"] for en in it["entries"]}
        related = [r for r in top if mine & {en["store"] for en in r["entries"]}][:8]
        d = out_dir / it["slug"]
        d.mkdir(parents=True, exist_ok=True)
        img = f"{base}juego/{it['slug']}/og.png" if images and og_for(it, d / "og.png", updated, stale=last) else None
        page = game_page(it, base, updated, related, updated_iso, img=img, stale=last)
        if not it["_index"] and "noindex" not in page:
            page = page.replace("</head>", '  <meta name="robots" content="noindex, follow">\n</head>', 1)
        (d / "index.html").write_text(page, encoding="utf-8")
    (web / "juegos").mkdir(exist_ok=True)
    (web / "juegos" / "index.html").write_text(
        index_page(list(games.values()), base, updated, updated_iso, gone=gone), encoding="utf-8")
    (web / "data" / "games.json").write_text(
        json.dumps({k: v["slug"] for k, v in seen.items()}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    if seen_path:
        seen_path.parent.mkdir(parents=True, exist_ok=True)
        seen_path.write_text(json.dumps(seen, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    # el sitemap solo lleva las indexables
    return ([f"juego/{it['slug']}/" for it in top if indexable(it)] +
            [f"juego/{it['slug']}/" for it, _ in gone if it["_index"]])

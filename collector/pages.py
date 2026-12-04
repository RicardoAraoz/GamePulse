"""Páginas de contenido de GamePulse que salen de los datos:

  - web/semana/<año>-w<semana>/  resumen de cada semana (lunes a domingo, UTC). La semana en curso
                                  se rehace cada hora; al cerrar queda fija en data/estado/semanas/.
  - web/semana/                   archivo de semanas.
  - web/comparar/<a>-vs-<b>/      consolas cara a cara, con fecha y fuente de cada cifra.
  - web/comparar/                 índice de comparaciones.
  - web/acerca/                   quién hace GamePulse y cómo se obtienen los datos.
"""
import json
import sqlite3
from datetime import date, datetime, timedelta, timezone

import ogimg
from games import FOOT, HEAD, clean, e, fdate, norm, num

UTC = timezone.utc
ANALYTICS = ""


def head(title, desc, url, base, rel, ld, img=None, extra=""):
    x = f'  <script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n' + extra + ANALYTICS
    return HEAD.format(title=e(title), desc=e(desc), url=url, base=base, rel=rel, extra_head=x, img=img or f"{base}og.png")


def crumbs(rel, *items):
    parts = [f'<a href="{rel}">GamePulse</a>'] + [f'<a href="{rel}{h}">{e(t)}</a>' if h else f"<span>{e(t)}</span>" for t, h in items]
    return f'    <nav class="crumbs" aria-label="Ruta">{" › ".join(parts)}</nav>\n'


def ld_page(kind, url, base, title, desc, updated_iso, crumbs_list, **more):
    return {"@context": "https://schema.org", "@graph": [
        {"@type": kind, "@id": f"{url}#page", "url": url, "name": title, "description": desc, "inLanguage": "es",
         "dateModified": updated_iso,
         "isPartOf": {"@type": "WebSite", "@id": f"{base}#site", "name": "GamePulse", "url": base},
         "publisher": {"@type": "Organization", "@id": f"{base}#org", "name": "GamePulse", "url": base}, **more},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(crumbs_list)]}]}


def write(web, path, page):
    d = web / path
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(page, encoding="utf-8")


def mill(v, dec=2):
    txt = f"{v:,.{dec}f}"
    if "." in txt:
        txt = txt.rstrip("0").rstrip(".")
    return f"{txt} millones"


def cut(txt, n=160):
    """Descripción para buscadores: hasta n caracteres, sin cortar palabras."""
    if len(txt) <= n:
        return txt
    return txt[: txt.rfind(" ", 0, n - 1)].rstrip(",;:") + "…"


SOURCES = [("Steam Charts", "https://store.steampowered.com/charts/"),
           ("Steam Web API", "https://partner.steamgames.com/doc/webapi/ISteamUserStats"),
           ("Tienda de Xbox", "https://www.xbox.com/en-US/games/browse"),
           ("Epic Games Store", "https://store.epicgames.com/en-US/free-games"),
           ("Nintendo IR", "https://www.nintendo.co.jp/ir/en/finance/hard_soft/index.html"),
           ("Sony Interactive", "https://sonyinteractive.com/en/our-company/business-data-sales/"),
           ("PlayStation Blog", "https://blog.playstation.com/"),
           ("Microsoft (resultados en SEC EDGAR)", "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0000789019")]


def src_links(names):
    return ", ".join(f'<a href="{u}" target="_blank" rel="noopener">{e(n)}</a>' for n, u in SOURCES if n in names)


def dshort(d):
    return fdate(d.isoformat())


def drange(a, b):
    """«30 de noviembre al 6 de diciembre de 2026» (sin repetir el año ni el mes si coinciden)."""
    fa, fb = dshort(a), dshort(b)
    if a.year == b.year:
        fa = fa.rsplit(" de ", 1)[0]
        if a.month == b.month:
            fa = str(a.day)
    return f"{fa} al {fb}"


# ================================================================ semanas

def week_of(d):
    monday = d - timedelta(days=d.weekday())
    iso = monday.isocalendar()
    return f"{iso[0]}-w{iso[1]:02d}", monday


def compute_week(db, monday, stores):
    """Lo que pasó en la semana que empieza en `monday`, con la base de datos de GamePulse."""
    s = int(datetime.combine(monday, datetime.min.time(), UTC).timestamp())
    t = s + 7 * 86400
    first, last = db.execute("SELECT min(ts), max(ts) FROM snapshots WHERE ts >= ? AND ts < ?", (s, t)).fetchone()
    if not first:
        return None
    names = dict(db.execute("SELECT appid, name FROM apps"))
    top = db.execute("""SELECT appid, max(players), avg(players) FROM snapshots WHERE ts >= ? AND ts < ?
                        GROUP BY appid ORDER BY max(players) DESC LIMIT 10""", (s, t)).fetchall()
    prev = dict(db.execute("""SELECT appid, avg(players) FROM snapshots WHERE ts >= ? AND ts < ? GROUP BY appid""",
                           (s - 7 * 86400, s)).fetchall())
    played = [{"name": clean(names.get(a, str(a))), "appid": a, "peak": p, "avg": round(v),
               "prev_avg": round(prev[a]) if a in prev else None} for a, p, v in top]
    on = db.execute("SELECT max(users), avg(users) FROM online WHERE ms >= ? AND ms < ?", (s * 1000, t * 1000)).fetchone()
    peak = db.execute("SELECT max(peak) FROM online_peak WHERE ms >= ? AND ms < ?", (s * 1000, t * 1000)).fetchone()[0]
    online = {"max": max(x for x in (on[0], peak) if x) if (on[0] or peak) else None, "avg": round(on[1]) if on[1] else None}
    roll = db.execute("SELECT max(rollup_date) FROM charts WHERE rollup_date >= ? AND rollup_date < ?", (s - 86400, t)).fetchone()[0]
    movers = {"up": [], "down": [], "new": []}
    if roll:
        rows = db.execute("SELECT appid, rank, last_week_rank FROM charts WHERE rollup_date = ?", (roll,)).fetchall()
        withd = [(clean(names.get(a, str(a))), r, lw, lw - r) for a, r, lw in rows if lw and lw > 0]
        movers["up"] = [{"name": n, "rank": r, "prev": lw} for n, r, lw, dlt in sorted(withd, key=lambda x: -x[3]) if dlt > 0][:5]
        movers["down"] = [{"name": n, "rank": r, "prev": lw} for n, r, lw, dlt in sorted(withd, key=lambda x: x[3]) if dlt < 0][:5]
        movers["new"] = [{"name": clean(names.get(a, str(a))), "rank": r} for a, r, lw in sorted(rows, key=lambda x: x[1]) if not lw or lw <= 0][:5]
        movers["date"] = datetime.fromtimestamp(roll, UTC).date().isoformat()
    xb = {}
    xf, xl = db.execute("SELECT min(ts), max(ts) FROM xbox_ranks WHERE list = 'most_popular' AND ts >= ? AND ts < ?", (s, t)).fetchone()
    if xl:
        now = db.execute("SELECT rank, name FROM xbox_ranks WHERE list = 'most_popular' AND ts = ? AND rank <= 10 ORDER BY rank", (xl,)).fetchall()
        before = {n: r for r, n in db.execute("SELECT rank, name FROM xbox_ranks WHERE list = 'most_popular' AND ts = ?", (xf,))}
        xb = {"top": [{"name": n, "rank": r, "prev": before.get(n)} for r, n in now], "from": xf, "to": xl}
    out = {"monday": monday.isoformat(), "first": first, "last": last, "played": played, "online": online,
           "movers": movers, "xbox": xb, "computed_at": int(datetime.now(UTC).timestamp())}
    if stores:  # las tiendas solo dan su lista actual: se guarda la que había durante la semana
        ts = stores.get("steam_top_sellers") or {}
        if ts.get("items"):
            out["sellers"] = {"week_start": ts.get("week_start"), "items": [x["name"] for x in ts["items"][:10]]}
        wl = stores.get("steam_wishlist") or {}
        if wl.get("items"):
            out["wishlist"] = [x["name"] for x in wl["items"][:10]]
        ep = stores.get("epic_free") or {}
        if ep.get("current"):
            out["epic"] = [{"name": g["name"], "end": g["end"][:10]} for g in ep["current"]]
    return out


def week_lede(w):
    mon = date.fromisoformat(w["monday"])
    parts = []
    if w["played"]:
        g = w["played"][0]
        parts.append(f"el juego más jugado en Steam fue {g['name']}, con un pico de {num(g['peak'])} jugadores conectados")
    if w["online"].get("max"):
        parts.append(f"Steam llegó a {mill(w['online']['max'] / 1e6, 1)} de usuarios conectados al mismo tiempo")
    if w.get("sellers"):
        parts.append(f"el juego con más ingresos en Steam (EE.UU.) fue {w['sellers']['items'][0]}")
    txt = f"En la semana del {drange(mon, mon + timedelta(days=6))}, " + "; ".join(parts) + "."
    return txt[0].upper() + txt[1:]


def link_game(name, slugs, rel):
    slug = slugs.get(norm(name))
    return f'<a href="{rel}juego/{slug}/">{e(name)}</a>' if slug else e(name)


def week_page(code, w, base, slugs, closed, prev_code, next_code, updated_iso, img):
    rel = "../../"
    url = f"{base}semana/{code}/"
    mon = date.fromisoformat(w["monday"])
    sun = mon + timedelta(days=6)
    title = f"Semana {int(code.split('-w')[1])} de {code[:4]}: lo más jugado y vendido | GamePulse"
    lede = week_lede(w)
    since = datetime.fromtimestamp(w["first"], UTC).date()
    ld = ld_page("Article", url, base, title, lede, updated_iso,
                 [("GamePulse", base), ("Resumen semanal", f"{base}semana/"), (f"Semana del {dshort(mon)}", url)],
                 headline=f"Semana del {drange(mon, sun)} en los videojuegos",
                 datePublished=(sun if closed else since).isoformat(),
                 author={"@type": "Organization", "@id": f"{base}#org", "name": "GamePulse", "url": base}, image=img or f"{base}og.png")
    o = [head(title, cut(lede), url, base, rel, ld, img)]
    o.append('  <main class="wrap game">\n')
    o.append(crumbs(rel, ("Resumen semanal", "semana/"), (f"Semana del {dshort(mon)}", None)))
    badge = "" if closed else ' <span class="badge">En curso · se actualiza cada hora</span>'
    o.append(f'    <section class="game-hero">\n      <h1>Semana del {drange(mon, sun)}</h1>\n'
             f'      <p class="lede">{e(lede)}</p>\n      <p class="game-links">{badge.strip()}</p>\n    </section>\n')
    if since > mon:
        o.append(f'    <p class="kpi-caveat">GamePulse empezó a registrar el {dshort(since)}; esta semana solo cubre desde ese día.</p>\n')
    # Steam: más jugados
    if w["played"]:
        o.append('    <section class="card">\n      <header class="card-head"><div><h2>Lo más jugado en Steam</h2>'
                 '<p class="sub">Pico y promedio de jugadores conectados en las capturas de GamePulse durante la semana.</p></div>'
                 '<span class="badge badge-real">Oficial · Steam Web API</span></header>\n'
                 '      <div class="table-plain"><table><thead><tr><th class="num">#</th><th>Juego</th><th class="num">Pico</th>'
                 '<th class="num">Promedio</th><th class="num">Vs. semana anterior</th></tr></thead><tbody>\n')
        for i, g in enumerate(w["played"], 1):
            ch = "—"
            if g.get("prev_avg"):
                pct = (g["avg"] - g["prev_avg"]) / g["prev_avg"] * 100
                ch = f"{pct:+.0f} %"
            o.append(f'        <tr><td class="num">{i}</td><td>{link_game(g["name"], slugs, rel)}</td><td class="num">{num(g["peak"])}</td>'
                     f'<td class="num">{num(g["avg"])}</td><td class="num">{ch}</td></tr>\n')
        o.append("      </tbody></table></div>\n")
        if w["online"].get("max"):
            o.append(f'      <p class="sub">Usuarios conectados a Steam: máximo de {mill(w["online"]["max"] / 1e6, 1)}'
                     + (f', promedio de {mill(w["online"]["avg"] / 1e6, 1)}' if w["online"].get("avg") else "") + ".</p>\n")
        o.append("    </section>\n")
    mv = w["movers"]
    if mv.get("up") or mv.get("down"):
        o.append('    <section class="card">\n      <header class="card-head"><div><h2>Quién subió y quién bajó en Steam</h2>'
                 f'<p class="sub">Puesto en el ranking diario de Steam del {fdate(mv["date"])} contra el de una semana antes.</p></div></header>\n'
                 '      <div class="wish-cols">\n')
        for key, label in (("up", "Subieron"), ("down", "Bajaron")):
            o.append(f'        <div><h3 class="col-title">{label}</h3><ol class="plain-list">\n')
            for x in mv.get(key, []):
                o.append(f'          <li>{link_game(x["name"], slugs, rel)}: del {x["prev"]} al {x["rank"]}</li>\n')
            o.append("        </ol></div>\n")
        o.append("      </div>\n")
        if mv.get("new"):
            o.append("      <p class=\"sub\">Entraron al top 100: " + ", ".join(
                f'{link_game(x["name"], slugs, rel)} (#{x["rank"]})' for x in mv["new"]) + ".</p>\n")
        o.append("    </section>\n")
    if w.get("xbox", {}).get("top"):
        o.append('    <section class="card">\n      <header class="card-head"><div><h2>Lo más popular en Xbox</h2>'
                 '<p class="sub">Top 10 de la tienda de Xbox (Series X|S, EE.UU.) al cierre de la semana y su puesto al inicio.</p></div></header>\n'
                 '      <div class="table-plain"><table><thead><tr><th class="num">#</th><th>Juego</th><th class="num">Al inicio</th></tr></thead><tbody>\n')
        for x in w["xbox"]["top"]:
            o.append(f'        <tr><td class="num">{x["rank"]}</td><td>{link_game(x["name"], slugs, rel)}</td>'
                     f'<td class="num">{x["prev"] or "Nuevo"}</td></tr>\n')
        o.append("      </tbody></table></div>\n    </section>\n")
    lists = []
    if w.get("sellers"):
        lists.append(("Más vendidos en Steam (EE.UU.)", w["sellers"]["items"]))
    if w.get("wishlist"):
        lists.append(("Más deseados en Steam", w["wishlist"]))
    if lists:
        o.append('    <section class="card">\n      <header class="card-head"><div><h2>Tiendas</h2>'
                 '<p class="sub">Las listas que publica Steam, como estaban durante la semana. Steam da el orden, no las ventas.</p></div></header>\n'
                 '      <div class="wish-cols">\n')
        for label, items in lists:
            o.append(f'        <div><h3 class="col-title">{e(label)}</h3><ol class="plain-list">\n' +
                     "".join(f"          <li>{link_game(n, slugs, rel)}</li>\n" for n in items) + "        </ol></div>\n")
        o.append("      </div>\n")
        if w.get("epic"):
            o.append('      <p class="sub">Gratis en Epic Games Store: ' + ", ".join(
                f'{e(g["name"])} (hasta el {fdate(g["end"])})' for g in w["epic"]) + ".</p>\n")
        o.append("    </section>\n")
    nav = []
    if prev_code:
        nav.append(f'<a href="{rel}semana/{prev_code}/">‹ Semana anterior</a>')
    nav.append(f'<a href="{rel}semana/">Todas las semanas</a>')
    if next_code:
        nav.append(f'<a href="{rel}semana/{next_code}/">Semana siguiente ›</a>')
    o.append(f'    <p class="index-note">Fuentes: {src_links(["Steam Charts", "Steam Web API", "Tienda de Xbox", "Epic Games Store"])}. '
             'Los picos y promedios son cuentas de GamePulse con sus capturas de cada hora.</p>\n')
    o.append(f'    <p class="game-links">{" · ".join(nav)}</p>\n  </main>\n')
    o.append(FOOT.format(rel=rel))
    return "".join(o)


def weeks_index(weeks, base, updated_iso):
    rel = "../"
    url = f"{base}semana/"
    title = "Resumen semanal de videojuegos: lo más jugado y vendido | GamePulse"
    desc = "Cada semana, lo más jugado en Steam, quién subió y quién bajó, lo más popular en Xbox y lo más vendido y deseado, con datos oficiales."
    ld = ld_page("CollectionPage", url, base, title, desc, updated_iso, [("GamePulse", base), ("Resumen semanal", url)])
    o = [head(title, desc, url, base, rel, ld)]
    o.append('  <main class="wrap game">\n' + crumbs(rel, ("Resumen semanal", None)))
    o.append('    <section class="game-hero">\n      <h1>Resumen semanal</h1>\n'
             '      <p class="lede">Qué se jugó y qué se vendió cada semana, de lunes a domingo, con los datos que publica cada plataforma.</p>\n    </section>\n')
    o.append('    <section class="card">\n      <header class="card-head"><div><h2>Todas las semanas</h2></div></header>\n')
    for code, w, closed in weeks:
        mon = date.fromisoformat(w["monday"])
        tag = "" if closed else " · en curso"
        o.append(f'      <div class="qa"><h3><a href="{rel}semana/{code}/">Semana del {drange(mon, mon + timedelta(days=6))}</a>{tag}</h3>'
                 f'<p>{e(week_lede(w))}</p></div>\n')
    o.append("    </section>\n  </main>\n" + FOOT.format(rel=rel))
    return "".join(o)


def write_weeks(web, base, db_path, stores, slugs, state_dir, now):
    """Rehace la semana en curso (y la guarda) y publica todas las semanas guardadas."""
    sdir = state_dir / "semanas"
    sdir.mkdir(parents=True, exist_ok=True)
    today = now.date()
    code, monday = week_of(today)
    if db_path.exists():
        db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:
            w = compute_week(db, monday, stores)
            if w:
                (sdir / f"{code}.json").write_text(json.dumps(w, ensure_ascii=False), encoding="utf-8")
            # una semana que cerró sin quedar guardada (p. ej. si no hubo corrida el domingo) se completa con la base
            pcode, pmon = week_of(today - timedelta(days=7))
            if not (sdir / f"{pcode}.json").exists():
                pw = compute_week(db, pmon, None)
                if pw:
                    (sdir / f"{pcode}.json").write_text(json.dumps(pw, ensure_ascii=False), encoding="utf-8")
        finally:
            db.close()
    files = sorted(sdir.glob("*.json"))
    weeks = []
    for f in files:
        w = json.loads(f.read_text(encoding="utf-8"))
        weeks.append((f.stem, w, date.fromisoformat(w["monday"]) + timedelta(days=7) <= today))
    out = web / "semana"
    updated_iso = today.isoformat()
    paths = []
    for i, (c, w, closed) in enumerate(weeks):
        prev_c = weeks[i - 1][0] if i > 0 else None
        next_c = weeks[i + 1][0] if i + 1 < len(weeks) else None
        img = None
        if ogimg.available():
            mon = date.fromisoformat(w["monday"])
            g = w["played"][0] if w["played"] else None
            rows = [("steam", "Steam", f"#{j} {x['name'][:18]}") for j, x in enumerate(w["played"][1:4], 2)]
            if ogimg.render(out / c / "og.png", f"Semana del {dshort(mon)}", f"{num(g['peak'])}" if g else "",
                            f"jugadores en {g['name']}, lo más jugado en Steam" if g else "", rows=rows,
                            kicker="Resumen semanal", foot=f"Datos oficiales · {drange(mon, mon + timedelta(days=6))}"):
                img = f"{base}semana/{c}/og.png"
        write(web, f"semana/{c}", week_page(c, w, base, slugs, closed, prev_c, next_c, updated_iso, img))
        paths.append(f"semana/{c}/")
    write(web, "semana", weeks_index(list(reversed(weeks)), base, updated_iso))
    return ["semana/"] + paths


# ================================================================ comparaciones

PAIRS = [("ps5", "switch2"), ("ps5", "xsx"), ("switch2", "xsx"), ("ps5", "switch"), ("switch", "ps4"), ("switch", "switch2")]
SLUG = {"ps5": "ps5", "switch2": "switch-2", "xsx": "xbox-series", "switch": "switch", "ps4": "ps4", "3ds": "3ds", "wiiu": "wii-u"}
BR = {"Nintendo": "nintendo", "Sony": "playstation", "Microsoft": "xbox"}


def months_between(a, b):
    return (b.year - a.year) * 12 + (b.month - a.month) + (b.day - a.day) / 30.44


def short(h):
    return h.get("label") or f"{h['units']:,.2f}".rstrip("0").rstrip(".") + " M"


def hw_val(h):
    if h.get("estimate"):
        return f"≈ {mill(h['units'])} (estimado)"
    return f"más de {mill(h['units'])}" if h.get("approx") else mill(h["units"])


def compare_page(a, b, plat, base, updated_iso, img):
    rel = "../../"
    slug = f"{SLUG[a['id']]}-vs-{SLUG[b['id']]}"
    url = f"{base}comparar/{slug}/"
    title = f"{a['name']} vs {b['name']}: consolas vendidas | GamePulse"
    rows = []
    for h in (a, b):
        launch, asof = date.fromisoformat(h["launch"]), date.fromisoformat(h["as_of"])
        m = months_between(launch, asof)
        rows.append((h, launch, asof, m, h["units"] / m if m > 0 else None))
    (ha, la, aa, ma, ra), (hb, lb, ab, mb, rb) = rows
    lead = (f"{ha['name']} lleva {hw_val(ha)} de consolas vendidas (al {fdate(ha['as_of'])}) y "
            f"{hb['name']} lleva {hw_val(hb)} (al {fdate(hb['as_of'])}).")
    if ra and rb:
        faster = ha if ra > rb else hb
        lead += (f" Como salieron en fechas distintas ({ha['name']} en {fdate(ha['launch'][:7])} y {hb['name']} en {fdate(hb['launch'][:7])}), "
                 f"lo justo es comparar el ritmo: {ha['name']} promedia {ra:.2f} millones al mes desde su lanzamiento y "
                 f"{hb['name']} {rb:.2f} millones; va más rápido {faster['name']}.")
    desc = cut(lead)
    ld = ld_page("WebPage", url, base, title, desc, updated_iso,
                 [("GamePulse", base), ("Comparar", f"{base}comparar/"), (f"{a['name']} vs {b['name']}", url)])
    o = [head(title, desc, url, base, rel, ld, img)]
    o.append('  <main class="wrap game">\n' + crumbs(rel, ("Comparar", "comparar/"), (f"{a['name']} vs {b['name']}", None)))
    o.append(f'    <section class="game-hero">\n      <h1>{e(a["name"])} vs {e(b["name"])}</h1>\n      <p class="lede">{e(lead)}</p>\n    </section>\n')
    o.append('    <div class="kpis game-kpis">\n')
    for h, launch, asof, m, rate in rows:
        o.append(f'      <div class="kpi" data-brand="{BR[h["company"]]}"><div class="kpi-platform">{e(h["name"])}</div>'
                 f'<div class="kpi-value">{e(short(h))}</div>'
                 f'<div class="kpi-metric">Consolas vendidas</div><div class="kpi-note">al {fdate(h["as_of"])}'
                 + (" · estimado de analistas" if h.get("estimate") else "") + "</div></div>\n")
    o.append("    </div>\n")
    o.append('    <section class="card">\n      <header class="card-head"><div><h2>Cara a cara</h2>'
             '<p class="sub">Cifras acumuladas en el mundo desde el lanzamiento.</p></div></header>\n'
             '      <div class="table-plain"><table><thead><tr><th>Dato</th>'
             f'<th>{e(ha["name"])}</th><th>{e(hb["name"])}</th></tr></thead><tbody>\n')
    def tr(label, va, vb):
        o.append(f"        <tr><td>{label}</td><td>{va}</td><td>{vb}</td></tr>\n")
    tr("Empresa", e(ha["company"]), e(hb["company"]))
    tr("Consolas vendidas", e(hw_val(ha)), e(hw_val(hb)))
    tr("Fecha del dato", fdate(ha["as_of"]), fdate(hb["as_of"]))
    tr("Lanzamiento", fdate(ha["launch"]), fdate(hb["launch"]))
    tr("Meses a la venta (a la fecha del dato)", f"{ma:.0f}", f"{mb:.0f}")
    tr("Promedio por mes", f"{ra:.2f} millones" if ra else "—", f"{rb:.2f} millones" if rb else "—")
    tr("Tipo de dato", "Estimado de analistas" if ha.get("estimate") else "Oficial", "Estimado de analistas" if hb.get("estimate") else "Oficial")
    o.append("      </tbody></table></div>\n")
    notes = []
    src = plat.get("sources", {})
    for h in (ha, hb):
        if h["company"] == "Nintendo":
            notes.append(f'{e(h["name"])}: <a href="{src.get("nintendo_hw")}" target="_blank" rel="noopener">Nintendo IR</a>, ventas mundiales acumuladas.')
        elif h["company"] == "Sony":
            notes.append(f'{e(h["name"])}: <a href="{src.get("sony_hw")}" target="_blank" rel="noopener">Sony Interactive</a>, unidades enviadas a tiendas (sell-in), publicadas como «más de».')
        elif h.get("estimate_sources"):
            notes.append(f'{e(h["name"])}: Microsoft no publica ventas; estimado de ' + " y ".join(
                f'<a href="{e(x["url"])}" target="_blank" rel="noopener">{e(x["who"])}</a> ({e(x["value"])})' for x in h["estimate_sources"]) + ".")
    o.append('      <footer class="card-foot"><span>Fuentes: ' + " ".join(notes) +
             " El promedio por mes es una cuenta de GamePulse: consolas vendidas entre los meses desde el lanzamiento.</span></footer>\n    </section>\n")
    others = [f'<a href="{rel}comparar/{SLUG[x]}-vs-{SLUG[y]}/">{e(n1)} vs {e(n2)}</a>' for x, y, n1, n2 in OTHER if (x, y) != (a["id"], b["id"])]
    o.append(f'    <section class="card">\n      <header class="card-head"><div><h2>Otras comparaciones</h2></div></header>\n'
             f'      <ul class="related">' + "".join(f"<li>{x}</li>" for x in others) + "</ul>\n    </section>\n  </main>\n")
    o.append(FOOT.format(rel=rel))
    return slug, "".join(o), lead


OTHER = []


def write_compare(web, base, plat, updated_iso):
    hw = {h["id"]: h for h in (plat or {}).get("hardware", []) if h.get("launch")}
    pairs = [(a, b) for a, b in PAIRS if a in hw and b in hw]
    OTHER[:] = [(a, b, hw[a]["name"], hw[b]["name"]) for a, b in pairs]
    rel = "../"
    items, paths = [], []
    for a, b in pairs:
        ha, hb = hw[a], hw[b]
        slug = f"{SLUG[a]}-vs-{SLUG[b]}"
        img = None
        if ogimg.available():
            rows = [(BR[h["company"]], h["name"][:20], short(h)) for h in (ha, hb)]
            if ogimg.render(web / "comparar" / slug / "og.png", f"{ha['name']} vs {hb['name']}", "", "Consolas vendidas en el mundo, con fecha y fuente",
                            rows=rows, kicker="Comparación", foot=f"Datos oficiales · actualizado {fdate(updated_iso)}"):
                img = f"{base}comparar/{slug}/og.png"
        slug, page, lead = compare_page(ha, hb, plat, base, updated_iso, img)
        write(web, f"comparar/{slug}", page)
        items.append((slug, ha, hb, lead))
        paths.append(f"comparar/{slug}/")
    url = f"{base}comparar/"
    title = "Comparar consolas: PS5, Switch 2, Xbox Series y más | GamePulse"
    desc = "Consolas cara a cara: cuántas ha vendido cada una, desde cuándo y a qué ritmo, con la fuente oficial de cada cifra."
    ld = ld_page("CollectionPage", url, base, title, desc, updated_iso, [("GamePulse", base), ("Comparar", url)])
    o = [head(title, desc, url, base, rel, ld)]
    o.append('  <main class="wrap game">\n' + crumbs(rel, ("Comparar", None)))
    o.append('    <section class="game-hero">\n      <h1>Comparar consolas</h1>\n'
             f'      <p class="lede">{e(desc)}</p>\n    </section>\n')
    o.append('    <section class="card">\n      <header class="card-head"><div><h2>Comparaciones</h2></div></header>\n')
    for slug, ha, hb, lead in items:
        o.append(f'      <div class="qa"><h3><a href="{rel}comparar/{slug}/">{e(ha["name"])} vs {e(hb["name"])}</a></h3><p>{e(lead)}</p></div>\n')
    o.append("    </section>\n  </main>\n" + FOOT.format(rel=rel))
    write(web, "comparar", "".join(o))
    return ["comparar/"] + paths


# ================================================================ acerca de

def write_about(web, base, updated_iso):
    rel = "../"
    url = f"{base}acerca/"
    title = "Acerca de GamePulse y cómo obtenemos los datos | GamePulse"
    desc = "Quién hace GamePulse, de dónde salen sus datos de Steam, PlayStation, Xbox, Nintendo y Epic, y cada cuánto se actualizan."
    ld = ld_page("AboutPage", url, base, title, desc, updated_iso, [("GamePulse", base), ("Acerca de", url)],
                 about={"@type": "Organization", "@id": f"{base}#org", "name": "GamePulse", "url": base,
                        "sameAs": ["https://github.com/RicardoAraoz/GamePulse"]})
    q = [
        ("¿Qué es GamePulse?",
         "GamePulse es un proyecto independiente, sin relación con Valve, Sony, Microsoft, Nintendo ni Epic Games. Pone lado a lado lo que "
         "cada plataforma publica sobre sus jugadores, ventas y rankings, siempre con la fuente y la fecha de cada cifra."),
        ("¿De dónde salen los datos?",
         "De fuentes públicas oficiales: la API web de Steam y sus listas de más vendidos y más deseados; la tienda de Xbox; la promoción de "
         "juegos gratis de Epic Games Store; los reportes trimestrales de Nintendo y de Sony; el blog de PlayStation para los más descargados; "
         "y los comunicados de resultados de Microsoft. La lista completa, con enlaces, está en la sección Fuentes de la portada."),
        ("¿Cada cuánto se actualiza?",
         "Steam, Xbox y Epic se consultan cada hora de forma automática. Las cifras de Nintendo, Sony y Microsoft cambian cuando cada empresa "
         "publica su reporte trimestral y se capturan a mano. Si una fuente falla, la página muestra su último dato y un aviso de datos atrasados."),
        ("¿Qué no hace GamePulse?",
         "No inventa cifras de venta. Las tiendas solo publican el orden de sus listas, así que GamePulse muestra posiciones, no unidades. "
         "La única excepción son las consolas Xbox Series X|S, que Microsoft no publica: se muestra el estimado de analistas, marcado como «Estimado»."),
        ("¿Cómo se calcula el historial de jugadores?",
         "Steam solo informa cuántos jugadores hay en este momento. GamePulse guarda esa cifra cada hora para los 100 juegos más jugados y "
         "con eso arma las gráficas, los picos y los resúmenes semanales. El historial empieza el día en que GamePulse comenzó a registrar."),
        ("¿Puedo usar los datos?",
         "Sí. Los datos de GamePulse están en archivos JSON públicos dentro del sitio (carpeta data) y el código es abierto en GitHub. "
         "Si los usas, cita a GamePulse y a la fuente original de cada cifra."),
        ("¿Cómo reporto un error?",
         "Abre un reporte en GitHub en github.com/RicardoAraoz/GamePulse/issues con el dato, la página y la fuente correcta."),
    ]
    o = [head(title, desc, url, base, rel, ld)]
    o.append('  <main class="wrap game">\n' + crumbs(rel, ("Acerca de", None)))
    o.append('    <section class="game-hero">\n      <h1>Acerca de GamePulse</h1>\n'
             '      <p class="lede">Un sitio para ver, en un solo lugar y con datos oficiales, qué se juega y qué se vende en cada plataforma.</p>\n    </section>\n')
    o.append('    <section class="card">\n      <header class="card-head"><div><h2>Cómo funciona</h2></div></header>\n')
    for qq, a in q:
        o.append(f"      <div class=\"qa\"><h3>{e(qq)}</h3><p>{e(a)}</p></div>\n")
    o.append(f'      <footer class="card-foot"><span>Código y datos: <a href="https://github.com/RicardoAraoz/GamePulse" target="_blank" rel="noopener">GitHub</a> · '
             f'Fuentes detalladas: <a href="{rel}#fuentes">Fuentes</a>. Actualizado el <time datetime="{updated_iso}">{fdate(updated_iso)}</time>.</span></footer>\n')
    o.append('    </section>\n    <section class="card">\n      <header class="card-head"><div><h2>Fuentes oficiales</h2>'
             '<p class="sub">Cada cifra del sitio sale de una de estas fuentes.</p></div></header>\n      <ul class="related">\n'
             + "".join(f'        <li><a href="{u}" target="_blank" rel="noopener">{e(n)}</a></li>\n' for n, u in SOURCES)
             + "      </ul>\n")
    o.append("    </section>\n  </main>\n" + FOOT.format(rel=rel))
    write(web, "acerca", "".join(o))
    return ["acerca/"]


def write_pages(web, base, load, root, analytics=""):
    global ANALYTICS
    ANALYTICS = analytics
    now = datetime.now(UTC)
    updated_iso = now.date().isoformat()
    try:
        slugs = json.loads((web / "data" / "games.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        slugs = {}
    paths = write_weeks(web, base, root / "data" / "telemetria.db", load("stores.json"), slugs, root / "data" / "estado", now)
    paths += write_compare(web, base, load("platforms.json"), updated_iso)
    paths += write_about(web, base, updated_iso)
    return paths

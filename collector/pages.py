"""Páginas de contenido de Ludoradar que salen de los datos, en español y en inglés (/en/):

  - web/semana/<año>-w<semana>/  resumen de cada semana (lunes a domingo, UTC). La semana en curso
                                  se rehace cada hora; al cerrar queda fija en data/estado/semanas/.
  - web/semana/                   archivo de semanas.
  - web/comparar/<a>-vs-<b>/      consolas cara a cara, con fecha y fuente de cada cifra.
  - web/comparar/                 índice de comparaciones.
  - web/acerca/                   quién hace Ludoradar y cómo se obtienen los datos.
En inglés: web/en/week/, web/en/compare/, web/en/about/ (ver i18n.SEG).
"""
import json
import sqlite3
from datetime import date, datetime, timedelta, timezone

import i18n
import ogimg
from games import clean, e, foot_html, head_html, norm, num, ld_json
from i18n import T, fdate

UTC = timezone.utc


def head(title, desc, es_path, base, ld, img=None, extra=""):
    x = f'  <script type="application/ld+json">{ld_json(ld)}</script>\n' + extra
    return head_html(title, desc, es_path, base, x, img)


def crumbs(rel, *items):
    """items: (texto, ruta en español o None para la página actual)."""
    parts = [f'<a href="{rel}">Ludoradar</a>'] + [
        f'<a href="{rel}{i18n.local(h)}">{e(t)}</a>' if h else f"<span>{e(t)}</span>" for t, h in items]
    return f'    <nav class="crumbs" aria-label="{T("Ruta", "Breadcrumb")}">{" › ".join(parts)}</nav>\n'


def ld_page(kind, es_path, base, title, desc, updated_iso, crumbs_list, **more):
    """crumbs_list: [(nombre, ruta en español)]."""
    url = base + i18n.to_lang(es_path)
    return {"@context": "https://schema.org", "@graph": [
        {"@type": kind, "@id": f"{url}#page", "url": url, "name": title, "description": desc, "inLanguage": i18n.LANG,
         "dateModified": updated_iso,
         "isPartOf": {"@type": "WebSite", "@id": f"{base}#site", "name": "Ludoradar", "url": base},
         "publisher": {"@type": "Organization", "@id": f"{base}#org", "name": "Ludoradar", "url": base}, **more},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": base + i18n.to_lang(p)} for i, (n, p) in enumerate(crumbs_list)]}]}


def write(web, es_path, page):
    d = web / i18n.to_lang(es_path)
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(page, encoding="utf-8")


def mill(v, dec=2):
    return i18n.mill(v, dec)


def cut(txt, n=160):
    """Descripción para buscadores: hasta n caracteres, sin cortar palabras."""
    if len(txt) <= n:
        return txt
    return txt[: txt.rfind(" ", 0, n - 1)].rstrip(",;:") + "…"


SOURCES = [("Steam Charts", "Steam Charts", "https://store.steampowered.com/charts/"),
           ("Steam Web API", "Steam Web API", "https://partner.steamgames.com/doc/webapi/ISteamUserStats"),
           ("Tienda de Xbox", "Xbox Store", "https://www.xbox.com/en-US/games/browse"),
           ("Epic Games Store", "Epic Games Store", "https://store.epicgames.com/en-US/free-games"),
           ("Nintendo IR", "Nintendo IR", "https://www.nintendo.co.jp/ir/en/finance/hard_soft/index.html"),
           ("Sony Interactive", "Sony Interactive", "https://sonyinteractive.com/en/our-company/business-data-sales/"),
           ("PlayStation Blog", "PlayStation Blog", "https://blog.playstation.com/"),
           ("Microsoft (resultados en SEC EDGAR)", "Microsoft (earnings on SEC EDGAR)",
            "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0000789019")]


def src_links(names):
    return ", ".join(f'<a href="{u}" target="_blank" rel="noopener">{e(T(es, en))}</a>' for es, en, u in SOURCES if es in names)


def dshort(d):
    return fdate(d.isoformat())


def drange(a, b):
    """«30 de noviembre al 6 de diciembre de 2026» / «November 30 to December 6, 2026» (sin repetir año ni mes si coinciden)."""
    if i18n.is_en():
        if a.year == b.year and a.month == b.month:
            return f"{i18n.MONTHS['en'][a.month - 1]} {a.day}–{b.day}, {b.year}"
        fa = f"{i18n.MONTHS['en'][a.month - 1]} {a.day}" + ("" if a.year == b.year else f", {a.year}")
        return f"{fa} to {dshort(b)}"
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
    """Lo que pasó en la semana que empieza en `monday`, con la base de datos de Ludoradar."""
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




def week_num(code):
    return int(code.split("-w")[1])


def sellers_range(w):
    """Fechas de la lista de más vendidos guardada con la semana. La semana de Steam va de martes a lunes, así que no
    coincide con la de Ludoradar (lunes a domingo). Sin fecha de inicio devuelve None."""
    ws = (w.get("sellers") or {}).get("week_start")
    if not ws:
        return None
    a = datetime.fromtimestamp(ws, UTC).date()
    return a, a + timedelta(days=6)


def week_lede(w):
    mon = date.fromisoformat(w["monday"])
    parts = []
    if w["played"]:
        g = w["played"][0]
        parts.append(T(f"el juego más jugado en Steam fue {g['name']}, con un pico de {num(g['peak'])} jugadores conectados",
                       f"the most played game on Steam was {g['name']}, with a peak of {num(g['peak'])} players online"))
    if w["online"].get("max"):
        parts.append(T(f"Steam llegó a {mill(w['online']['max'] / 1e6, 1)} de usuarios conectados al mismo tiempo",
                       f"Steam reached {mill(w['online']['max'] / 1e6, 1)} concurrent users"))
    sr = sellers_range(w)
    # la lista solo se menciona si sus fechas tocan esta semana, y siempre con las fechas que le pone Steam
    if sr and sr[0] <= mon + timedelta(days=6) and sr[1] >= mon:
        parts.append(T(f"la lista de más vendidos de Steam del {drange(*sr)} (mundial, por ingresos) la encabezó {w['sellers']['items'][0]}",
                       f"{w['sellers']['items'][0]} topped Steam's worldwide top sellers list (by revenue) for {drange(*sr)}"))
    txt = T(f"En la semana del {drange(mon, mon + timedelta(days=6))}, ", f"In the week of {drange(mon, mon + timedelta(days=6))}, ") + "; ".join(parts) + "."
    return txt[0].upper() + txt[1:]


def link_game(name, slugs, rel):
    slug = slugs.get(norm(name))
    return f'<a href="{rel}{i18n.seg("juego")}/{slug}/">{e(name)}</a>' if slug else e(name)


def week_page(code, w, base, slugs, closed, prev_code, next_code, updated_iso, img):
    es_path = f"semana/{code}/"
    root, rel = i18n.rels(es_path)
    W = i18n.seg("semana")
    mon = date.fromisoformat(w["monday"])
    sun = mon + timedelta(days=6)
    title = T(f"Semana {week_num(code)} de {code[:4]}: lo más jugado y vendido | Ludoradar",
              f"Week {week_num(code)} of {code[:4]}: most played and best-selling | Ludoradar")
    lede = week_lede(w)
    since = datetime.fromtimestamp(w["first"], UTC).date()
    wk = T(f"Semana del {dshort(mon)}", f"Week of {dshort(mon)}")
    ld = ld_page("Article", es_path, base, title, cut(lede), updated_iso,
                 [("Ludoradar", ""), (T("Resumen semanal", "Weekly summary"), "semana/"), (wk, es_path)],
                 headline=T(f"Semana del {drange(mon, sun)} en los videojuegos", f"The week of {drange(mon, sun)} in video games"),
                 datePublished=(sun if closed else since).isoformat(),
                 author={"@type": "Organization", "@id": f"{base}#org", "name": "Ludoradar", "url": base}, image=img or f"{base}og.png")
    o = [head(title, cut(lede), es_path, base, ld, img)]
    o.append('  <main class="wrap game">\n')
    o.append(crumbs(rel, (T("Resumen semanal", "Weekly summary"), "semana/"), (wk, None)))
    badge = "" if closed else f'<span class="badge">{T("En curso · se actualiza varias veces al día", "In progress · updated several times a day")}</span>'
    o.append(f'    <section class="game-hero">\n      <h1>{T("Semana del", "Week of")} {drange(mon, sun)}</h1>\n'
             f'      <p class="lede">{e(lede)}</p>\n      <p class="game-links">{badge}</p>\n    </section>\n')
    if since > mon:
        o.append('    <p class="kpi-caveat">' + T(f"Ludoradar empezó a registrar el {dshort(since)}; esta semana solo cubre desde ese día.",
                                                   f"Ludoradar started tracking on {dshort(since)}; this week only covers from that day.") + "</p>\n")
    # Steam: más jugados
    if w["played"]:
        o.append(f'    <section class="card">\n      <header class="card-head"><div><h2>{T("Lo más jugado en Steam", "Most played on Steam")}</h2>'
                 f'<p class="sub">{T("Pico y promedio de jugadores conectados en las capturas de Ludoradar durante la semana.", "Peak and average players online in Ludoradar snapshots during the week.")}</p></div>'
                 f'<span class="badge badge-real">{T("Oficial", "Official")} · Steam Web API</span></header>\n'
                 f'      <div class="table-plain"><table><thead><tr><th class="num">#</th><th>{T("Juego", "Game")}</th><th class="num">{T("Pico", "Peak")}</th>'
                 f'<th class="num">{T("Promedio", "Average")}</th><th class="num">{T("Vs. semana anterior", "Vs. previous week")}</th></tr></thead><tbody>\n')
        for i, g in enumerate(w["played"], 1):
            ch = "—"
            if g.get("prev_avg"):
                pct = (g["avg"] - g["prev_avg"]) / g["prev_avg"] * 100
                ch = f"{pct:+.0f} %" if not i18n.is_en() else f"{pct:+.0f}%"
            o.append(f'        <tr><td class="num">{i}</td><td>{link_game(g["name"], slugs, rel)}</td><td class="num">{num(g["peak"])}</td>'
                     f'<td class="num">{num(g["avg"])}</td><td class="num">{ch}</td></tr>\n')
        o.append("      </tbody></table></div>\n")
        on = w["online"]
        if on.get("max"):
            o.append('      <p class="sub">' + T(f"Usuarios conectados a Steam: máximo de {mill(on['max'] / 1e6, 1)}"
                                                 + (f", promedio de {mill(on['avg'] / 1e6, 1)}" if on.get("avg") else ""),
                                                 f"Steam users online: maximum of {mill(on['max'] / 1e6, 1)}"
                                                 + (f", average of {mill(on['avg'] / 1e6, 1)}" if on.get("avg") else "")) + ".</p>\n")
        o.append("    </section>\n")
    mv = w["movers"]
    mdate = fdate(mv["date"]) if mv.get("date") else ""
    if mv.get("up") or mv.get("down"):
        o.append(f'    <section class="card">\n      <header class="card-head"><div><h2>{T("Quién subió y quién bajó en Steam", "Who rose and who fell on Steam")}</h2>'
                 f'<p class="sub">{T(f"Puesto en el ranking diario de Steam del {mdate} contra el de una semana antes.", f"Rank in Steam's daily chart of {mdate} versus a week earlier.")}</p></div></header>\n'
                 '      <div class="wish-cols">\n')
        for key, label in (("up", T("Subieron", "Rose")), ("down", T("Bajaron", "Fell"))):
            o.append(f'        <div><h3 class="col-title">{label}</h3><ol class="plain-list">\n')
            for x in mv.get(key, []):
                pr, rk = x["prev"], x["rank"]
                o.append(f'          <li>{link_game(x["name"], slugs, rel)}: {T(f"del {pr} al {rk}", f"from {pr} to {rk}")}</li>\n')
            o.append("        </ol></div>\n")
        o.append("      </div>\n")
        if mv.get("new"):
            o.append(f'      <p class="sub">{T("Entraron al top 100", "Entered the top 100")}: ' + ", ".join(
                f'{link_game(x["name"], slugs, rel)} (#{x["rank"]})' for x in mv["new"]) + ".</p>\n")
        o.append("    </section>\n")
    if w.get("xbox", {}).get("top"):
        o.append(f'    <section class="card">\n      <header class="card-head"><div><h2>{T("Lo más popular en Xbox", "Most popular on Xbox")}</h2>'
                 f'<p class="sub">{T("Top 10 de la tienda de Xbox (Series X|S, EE.UU.) al cierre de la semana y su puesto al inicio.", "Xbox Store top 10 (Series X|S, US) at the end of the week and its rank at the start.")}</p></div></header>\n'
                 f'      <div class="table-plain"><table><thead><tr><th class="num">#</th><th>{T("Juego", "Game")}</th><th class="num">{T("Al inicio", "At the start")}</th></tr></thead><tbody>\n')
        for x in w["xbox"]["top"]:
            o.append(f'        <tr><td class="num">{x["rank"]}</td><td>{link_game(x["name"], slugs, rel)}</td>'
                     f'<td class="num">{x["prev"] or T("Nuevo", "New")}</td></tr>\n')
        o.append("      </tbody></table></div>\n    </section>\n")
    lists = []
    if w.get("sellers"):
        sr = sellers_range(w)
        when = T(f", lista del {drange(*sr)}", f", list for {drange(*sr)}") if sr else ""
        lists.append((T("Más vendidos en Steam (mundial)", "Top sellers on Steam (worldwide)") + when, w["sellers"]["items"]))
    if w.get("wishlist"):
        lists.append((T("Más deseados en Steam", "Most wishlisted on Steam"), w["wishlist"]))
    if lists:
        o.append(f'    <section class="card">\n      <header class="card-head"><div><h2>{T("Tiendas", "Stores")}</h2>'
                 f'<p class="sub">{T("Las listas que publica Steam, como estaban durante la semana. La semana de ventas de Steam va de martes a lunes, por eso sus fechas no coinciden con las de este resumen. Steam da el orden, no las ventas.", "The lists Steam publishes, as they stood during the week. Steam's sales week runs Tuesday to Monday, so its dates don't match this summary's. Steam gives the order, not sales.")}</p></div></header>\n'
                 '      <div class="wish-cols">\n')
        for label, items in lists:
            o.append(f'        <div><h3 class="col-title">{e(label)}</h3><ol class="plain-list">\n' +
                     "".join(f"          <li>{link_game(n, slugs, rel)}</li>\n" for n in items) + "        </ol></div>\n")
        o.append("      </div>\n")
        if w.get("epic"):
            o.append(f'      <p class="sub">{T("Gratis en Epic Games Store", "Free on the Epic Games Store")}: ' + ", ".join(
                f'{e(g["name"])} ({T("hasta el", "until")} {fdate(g["end"])})' for g in w["epic"]) + ".</p>\n")
        o.append("    </section>\n")
    nav = []
    if prev_code:
        nav.append(f'<a href="{rel}{W}/{prev_code}/">‹ {T("Semana anterior", "Previous week")}</a>')
    nav.append(f'<a href="{rel}{W}/">{T("Todas las semanas", "All weeks")}</a>')
    if next_code:
        nav.append(f'<a href="{rel}{W}/{next_code}/">{T("Semana siguiente", "Next week")} ›</a>')
    o.append(f'    <p class="index-note">{T("Fuentes", "Sources")}: {src_links(["Steam Charts", "Steam Web API", "Tienda de Xbox", "Epic Games Store"])}. '
             + T("Los picos y promedios son cuentas de Ludoradar con sus capturas automáticas.", "Peaks and averages are Ludoradar calculations from its automatic snapshots.") + "</p>\n")
    o.append(f'    <p class="game-links">{" · ".join(nav)}</p>\n  </main>\n')
    o.append(foot_html(es_path))
    return "".join(o)


def weeks_index(weeks, base, updated_iso):
    es_path = "semana/"
    root, rel = i18n.rels(es_path)
    W = i18n.seg("semana")
    title = T("Resumen semanal de videojuegos: lo más jugado y vendido | Ludoradar", "Weekly video game summary: most played and best-selling | Ludoradar")
    desc = T("Cada semana, lo más jugado en Steam, quién subió y quién bajó, lo más popular en Xbox y lo más vendido y deseado, con datos oficiales.",
             "Every week, the most played on Steam, who rose and who fell, the most popular on Xbox and the best-selling and most wishlisted, with official data.")
    ld = ld_page("CollectionPage", es_path, base, title, desc, updated_iso, [("Ludoradar", ""), (T("Resumen semanal", "Weekly summary"), es_path)])
    o = [head(title, desc, es_path, base, ld)]
    o.append('  <main class="wrap game">\n' + crumbs(rel, (T("Resumen semanal", "Weekly summary"), None)))
    o.append(f'    <section class="game-hero">\n      <h1>{T("Resumen semanal", "Weekly summary")}</h1>\n'
             f'      <p class="lede">{T("Qué se jugó y qué se vendió cada semana, de lunes a domingo, con los datos que publica cada plataforma.", "What was played and what sold each week, Monday to Sunday, with the data each platform publishes.")}</p>\n    </section>\n')
    o.append(f'    <section class="card">\n      <header class="card-head"><div><h2>{T("Todas las semanas", "All weeks")}</h2></div></header>\n')
    for code, w, closed in weeks:
        mon = date.fromisoformat(w["monday"])
        tag = "" if closed else T(" · en curso", " · in progress")
        o.append(f'      <div class="qa"><h3><a href="{rel}{W}/{code}/">{T("Semana del", "Week of")} {drange(mon, mon + timedelta(days=6))}</a>{tag}</h3>'
                 f'<p>{e(week_lede(w))}</p></div>\n')
    o.append("    </section>\n  </main>\n" + foot_html(es_path))
    return "".join(o)


def write_weeks(web, base, db_path, stores, slugs, state_dir, now):
    """Rehace la semana en curso (y la guarda) una vez, y publica todas las semanas guardadas en los dos idiomas."""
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
    weeks = []
    for f in sorted(sdir.glob("*.json")):
        w = json.loads(f.read_text(encoding="utf-8"))
        weeks.append((f.stem, w, date.fromisoformat(w["monday"]) + timedelta(days=7) <= today))
    updated_iso = today.isoformat()
    paths = []
    for lang in ("es", "en"):
        i18n.set_lang(lang)
        for i, (c, w, closed) in enumerate(weeks):
            prev_c = weeks[i - 1][0] if i > 0 else None
            next_c = weeks[i + 1][0] if i + 1 < len(weeks) else None
            es_path = f"semana/{c}/"
            img = None
            if ogimg.available():
                mon = date.fromisoformat(w["monday"])
                g = w["played"][0] if w["played"] else None
                rows = [("steam", "Steam", f"#{j} {x['name'][:18]}") for j, x in enumerate(w["played"][1:4], 2)]
                if ogimg.render(web / i18n.to_lang(es_path) / "og.png", T(f"Semana del {dshort(mon)}", f"Week of {dshort(mon)}"),
                                f"{num(g['peak'])}" if g else "",
                                T(f"jugadores en {g['name']}, lo más jugado en Steam", f"players in {g['name']}, most played on Steam") if g else "",
                                rows=rows, kicker=T("Resumen semanal", "Weekly summary"),
                                foot=T("Datos oficiales · ", "Official data · ") + drange(mon, mon + timedelta(days=6))):
                    img = f"{base}{i18n.to_lang(es_path)}og.png"
            write(web, es_path, week_page(c, w, base, slugs, closed, prev_c, next_c, updated_iso, img))
            if lang == "es":
                paths.append(es_path)
        write(web, "semana/", weeks_index(list(reversed(weeks)), base, updated_iso))
    i18n.set_lang("es")
    return ["semana/"] + paths


# ================================================================ comparaciones

PAIRS = [("ps5", "switch2"), ("ps5", "xsx"), ("switch2", "xsx"), ("ps5", "switch"), ("switch", "ps4"), ("switch", "switch2")]
SLUG = {"ps5": "ps5", "switch2": "switch-2", "xsx": "xbox-series", "switch": "switch", "ps4": "ps4", "3ds": "3ds", "wiiu": "wii-u"}
BR = {"Nintendo": "nintendo", "Sony": "playstation", "Microsoft": "xbox"}


def months_between(a, b):
    return (b.year - a.year) * 12 + (b.month - a.month) + (b.day - a.day) / 30.44


def short(h):
    lab = h.get("label")
    if lab and i18n.is_en():
        lab = lab.replace("Más de", "More than").replace("(estimado)", "(estimate)")
    return lab or f"{h['units']:,.2f}".rstrip("0").rstrip(".") + " M"


def hw_val(h):
    if h.get("estimate"):
        return f"≈ {mill(h['units'])} " + T("(estimado)", "(estimate)")
    return T(f"más de {mill(h['units'])}", f"more than {mill(h['units'])}") if h.get("approx") else mill(h["units"])


def compare_page(a, b, plat, base, updated_iso, img):
    slug = f"{SLUG[a['id']]}-vs-{SLUG[b['id']]}"
    es_path = f"comparar/{slug}/"
    root, rel = i18n.rels(es_path)
    C = i18n.seg("comparar")
    title = T(f"{a['name']} vs {b['name']}: consolas vendidas | Ludoradar", f"{a['name']} vs {b['name']}: consoles sold | Ludoradar")
    rows = []
    for h in (a, b):
        launch, asof = date.fromisoformat(h["launch"]), date.fromisoformat(h["as_of"])
        m = months_between(launch, asof)
        rows.append((h, launch, asof, m, h["units"] / m if m > 0 else None))
    (ha, la, aa, ma, ra), (hb, lb, ab, mb, rb) = rows
    lead = T(f"{ha['name']} lleva {hw_val(ha)} de consolas vendidas (al {fdate(ha['as_of'])}) y "
             f"{hb['name']} lleva {hw_val(hb)} (al {fdate(hb['as_of'])}).",
             f"{ha['name']} has sold {hw_val(ha)} consoles (as of {fdate(ha['as_of'])}) and "
             f"{hb['name']} has sold {hw_val(hb)} (as of {fdate(hb['as_of'])}).")
    if ra and rb:
        faster = ha if ra > rb else hb
        lead += T(f" Como salieron en fechas distintas ({ha['name']} en {fdate(ha['launch'][:7])} y {hb['name']} en {fdate(hb['launch'][:7])}), "
                  f"lo justo es comparar el ritmo: {ha['name']} promedia {ra:.2f} millones al mes desde su lanzamiento y "
                  f"{hb['name']} {rb:.2f} millones; va más rápido {faster['name']}.",
                  f" Since they launched at different times ({ha['name']} in {fdate(ha['launch'][:7])} and {hb['name']} in {fdate(hb['launch'][:7])}), "
                  f"the fair comparison is the pace: {ha['name']} averages {ra:.2f} million a month since launch and "
                  f"{hb['name']} {rb:.2f} million; {faster['name']} is selling faster.")
    desc = cut(lead)
    ld = ld_page("WebPage", es_path, base, title, desc, updated_iso,
                 [("Ludoradar", ""), (T("Comparar", "Compare"), "comparar/"), (f"{a['name']} vs {b['name']}", es_path)])
    o = [head(title, desc, es_path, base, ld, img)]
    o.append('  <main class="wrap game">\n' + crumbs(rel, (T("Comparar", "Compare"), "comparar/"), (f"{a['name']} vs {b['name']}", None)))
    o.append(f'    <section class="game-hero">\n      <h1>{e(a["name"])} vs {e(b["name"])}</h1>\n      <p class="lede">{e(lead)}</p>\n    </section>\n')
    o.append('    <div class="kpis game-kpis">\n')
    for h, launch, asof, m, rate in rows:
        o.append(f'      <div class="kpi" data-brand="{BR[h["company"]]}"><div class="kpi-platform">{e(h["name"])}</div>'
                 f'<div class="kpi-value">{e(short(h))}</div>'
                 f'<div class="kpi-metric">{T("Consolas vendidas", "Consoles sold")}</div><div class="kpi-note">{T("al", "as of")} {fdate(h["as_of"])}'
                 + (T(" · estimado de analistas", " · analyst estimate") if h.get("estimate") else "") + "</div></div>\n")
    o.append("    </div>\n")
    o.append(f'    <section class="card">\n      <header class="card-head"><div><h2>{T("Cara a cara", "Head to head")}</h2>'
             f'<p class="sub">{T("Cifras acumuladas en el mundo desde el lanzamiento.", "Cumulative worldwide figures since launch.")}</p></div></header>\n'
             f'      <div class="table-plain"><table><thead><tr><th>{T("Dato", "Figure")}</th>'
             f'<th>{e(ha["name"])}</th><th>{e(hb["name"])}</th></tr></thead><tbody>\n')

    def tr(label, va, vb):
        o.append(f"        <tr><td>{label}</td><td>{va}</td><td>{vb}</td></tr>\n")
    kind = lambda h: T("Estimado de analistas", "Analyst estimate") if h.get("estimate") else T("Oficial", "Official")
    tr(T("Empresa", "Company"), e(ha["company"]), e(hb["company"]))
    tr(T("Consolas vendidas", "Consoles sold"), e(hw_val(ha)), e(hw_val(hb)))
    tr(T("Fecha del dato", "Data date"), fdate(ha["as_of"]), fdate(hb["as_of"]))
    tr(T("Lanzamiento", "Launch"), fdate(ha["launch"]), fdate(hb["launch"]))
    tr(T("Meses a la venta (a la fecha del dato)", "Months on sale (as of the data date)"), f"{ma:.0f}", f"{mb:.0f}")
    tr(T("Promedio por mes", "Average per month"), f"{ra:.2f} {T('millones', 'million')}" if ra else "—",
       f"{rb:.2f} {T('millones', 'million')}" if rb else "—")
    tr(T("Tipo de dato", "Data type"), kind(ha), kind(hb))
    o.append("      </tbody></table></div>\n")
    notes = []
    src = plat.get("sources", {})
    for h in (ha, hb):
        if h["company"] == "Nintendo":
            notes.append(f'{e(h["name"])}: <a href="{src.get("nintendo_hw")}" target="_blank" rel="noopener">Nintendo IR</a>, '
                         + T("ventas mundiales acumuladas.", "cumulative worldwide sales."))
        elif h["company"] == "Sony":
            notes.append(f'{e(h["name"])}: <a href="{src.get("sony_hw")}" target="_blank" rel="noopener">Sony Interactive</a>, '
                         + T("unidades enviadas a tiendas (sell-in), publicadas como «más de».", "units shipped to stores (sell-in), published as “more than”."))
        elif h.get("estimate_sources"):
            notes.append(f'{e(h["name"])}: ' + T("Microsoft no publica ventas; estimado de ", "Microsoft doesn't publish sales; estimate from ") + T(" y ", " and ").join(
                f'<a href="{e(x["url"])}" target="_blank" rel="noopener">{e(x["who"])}</a> ({e(x["value"])})' for x in h["estimate_sources"]) + ".")
    o.append(f'      <footer class="card-foot"><span>{T("Fuentes", "Sources")}: ' + " ".join(notes) +
             T(" El promedio por mes es una cuenta de Ludoradar: consolas vendidas entre los meses desde el lanzamiento.",
               " The monthly average is a Ludoradar calculation: consoles sold divided by months since launch.") + "</span></footer>\n    </section>\n")
    others = [f'<a href="{rel}{C}/{SLUG[x]}-vs-{SLUG[y]}/">{e(n1)} vs {e(n2)}</a>' for x, y, n1, n2 in OTHER if (x, y) != (a["id"], b["id"])]
    o.append(f'    <section class="card">\n      <header class="card-head"><div><h2>{T("Otras comparaciones", "Other comparisons")}</h2></div></header>\n'
             f'      <ul class="related">' + "".join(f"<li>{x}</li>" for x in others) + "</ul>\n    </section>\n  </main>\n")
    o.append(foot_html(es_path))
    return slug, "".join(o), lead


OTHER = []


def write_compare(web, base, plat, updated_iso):
    hw = {h["id"]: h for h in (plat or {}).get("hardware", []) if h.get("launch")}
    pairs = [(a, b) for a, b in PAIRS if a in hw and b in hw]
    OTHER[:] = [(a, b, hw[a]["name"], hw[b]["name"]) for a, b in pairs]
    paths = []
    for lang in ("es", "en"):
        i18n.set_lang(lang)
        es_idx = "comparar/"
        root, rel = i18n.rels(es_idx)
        C = i18n.seg("comparar")
        items = []
        for a, b in pairs:
            ha, hb = hw[a], hw[b]
            slug = f"{SLUG[a]}-vs-{SLUG[b]}"
            es_path = f"comparar/{slug}/"
            img = None
            if ogimg.available():
                rows = [(BR[h["company"]], h["name"][:20], short(h)) for h in (ha, hb)]
                if ogimg.render(web / i18n.to_lang(es_path) / "og.png", f"{ha['name']} vs {hb['name']}", "",
                                T("Consolas vendidas en el mundo, con fecha y fuente", "Consoles sold worldwide, with date and source"),
                                rows=rows, kicker=T("Comparación", "Comparison"),
                                foot=T(f"Datos oficiales · actualizado {fdate(updated_iso)}", f"Official data · updated {fdate(updated_iso)}")):
                    img = f"{base}{i18n.to_lang(es_path)}og.png"
            slug, page, lead = compare_page(ha, hb, plat, base, updated_iso, img)
            write(web, es_path, page)
            items.append((slug, ha, hb, lead))
            if lang == "es":
                paths.append(es_path)
        title = T("Comparar consolas: PS5, Switch 2, Xbox Series y más | Ludoradar", "Compare consoles: PS5, Switch 2, Xbox Series and more | Ludoradar")
        desc = T("Consolas cara a cara: cuántas ha vendido cada una, desde cuándo y a qué ritmo, con la fuente oficial de cada cifra.",
                 "Consoles head to head: how many each has sold, since when and at what pace, with the official source of every figure.")
        ld = ld_page("CollectionPage", es_idx, base, title, desc, updated_iso, [("Ludoradar", ""), (T("Comparar", "Compare"), es_idx)])
        o = [head(title, desc, es_idx, base, ld)]
        o.append('  <main class="wrap game">\n' + crumbs(rel, (T("Comparar", "Compare"), None)))
        o.append(f'    <section class="game-hero">\n      <h1>{T("Comparar consolas", "Compare consoles")}</h1>\n'
                 f'      <p class="lede">{e(desc)}</p>\n    </section>\n')
        o.append(f'    <section class="card">\n      <header class="card-head"><div><h2>{T("Comparaciones", "Comparisons")}</h2></div></header>\n')
        for slug, ha, hb, lead in items:
            o.append(f'      <div class="qa"><h3><a href="{rel}{C}/{slug}/">{e(ha["name"])} vs {e(hb["name"])}</a></h3><p>{e(lead)}</p></div>\n')
        o.append("    </section>\n  </main>\n" + foot_html(es_idx))
        write(web, es_idx, "".join(o))
    i18n.set_lang("es")
    return ["comparar/"] + paths


# ================================================================ acerca de

ABOUT_Q = [
    (("¿Qué es Ludoradar?",
      "Ludoradar es un proyecto independiente, sin relación con Valve, Sony, Microsoft, Nintendo ni Epic Games. Pone lado a lado lo que "
      "cada plataforma publica sobre sus jugadores, ventas y rankings, siempre con la fuente y la fecha de cada cifra."),
     ("What is Ludoradar?",
      "Ludoradar is an independent project, unaffiliated with Valve, Sony, Microsoft, Nintendo or Epic Games. It puts side by side what "
      "each platform publishes about its players, sales and rankings, always with the source and date of every figure.")),
    (("¿De dónde salen los datos?",
      "De fuentes públicas oficiales: la API web de Steam y sus listas de más vendidos y más deseados; la tienda de Xbox; la promoción de "
      "juegos gratis de Epic Games Store; los reportes trimestrales de Nintendo y de Sony; el blog de PlayStation para los más descargados; "
      "y los comunicados de resultados de Microsoft. La lista completa, con enlaces, está en la sección Fuentes de la portada."),
     ("Where does the data come from?",
      "From official public sources: the Steam Web API and its top-seller and most-wishlisted lists; the Xbox Store; the Epic Games Store "
      "free games promotion; Nintendo's and Sony's quarterly reports; the PlayStation Blog for the most downloaded games; "
      "and Microsoft's earnings releases. The full list, with links, is in the Sources section of the home page.")),
    (("¿Cada cuánto se actualiza?",
      "Steam, Xbox y Epic se consultan de forma automática varias veces al día. Las cifras de Nintendo, Sony y Microsoft cambian cuando cada empresa "
      "publica su reporte trimestral y se capturan a mano. Si una fuente falla, la página muestra su último dato y un aviso de datos atrasados."),
     ("How often is it updated?",
      "Steam, Xbox and Epic are checked automatically several times a day. Nintendo, Sony and Microsoft figures change when each company "
      "publishes its quarterly report and are entered by hand. If a source fails, the page shows its last figure and a stale-data notice.")),
    (("¿Qué no hace Ludoradar?",
      "No inventa cifras de venta. Las tiendas solo publican el orden de sus listas, así que Ludoradar muestra posiciones, no unidades. "
      "La única excepción son las consolas Xbox Series X|S, que Microsoft no publica: se muestra el estimado de analistas, marcado como «Estimado»."),
     ("What doesn't Ludoradar do?",
      "It doesn't make up sales figures. Stores only publish the order of their lists, so Ludoradar shows positions, not units. "
      "The only exception is Xbox Series X|S consoles, which Microsoft doesn't publish: the analyst estimate is shown, marked “Estimate”.")),
    (("¿Cómo se calcula el historial de jugadores?",
      "Steam solo informa cuántos jugadores hay en este momento. Ludoradar guarda esa cifra varias veces al día para los 100 juegos más jugados y "
      "con eso arma las gráficas, los picos y los resúmenes semanales. El historial empieza el día en que Ludoradar comenzó a registrar."),
     ("How is the player history calculated?",
      "Steam only reports how many players there are right now. Ludoradar saves that figure several times a day for the 100 most played games and "
      "builds the charts, peaks and weekly summaries from it. The history starts on the day Ludoradar began tracking.")),
    (("¿Puedo usar los datos?",
      "Sí. Los datos de Ludoradar están en archivos JSON públicos dentro del sitio (carpeta data) y el código es abierto en GitHub. "
      "Si los usas, cita a Ludoradar y a la fuente original de cada cifra."),
     ("Can I use the data?",
      "Yes. Ludoradar's data is in public JSON files on the site (the data folder) and the code is open source on GitHub. "
      "If you use it, credit Ludoradar and the original source of each figure.")),
    (("¿Cómo reporto un error?",
      "Abre un reporte en GitHub en github.com/RicardoAraoz/GamePulse/issues con el dato, la página y la fuente correcta."),
     ("How do I report an error?",
      "Open an issue on GitHub at github.com/RicardoAraoz/GamePulse/issues with the figure, the page and the correct source.")),
]


def write_about(web, base, updated_iso):
    for lang in ("es", "en"):
        i18n.set_lang(lang)
        es_path = "acerca/"
        root, rel = i18n.rels(es_path)
        title = T("Acerca de Ludoradar y cómo obtenemos los datos | Ludoradar", "About Ludoradar and how we get the data | Ludoradar")
        desc = T("Quién hace Ludoradar, de dónde salen sus datos de Steam, PlayStation, Xbox, Nintendo y Epic, y cada cuánto se actualizan.",
                 "Who makes Ludoradar, where its Steam, PlayStation, Xbox, Nintendo and Epic data comes from, and how often it's updated.")
        ld = ld_page("AboutPage", es_path, base, title, desc, updated_iso, [("Ludoradar", ""), (T("Acerca de", "About"), es_path)],
                     about={"@type": "Organization", "@id": f"{base}#org", "name": "Ludoradar", "url": base,
                            "sameAs": ["https://github.com/RicardoAraoz/GamePulse"]})
        o = [head(title, desc, es_path, base, ld)]
        o.append('  <main class="wrap game">\n' + crumbs(rel, (T("Acerca de", "About"), None)))
        o.append(f'    <section class="game-hero">\n      <h1>{T("Acerca de Ludoradar", "About Ludoradar")}</h1>\n'
                 f'      <p class="lede">{T("Un sitio para ver, en un solo lugar y con datos oficiales, qué se juega y qué se vende en cada plataforma.", "A site to see, in one place and with official data, what people play and buy on each platform.")}</p>\n    </section>\n')
        o.append(f'    <section class="card">\n      <header class="card-head"><div><h2>{T("Cómo funciona", "How it works")}</h2></div></header>\n')
        for es_qa, en_qa in ABOUT_Q:
            qq, a = T(es_qa, en_qa)
            o.append(f"      <div class=\"qa\"><h3>{e(qq)}</h3><p>{e(a)}</p></div>\n")
        o.append(f'      <footer class="card-foot"><span>{T("Código y datos", "Code and data")}: <a href="https://github.com/RicardoAraoz/GamePulse" target="_blank" rel="noopener">GitHub</a> · '
                 f'{T("Fuentes detalladas", "Detailed sources")}: <a href="{rel}#fuentes">{T("Fuentes", "Sources")}</a>. '
                 f'{T("Actualizado el", "Updated")} <time datetime="{updated_iso}">{fdate(updated_iso)}</time>.</span></footer>\n')
        o.append(f'    </section>\n    <section class="card">\n      <header class="card-head"><div><h2>{T("Fuentes oficiales", "Official sources")}</h2>'
                 f'<p class="sub">{T("Cada cifra del sitio sale de una de estas fuentes.", "Every figure on the site comes from one of these sources.")}</p></div></header>\n      <ul class="related">\n'
                 + "".join(f'        <li><a href="{u}" target="_blank" rel="noopener">{e(T(es, en))}</a></li>\n' for es, en, u in SOURCES)
                 + "      </ul>\n")
        o.append("    </section>\n  </main>\n" + foot_html(es_path))
        write(web, es_path, "".join(o))
    i18n.set_lang("es")
    return ["acerca/"]


# ================================================================ aviso legal

LEGAL = [
    (("Quién publica este sitio", "Who publishes this site"),
     [("Ludoradar es un proyecto independiente que reúne datos públicos sobre videojuegos. No está afiliado con Valve, Sony, Microsoft, Nintendo, Epic Games, Apple, Google, Twitch ni Wikimedia, ni recibe pago de ellos.",
       "Ludoradar is an independent project that gathers public data about video games. It is not affiliated with, or paid by, Valve, Sony, Microsoft, Nintendo, Epic Games, Apple, Google, Twitch or Wikimedia.")]),
    (("Derechos de autor", "Copyright"),
     [("El diseño del sitio, sus textos, gráficas, compilaciones, tablas, código y la marca Ludoradar son propiedad de Ludoradar, con todos los derechos reservados. No se permite copiar, reproducir, republicar ni distribuir el sitio o partes sustanciales de él, ni crear sitios derivados, sin autorización previa por escrito.",
       "The site's design, text, charts, compilations, tables, code and the Ludoradar brand belong to Ludoradar, with all rights reserved. Copying, reproducing, republishing or distributing the site or substantial parts of it, or building derivative sites, is not allowed without prior written permission."),
      ("Puedes citar cifras o enlazar páginas concretas siempre que menciones a Ludoradar y enlaces la página de origen.",
       "You may quote figures or link to specific pages as long as you credit Ludoradar and link to the source page."),
      ("Los datos (jugadores, ventas, posiciones, precios) pertenecen a las fuentes que los publican, enlazadas en cada sección. Los nombres de juegos, consolas y empresas son marcas de sus respectivos dueños y se usan solo para identificarlos.",
       "The data (players, sales, rankings, prices) belongs to the sources that publish it, linked in each section. Names of games, consoles and companies are trademarks of their respective owners and are used only to identify them.")]),
    (("Uso del sitio", "Use of the site"),
     [("No se permite usar el sitio para atacarlo, sobrecargarlo, descargarlo de forma masiva y automatizada, ni para hacerse pasar por Ludoradar.",
       "You may not use the site to attack it, overload it, download it in bulk by automated means, or impersonate Ludoradar.")]),
    (("Exactitud de los datos", "Accuracy of the data"),
     [("Los datos se toman de fuentes oficiales y se actualizan de forma automática, pero pueden tener retrasos o errores de la fuente. Se ofrecen como información general, sin garantía, y no son asesoría de inversión ni de compra. Los sitios externos enlazados son responsabilidad de sus dueños.",
       "The data is taken from official sources and updated automatically, but it may be delayed or contain errors from the source. It is offered as general information, without warranty, and is not investment or purchasing advice. Linked external sites are the responsibility of their owners.")]),
    (("Privacidad", "Privacy"),
     [("Ludoradar no pide ni guarda datos personales: no hay registro, formularios ni cookies.",
       "Ludoradar does not ask for or store personal data: there are no accounts, forms or cookies."),
      ("Para saber cuántas visitas recibe, el sitio usa GoatCounter, un contador que no usa cookies, no guarda tu dirección IP y solo da totales (páginas vistas, país, tipo de navegador y sitio de procedencia).",
       "To know how many visits it gets, the site uses GoatCounter, a counter that uses no cookies, does not store your IP address and only reports totals (page views, country, browser type and referring site)."),
      ("Si eliges tema claro u oscuro, esa preferencia se guarda solo en tu navegador.",
       "If you choose a light or dark theme, that preference is stored only in your browser.")]),
    (("Ley aplicable", "Governing law"),
     [("Este aviso se rige por las leyes de los Estados Unidos Mexicanos, incluida la Ley Federal del Derecho de Autor, sin perjuicio de los derechos que la ley te reconozca como usuario.",
       "This notice is governed by the laws of Mexico, including the Federal Copyright Law, without prejudice to the rights the law grants you as a user.")]),
]


def write_legal(web, base, updated_iso):
    for lang in ("es", "en"):
        i18n.set_lang(lang)
        es_path = "legal/"
        root, rel = i18n.rels(es_path)
        title = T("Aviso legal, derechos de autor y privacidad | Ludoradar", "Legal notice, copyright and privacy | Ludoradar")
        desc = T("Quién publica Ludoradar, qué se puede y no se puede hacer con su contenido y qué datos recoge (ninguno personal).",
                 "Who publishes Ludoradar, what you can and can't do with its content, and what data it collects (no personal data).")
        ld = ld_page("WebPage", es_path, base, title, desc, updated_iso, [("Ludoradar", ""), (T("Aviso legal", "Legal notice"), es_path)])
        o = [head(title, desc, es_path, base, ld)]
        o.append('  <main class="wrap game">\n' + crumbs(rel, (T("Aviso legal", "Legal notice"), None)))
        o.append(f'    <section class="game-hero">\n      <h1>{T("Aviso legal y privacidad", "Legal notice and privacy")}</h1>\n'
                 f'      <p class="lede">{T("Derechos de autor, condiciones de uso y privacidad de Ludoradar.", "Ludoradar copyright, terms of use and privacy.")}</p>\n    </section>\n')
        o.append('    <section class="card">\n')
        for (h_es, h_en), paras in LEGAL:
            o.append(f"      <div class=\"qa\"><h3>{e(T(h_es, h_en))}</h3>" + "".join(f"<p>{e(T(a, b))}</p>" for a, b in paras) + "</div>\n")
        o.append(f'      <footer class="card-foot"><span>{T("Última actualización", "Last updated")}: <time datetime="2026-12-04">{fdate("2026-12-04")}</time>.</span></footer>\n')
        o.append("    </section>\n  </main>\n" + foot_html(es_path))
        write(web, es_path, "".join(o))
    i18n.set_lang("es")
    return ["legal/"]


# ================================================================ fortnite

GENRE_ES = {"survival": "Supervivencia", "strategy": "Estrategia", "sports-racing": "Deportes y carreras",
            "simulation-tycoon": "Simulación y magnate", "shooter": "Disparos", "roleplaying-social": "Rol y social",
            "roguelike": "Roguelike", "party-mini-games": "Fiesta y minijuegos", "music-rhythm": "Música y ritmo",
            "horror": "Terror", "deathrun-platformer": "Deathrun y plataformas", "battle-royale": "Battle royale",
            "adventure-rpg": "Aventura y RPG"}


def ts_txt(ts):
    """«4 de diciembre de 2026, 20:00 UTC»."""
    d = datetime.fromtimestamp(ts, UTC)
    return f"{fdate(d.date().isoformat())}, {d:%H:%M} UTC"


def write_fortnite(web, base, f, updated_iso):
    if not f or not f.get("history"):
        return []
    es_path = "fortnite/"
    num = lambda v: f"{v:,}"
    for lang in ("es", "en"):
        i18n.set_lang(lang)
        root, rel = i18n.rels(es_path)
        title = T("Jugadores de Fortnite hoy: cuántos juegan ahora, pico y récord | Ludoradar",
                  "Fortnite player count today: players now, peak and record | Ludoradar")
        since = fdate(datetime.fromtimestamp(f["history_since"], UTC).date().isoformat())
        ans = T(f"Fortnite tuvo {num(f['in_match'])} jugadores en partida y {num(f['in_client'])} con el juego abierto en la hora de "
                f"{ts_txt(f['updated'])}, según Epic. En las últimas 24 horas llegó a {num(f['peak_24h'])} en partida; el máximo que "
                f"Ludoradar ha registrado es {num(f['record'])} ({ts_txt(f['record_ts'])}), con datos desde el {since}.",
                f"Fortnite had {num(f['in_match'])} players in a match and {num(f['in_client'])} in the game in the hour of "
                f"{ts_txt(f['updated'])}, according to Epic. In the last 24 hours it reached {num(f['peak_24h'])} in a match; the highest "
                f"Ludoradar has recorded is {num(f['record'])} ({ts_txt(f['record_ts'])}), with data since {since}.")
        desc = cut(T(f"¿Cuántas personas juegan Fortnite? {num(f['in_match'])} en partida ahora, pico de 24 h y récord, con datos oficiales de Epic cada hora.",
                     f"How many people play Fortnite? {num(f['in_match'])} in a match now, 24-hour peak and record, with official Epic data every hour."))
        ld = ld_page("WebPage", es_path, base, title, desc, updated_iso, [("Ludoradar", ""), ("Fortnite", es_path)],
                     about={"@type": "VideoGame", "name": "Fortnite", "publisher": {"@type": "Organization", "name": "Epic Games"}})
        extra = f'  <script src="{root}vendor/echarts-5.5.1.min.js" defer></script>\n'
        o = [head(title, desc, es_path, base, ld, extra=extra)]
        o.append('  <main class="wrap game">\n' + crumbs(rel, ("Fortnite", None)))
        o.append(f'    <section class="game-hero">\n      <h1>{T("Jugadores de Fortnite hoy", "Fortnite player count today")}</h1>\n'
                 f'      <p class="lede">{e(ans)}</p>\n'
                 f'      <p class="game-links"><a href="https://www.fortnite.com/" target="_blank" rel="noopener">fortnite.com</a></p>\n    </section>\n')
        tiles = [(num(f["in_match"]), T("En partida", "In a match"), T("Máximo de la última hora", "Peak of the latest hour")),
                 (num(f["in_client"]), T("Con el juego abierto", "In the game"), T("Incluye a quienes están en el menú", "Includes people in the menus")),
                 (num(f["peak_24h"]), T("Pico de las últimas 24 h", "Peak in the last 24 h"), T("En partida", "In a match")),
                 (num(f["record"]), T("Máximo registrado", "Highest recorded"), ts_txt(f["record_ts"]))]
        o.append('    <div class="kpis game-kpis">\n')
        for val, metric, note in tiles:
            o.append(f'      <div class="kpi" data-brand="epic"><div class="kpi-platform">Fortnite</div><div class="kpi-value">{e(val)}</div>'
                     f'<div class="kpi-metric">{e(metric)}</div><div class="kpi-note">{e(note)}</div></div>\n')
        o.append("    </div>\n")
        pts = [[r[0], r[1]] for r in f["history"]]
        o.append(f'    <section class="card">\n      <header class="card-head"><div><h2>{T("Jugadores de Fortnite por hora", "Fortnite players per hour")}</h2>'
                 f'<p class="sub">{T(f"Máximo de jugadores en partida en cada hora, desde el {since}.", f"Peak players in a match each hour, since {since}.")}</p></div>'
                 f'<span class="badge badge-real">{T("Oficial", "Official")} · Epic</span></header>\n'
                 f'      <div class="chart" id="gameChart" data-brand="epic" role="img" aria-label="{T("Línea con los jugadores de Fortnite por hora", "Line with Fortnite players per hour")}"></div>\n'
                 f'      <script type="application/json" id="gameSeries">{json.dumps(pts)}</script>\n'
                 f'      <footer class="card-foot"><span>{T("Epic guarda solo 7 días; Ludoradar conserva cada hora para armar un historial más largo.", "Epic keeps only 7 days; Ludoradar saves every hour to build a longer history.")}</span></footer>\n'
                 "    </section>\n")
        if f.get("genres"):
            when = ts_txt(f["genres_at"])
            o.append(f'    <section class="card">\n      <header class="card-head"><div><h2>{T("Islas más jugadas por género", "Most played islands by genre")}</h2>'
                     f'<p class="sub">{T(f"Las islas de creadores mejor clasificadas por Epic en cada género, con sus jugadores en la última hora ({when}).", f"The creator islands Epic ranks highest in each genre, with their players in the latest hour ({when}).")}</p></div></header>\n'
                     f'      <div class="table-plain"><table><thead><tr><th>{T("Género", "Genre")}</th><th class="num">{T("Puesto", "Rank")}</th><th>{T("Isla", "Island")}</th>'
                     f'<th>{T("Creador", "Creator")}</th><th class="num">{T("Jugadores", "Players")}</th></tr></thead><tbody>\n')
            for g in f["genres"]:
                gname = T(GENRE_ES.get(g["slug"], g["name"]), g["name"])
                for i in g["islands"]:
                    o.append(f'        <tr><td>{e(gname)}</td><td class="num">{i["rank"]}</td>'
                             f'<td><a href="https://www.fortnite.com/@{e(i["creator"] or "")}/{e(i["code"])}" target="_blank" rel="noopener nofollow">{e(i["title"])}</a></td>'
                             f'<td>{e(i["creator"] or "—")}</td><td class="num">{num(i["ccu"]) if i.get("ccu") is not None else "—"}</td></tr>\n')
            o.append("      </tbody></table></div>\n")
            o.append(f'      <footer class="card-foot"><span>{T("Epic ordena cada género con su propio criterio; el puesto no siempre coincide con quién tiene más jugadores. Los modos de Epic (Battle Royale, LEGO, Festival…) no están en esta API.", "Epic orders each genre by its own criteria; the rank doesn't always match who has the most players. Epic's own modes (Battle Royale, LEGO, Festival…) aren't in this API.")}</span></footer>\n')
            o.append("    </section>\n")
        qa = [(T("¿Cuántas personas juegan Fortnite ahora?", "How many people are playing Fortnite right now?"), ans),
              (T("¿Qué diferencia hay entre «en partida» y «con el juego abierto»?", "What's the difference between “in a match” and “in the game”?"),
               T("«En partida» cuenta a quienes están jugando una partida o isla; «con el juego abierto» suma también a quienes están en el menú o el lobby. Epic publica el máximo de cada hora para las dos cifras.",
                 "“In a match” counts people playing a match or island; “in the game” also includes people in the menus or lobby. Epic publishes the hourly peak for both.")),
              (T("¿Se puede comparar con los jugadores de Steam?", "Can it be compared with Steam players?"),
               T("Solo de forma aproximada. Steam publica los jugadores de cada juego en el momento de la consulta; Epic publica el máximo de cada hora de todo Fortnite. Fortnite no está en Steam.",
                 "Only roughly. Steam publishes each game's players at the moment of the query; Epic publishes the hourly peak for all of Fortnite. Fortnite isn't on Steam.")),
              (T("¿De dónde salen los datos?", "Where does the data come from?"),
               T("De la Fortnite Data API, una API pública y oficial de Epic Games. Ludoradar la consulta varias veces al día.",
                 "From the Fortnite Data API, an official public Epic Games API. Ludoradar checks it several times a day."))]
        o.append(f'    <section class="card">\n      <header class="card-head"><div><h2>{T("Preguntas frecuentes", "FAQ")}</h2></div></header>\n')
        for q, a in qa:
            o.append(f'      <div class="qa"><h3>{e(q)}</h3><p>{e(a)}</p></div>\n')
        o.append(f'      <footer class="card-foot"><span>{T("Fuente", "Source")}: <a href="{f["source"]}" target="_blank" rel="noopener">Fortnite Data API (Epic Games)</a>. '
                 f'{T("Actualizado el", "Updated")} <time datetime="{updated_iso}">{fdate(updated_iso)}</time>.</span></footer>\n    </section>\n')
        o.append("  </main>\n" + foot_html(es_path))
        write(web, es_path, "".join(o))
    i18n.set_lang("es")
    return [es_path]


def write_pages(web, base, load, root, analytics=""):
    """Escribe semanas, comparaciones y «Acerca de» en los dos idiomas. Devuelve las rutas en español
    (cada una existe también en inglés: i18n.to_lang). La analítica la pone games.head_html (games.ANALYTICS)."""
    now = datetime.now(UTC)
    updated_iso = now.date().isoformat()
    try:
        slugs = json.loads((web / "data" / "games.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        slugs = {}
    paths = write_weeks(web, base, root / "data" / "telemetria.db", load("stores.json"), slugs, root / "data" / "estado", now)
    paths += write_compare(web, base, load("platforms.json"), updated_iso)
    paths += write_fortnite(web, base, load("fortnite.json"), updated_iso)
    paths += write_about(web, base, updated_iso)
    paths += write_legal(web, base, updated_iso)
    return paths

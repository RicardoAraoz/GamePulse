/* GamePulse — gráficas con ECharts.
   Lee data/steam.json (lo genera collector/collect.py) y data/nintendo.json. */
(() => {
  "use strict";

  const NF = new Intl.NumberFormat("es-MX");
  const NC = new Intl.NumberFormat("es-MX", { notation: "compact", maximumFractionDigits: 1 });
  const N2 = new Intl.NumberFormat("es-MX", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const DT = new Intl.DateTimeFormat("es-MX", { dateStyle: "medium", timeStyle: "short" });
  const D = new Intl.DateTimeFormat("es-MX", { dateStyle: "long" });
  const DU = new Intl.DateTimeFormat("es-MX", { dateStyle: "long", timeZone: "UTC" });
  const corte = () => DU.format(new Date(state.steam.rollup_date * 1000));
  const MAX_SERIES = 5;

  const state = {
    steam: null,
    nin: null,
    nowMetric: "current",
    nowCount: 20,
    histRange: 0,
    histSel: [],        // appids en orden de selección
    histSlot: new Map(), // appid -> índice de color (fijo por juego)
    ninPlatform: "all",
    plat: null,
    xbox: null,
    hwScope: "current",
    popCount: 10,
    psRegion: "us",
  };
  const charts = {};

  // ---------- utilidades ----------
  const $ = (sel, root = document) => root.querySelector(sel);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function css() {
    const s = getComputedStyle(document.documentElement);
    const v = (n) => s.getPropertyValue(n).trim();
    return {
      surface: v("--surface"), ink: v("--ink"), ink2: v("--ink-2"), ink3: v("--ink-3"),
      grid: v("--grid"), axis: v("--axis"), border: v("--hairline"), font: v("--font"),
      series: [1, 2, 3, 4, 5, 6, 7, 8].map((i) => v(`--series-${i}`)),
      pos: v("--div-pos"), neg: v("--div-neg"), good: v("--good-text"), bad: v("--bad-text"),
      brand: { Nintendo: v("--brand-nintendo"), Sony: v("--brand-sony"), Microsoft: v("--brand-xbox"),
        nintendo: v("--brand-nintendo"), sony: v("--brand-sony"), xbox: v("--brand-xbox"), steam: v("--brand-steam") },
      nin: { "3ds": v("--nin-1"), wiiu: v("--nin-2"), switch: v("--nin-3"), switch2: v("--nin-4") },
    };
  }

  function timeAgo(ts) {
    const m = Math.round((Date.now() / 1000 - ts) / 60);
    if (m < 1) return "hace un momento";
    if (m < 60) return `hace ${m} min`;
    const h = Math.round(m / 60);
    if (h < 48) return `hace ${h} h`;
    return `hace ${Math.round(h / 24)} días`;
  }

  function chart(id) {
    if (!charts[id]) {
      const el = document.getElementById(id);
      el.innerHTML = "";
      charts[id] = echarts.init(el, null, { renderer: "svg" });
    }
    return charts[id];
  }
  function emptyState(id, title, body) {
    if (charts[id]) { charts[id].dispose(); delete charts[id]; }
    document.getElementById(id).innerHTML = `<div class="empty"><div><strong>${esc(title)}</strong>${esc(body)}</div></div>`;
  }

  function baseTooltip(c) {
    return {
      backgroundColor: c.surface,
      borderColor: c.border,
      borderWidth: 1,
      padding: [10, 12],
      textStyle: { color: c.ink, fontFamily: c.font, fontSize: 13 },
      extraCssText: "border-radius:10px;box-shadow:0 8px 24px -8px rgba(0,0,0,.25);",
      confine: true,
    };
  }
  const tipRow = (color, label, value) =>
    `<div style="display:flex;gap:14px;justify-content:space-between;align-items:center;line-height:1.7">` +
    `<span style="display:inline-flex;align-items:center;gap:7px">${color ? `<i style="width:9px;height:9px;border-radius:3px;background:${color};display:inline-block"></i>` : ""}${esc(label)}</span>` +
    `<b style="font-variant-numeric:tabular-nums">${esc(value)}</b></div>`;

  function catAxis(c, data, width = 190) {
    return {
      type: "category", data, inverse: true,
      axisTick: { show: false }, axisLine: { show: false },
      axisLabel: { color: c.ink, fontFamily: c.font, fontSize: 12.5, width, overflow: "truncate", margin: 12 },
    };
  }
  function valAxis(c, fmt) {
    return {
      type: "value", splitNumber: narrow() ? 3 : 5,
      axisLabel: { color: c.ink3, fontFamily: c.font, fontSize: 11.5, formatter: fmt, hideOverlap: true },
      splitLine: { lineStyle: { color: c.grid } },
      axisLine: { show: false }, axisTick: { show: false },
    };
  }
  const narrow = () => window.innerWidth < 640;

  // ---------- KPIs por plataforma ----------
  const MONTHS = ["enero","febrero","marzo","abril","mayo","junio","julio","agosto","septiembre","octubre","noviembre","diciembre"];
  const ym = (s) => { const [y, m] = s.split("-").map(Number); return `${MONTHS[m - 1]} ${y}`; };
  const dLong = (iso) => D.format(new Date(iso + "T12:00:00"));
  const NC1 = new Intl.NumberFormat("es-MX", { maximumFractionDigits: 1 });

  function renderKpis() {
    const box = $("#kpis");
    const s = state.steam, pl = state.plat;
    const BR = { Steam: "steam", PlayStation: "playstation", Nintendo: "nintendo", Xbox: "xbox" };
    const tile = (platform, value, metric, note, empty) =>
      `<div class="kpi${empty ? " kpi-empty" : ""}" data-brand="${BR[platform] || ""}"><div class="kpi-platform">${platform}</div>` +
      `<div class="kpi-value">${value}</div><div class="kpi-metric">${metric}</div><div class="kpi-note">${note}</div></div>`;
    const on = s && s.online && s.online.current ? s.online : null;
    const steam = on
      ? tile("Steam", `${NC1.format(on.current / 1e6)} M`, "Conectados ahora",
          `Pico de ${NC1.format(on.peak_72h / 1e6)} M en 72 h · dato de ${timeAgo(on.current_ms / 1000)}`)
      : tile("Steam", "—", "Conectados ahora", "Corre el recolector para ver este dato", true);
    let psn = tile("PlayStation", "—", "Usuarios activos al mes", "Cargando…", true);
    let nin = tile("Nintendo", "—", "Consolas Switch vendidas", "Cargando…", true);
    let xbox = tile("Xbox", "—", "Ingresos de contenido y servicios", "Cargando…", true);
    if (pl) {
      const u = pl.users.find((x) => x.id === "psn");
      psn = tile("PlayStation", `${NC1.format(u.value)} M`, u.metric, `${ym(u.as_of)} · ${esc(u.note)}`);
      const sw = pl.hardware.find((h) => h.id === "switch"), sw2 = pl.hardware.find((h) => h.id === "switch2");
      nin = tile("Nintendo", `${N2.format(sw.units)} M`, "Consolas Switch vendidas",
        `Más ${N2.format(sw2.units)} M de Switch 2 · al ${dLong(sw.as_of)}`);
      const xr = pl.xbox.content_services_yoy.rows.at(-1);
      xbox = tile("Xbox", `${xr.pct > 0 ? "+" : xr.pct < 0 ? "−" : ""}${Math.abs(xr.pct)}%`, "Ingresos de contenido y servicios",
        `${quarterMonths(xr.end)} vs. año anterior · consolas: ≈ ${NC1.format(pl.hardware.find((h) => h.id === "xsx").units)} M (estimado)`);
    }
    box.innerHTML = steam + psn + nin + xbox;
  }

  // ---------- A. Consolas vendidas ----------
    function hwRows() {
    return state.plat.hardware.filter((h) => state.hwScope === "all" || h.current).sort((a, b) => b.units - a.units);
  }
  const hwLabel = (h) => h.label || `${N2.format(h.units)} M`;
  function renderHw() {
    const c = css();
    const rows = hwRows();
    const companies = [...new Set(rows.map((h) => h.company))];
    $("#hwFoot").innerHTML = state.plat.hardware_notes.map(esc).join(" ") +
      ` Fuentes: <a href="${state.plat.sources.nintendo_hw}" target="_blank" rel="noopener">Nintendo IR</a> y <a href="${state.plat.sources.sony_hw}" target="_blank" rel="noopener">Sony Interactive</a>.` +
      ((state.plat.hardware.find((h) => h.estimate) || {}).estimate_sources || []).map((e, i) =>
        `${i ? " y" : " Estimado de Xbox:"} <a href="${e.url}" target="_blank" rel="noopener">${esc(e.who)}</a> (${esc(e.value)})`).join("") + ".";
    const ch = chart("chartHw");
    document.getElementById("chartHw").style.height = `${rows.length * 44 + 90}px`;
    ch.resize();
    ch.setOption({
      animationDuration: 500,
      legend: { top: 0, left: 0, icon: "roundRect", itemWidth: 10, itemHeight: 10, itemGap: 16, selectedMode: false,
        textStyle: { color: c.ink2, fontFamily: c.font, fontSize: 12.5 } },
      grid: { left: 8, right: 84, top: 40, bottom: 28, containLabel: true },
      tooltip: { ...baseTooltip(c), trigger: "item", formatter: (p) => {
        const h = rows[p.dataIndex];
        return `<div style="font-weight:700;margin-bottom:4px">${esc(h.name)}</div>` +
          tipRow(c.brand[h.company], h.company, hwLabel(h)) +
          tipRow(null, "Dato al", dLong(h.as_of)) +
          (h.current ? "" : `<div style="color:${c.ink2};margin-top:4px">Ya no se fabrica.</div>`) +
          (h.estimate ? `<div style="margin-top:6px;font-weight:700">Estimado, no oficial</div>` +
            h.estimate_sources.map((e) => `<div style="color:${c.ink2}">${esc(e.who)}: ${esc(e.value)}</div>`).join("") : "");
      } },
      xAxis: { ...valAxis(c, (v) => `${v} M`), axisLabel: { ...valAxis(c, (v) => `${v} M`).axisLabel, show: !narrow() } },
      yAxis: catAxis(c, rows.map((h) => h.name), narrow() ? 120 : 170),
      series: companies.map((co) => ({
        type: "bar", name: co, stack: "hw", barWidth: "58%",
        itemStyle: { color: c.brand[co], borderRadius: [0, 4, 4, 0] },
        data: rows.map((h) => (h.company !== co ? null : h.estimate
          ? { value: h.units, itemStyle: { color: c.brand[co], opacity: 0.4, borderColor: c.brand[co], borderWidth: 1.5, borderType: "dashed" }, label: { opacity: 1 } }
          : h.units)),
        label: { show: true, position: "right", color: c.ink2, fontFamily: c.font, fontSize: 12,
          formatter: (p) => (p.value == null ? "" : hwLabel(rows[p.dataIndex])) },
      })),
    }, true);
  }

  // ---------- B. PS5 por trimestre ----------
  function ps5qRows() {
    const out = [];
    state.plat.ps5_quarterly.rows.forEach(([fy, qs]) => qs.forEach((v, i) => { if (v != null) out.push({ fy, q: i + 1, v }); }));
    return out;
  }
  function renderPs5q() {
    const c = css();
    const rows = ps5qRows();
    const ch = chart("chartPs5q");
    ch.setOption({
      animationDuration: 500,
      grid: { left: 8, right: 8, top: 24, bottom: 8, containLabel: true },
      tooltip: { ...baseTooltip(c), trigger: "item", formatter: (p) => {
        const r = rows[p.dataIndex];
        const months = ["abr–jun", "jul–sep", "oct–dic", "ene–mar"][r.q - 1];
        return `<div style="font-weight:700;margin-bottom:4px">Año fiscal ${r.fy.slice(2)} · T${r.q} (${months})</div>` + tipRow(c.brand.sony, "PS5 enviadas", `${NC1.format(r.v)} M`);
      } },
      xAxis: { type: "category", data: rows.map((r) => (r.q === 1 || (r.fy === "FY2020" && r.q === 3) ? (narrow() ? `'${r.fy.slice(4)}` : r.fy.replace("FY", "AF ")) : "")),
        axisTick: { show: false }, axisLine: { lineStyle: { color: c.axis } },
        axisLabel: { color: c.ink3, fontFamily: c.font, fontSize: 11.5, interval: 0 } },
      yAxis: valAxis(c, (v) => `${v} M`),
      series: [{ type: "bar", barWidth: "64%", data: rows.map((r) => ({ value: r.v, itemStyle: { color: c.brand.sony, borderRadius: [4, 4, 0, 0], opacity: r.q === 3 ? 1 : 0.55 } })),
        label: { show: !narrow(), position: "top", color: c.ink2, fontFamily: c.font, fontSize: 11, formatter: (p) => (rows[p.dataIndex].q === 3 ? NC1.format(p.value) : "") } }],
    }, true);
  }

  // ---------- B2. Xbox: ingresos ----------
  function quarterMonths(end) {
    const [y, m] = end.split("-").map(Number);
    const ini = MONTHS[(m + 9) % 12].slice(0, 3), fin = MONTHS[m - 1].slice(0, 3);
    return `${ini}–${fin} ${y}`;
  }
  const pctTxt = (v) => (v > 0 ? `+${v}%` : v < 0 ? `−${Math.abs(v)}%` : "0%");
  function renderXbox() {
    const c = css();
    const x = state.plat.xbox, rows = x.content_services_yoy.rows, rl = x.revenue_latest;
    $("#xboxFoot").innerHTML = `Fuente: comunicados de resultados de Microsoft ante la SEC (<a href="${rows.at(-1).source}" target="_blank" rel="noopener">último</a>). ` +
      `En ${quarterMonths(rl.end)} los ingresos totales de Xbox fueron ${NF.format(rl.usd_millions)} millones de dólares (${NF.format(rl.prev_usd_millions)} un año antes). ` +
      "Los dos primeros trimestres suben por la compra de Activision Blizzard.";
    const est = x.estimates, xs = state.plat.hardware.find((h) => h.id === "xsx");
    const link = (u, t) => `<a href="${u}" target="_blank" rel="noopener">${esc(t)}</a>`;
    $("#xboxEst").innerHTML =
      `<div class="est"><div class="est-k">Consolas Series X|S vendidas</div><div class="est-v">≈ ${NC1.format(xs.units)} M</div>` +
        `<div class="est-n">${xs.estimate_sources.map((e) => `${link(e.url, e.who)}: ${esc(e.value)}`).join(" · ")}</div></div>` +
      `<div class="est"><div class="est-k">Suscriptores de Game Pass</div><div class="est-v">${est.game_pass.map((g) => esc(g.label)).join(" → ")}</div>` +
        `<div class="est-n">${est.game_pass.map((g) => `${link(g.url, g.kind === "official" ? "Oficial" : "Reportado")} (${ym(g.as_of)}): ${esc(g.who)}. ${esc(g.note)}`).join("<br>")}</div></div>` +
      `<div class="est"><div class="est-k">Usuarios activos</div><div class="est-v">Sin dato</div><div class="est-n">${esc(est.users.note)}</div></div>`;
    const ch = chart("chartXbox");
    ch.setOption({
      animationDuration: 500,
      grid: { left: 8, right: 8, top: 24, bottom: 8, containLabel: true },
      tooltip: { ...baseTooltip(c), trigger: "item", formatter: (p) => {
        const r = rows[p.dataIndex];
        return `<div style="font-weight:700;margin-bottom:4px">${quarterMonths(r.end)} <span style="color:${c.ink2};font-weight:400">(${r.quarter.replace("AF", "año fiscal ")})</span></div>` +
          tipRow(r.pct >= 0 ? c.brand.xbox : c.neg, "Vs. año anterior", pctTxt(r.pct)) +
          (r.pct_cc != null ? tipRow(null, "A tipo de cambio constante", pctTxt(r.pct_cc)) : "") +
          (r.note ? `<div style="color:${c.ink2};margin-top:4px">${esc(r.note)}</div>` : "");
      } },
      xAxis: { type: "category", data: rows.map((r) => quarterMonths(r.end)), axisTick: { show: false },
        axisLine: { show: false },
        axisLabel: { color: c.ink3, fontFamily: c.font, fontSize: 11, interval: 0, rotate: narrow() ? 45 : 0, hideOverlap: false,
          formatter: (v) => (narrow() ? v.split(" ").reverse().join(" ").replace(/^20/, "'") : v.replace(" ", "\n")) } },
      yAxis: { ...valAxis(c, (v) => `${v}%`), min: (v) => Math.floor((v.min * 1.6) / 10) * 10 },
      series: [{ type: "bar", barWidth: "56%",
        data: rows.map((r) => ({ value: r.pct, itemStyle: { color: r.pct >= 0 ? c.brand.xbox : c.neg, opacity: r.note ? 0.55 : 1,
          borderRadius: r.pct >= 0 ? [4, 4, 0, 0] : [0, 0, 4, 4] }, label: { position: r.pct >= 0 ? "top" : "bottom" } })),
        label: { show: !narrow(), color: c.ink2, fontFamily: c.font, fontSize: 11.5, formatter: (p) => pctTxt(p.value) },
        markLine: { silent: true, symbol: "none", label: { show: false }, lineStyle: { color: c.axis, type: "solid", width: 1 }, data: [{ yAxis: 0 }] } }],
    }, true);
  }

  // ---------- Más vendidos, lo que viene, Epic ----------
  const moveTag = (it) => it.last_week_rank == null ? '<span class="tag tag-soon">Nuevo</span>'
    : it.last_week_rank > it.rank ? `<span class="mv up">▲ ${it.last_week_rank - it.rank}</span>`
    : it.last_week_rank < it.rank ? `<span class="mv down">▼ ${it.rank - it.last_week_rank}</span>` : '<span class="mv">=</span>';
  function renderSellers() {
    const t = state.stores && state.stores.steam_top_sellers;
    if (!t) { $("#sellList").innerHTML = '<li><span></span><span class="nm">Corre el recolector para traer los más vendidos de Steam.</span><span></span></li>'; return; }
    const ini = new Date(t.week_start * 1000), fin = new Date((t.week_start + 6 * 86400) * 1000);
    const dm = new Intl.DateTimeFormat("es-MX", { day: "numeric", month: "short", timeZone: "UTC" });
    $("#sellSub").textContent = `Juegos que más dinero hicieron en Steam del ${dm.format(ini)} al ${dm.format(fin)} (EE.UU.), con su cambio frente a la semana anterior.`;
    $("#sellList").innerHTML = t.items.slice(0, 20).map((it) =>
      `<li><span class="pos">${it.rank}</span><span class="nm" title="${esc(it.name)}">${gl(it.name)}${it.free ? ' <span class="tag">Gratis</span>' : ""}</span>${moveTag(it)}</li>`).join("");
  }
  const relTag = (txt) => !txt || /to be announced|coming soon/i.test(txt) ? '<span class="tag">Sin fecha</span>' : `<span class="tag tag-soon">${esc(txt)}</span>`;
  function renderWish() {
    const xb = state.xbox, sw = state.stores && state.stores.steam_wishlist, N = 15;
    $("#wishSteamDate").textContent = sw ? `Captura de ${timeAgo(sw.fetched_at)}` : "";
    $("#wishSteam").innerHTML = sw ? sw.items.slice(0, N).map((it) =>
      `<li><span class="pos">${it.rank}</span><span class="nm" title="${esc(it.name)}">${gl(it.name)}</span>${relTag(it.release)}</li>`).join("")
      : '<li><span></span><span class="nm">Corre el recolector.</span><span></span></li>';
    if (xb && xb.most_wishlisted) {
      $("#wishXboxDate").textContent = `Captura de ${timeAgo(xb.generated_at)}`;
      $("#wishList").innerHTML = xb.most_wishlisted.items.slice(0, N).map((it) => {
        const tag = it.upcoming ? `<span class="tag tag-soon">${dLong(it.release_date)}</span>` : !it.release_date ? '<span class="tag">Sin fecha</span>' : "<span></span>";
        return `<li><span class="pos">${it.rank}</span><span class="nm" title="${esc(it.title)}">${gl(it.name)}</span>${tag}</li>`;
      }).join("");
    } else $("#wishList").innerHTML = '<li><span></span><span class="nm">Corre el recolector.</span><span></span></li>';
    if (sw && xb && xb.most_wishlisted) {
      const xm = new Map(xb.most_wishlisted.items.map((x) => [norm(x.name), x.rank]));
      const both = sw.items.filter((x) => xm.has(norm(x.name))).slice(0, 10);
      $("#wishOverlap").innerHTML = both.length ? `<span class="mark">◆</span> Deseados en las dos tiendas: ${both.map((x) => `<b>${esc(x.name)}</b> (Steam #${x.rank}, Xbox #${xm.get(norm(x.name))})`).join(", ")}.` : "";
    }
  }
  function renderEpic() {
    const e = state.stores && state.stores.epic_free;
    if (!e) { $("#epicFree").innerHTML = '<p class="sub">Corre el recolector para traer la promoción de Epic.</p>'; return; }
    const dm = new Intl.DateTimeFormat("es-MX", { day: "numeric", month: "long", hour: "numeric", minute: "2-digit" });
    const card = (label, list, when) => `<div class="epic"><div class="est-k">${label}</div>` +
      (list.length ? list.map((g) => `<div class="epic-name">${g.url ? `<a href="${g.url}" target="_blank" rel="noopener">${esc(g.name)}</a>` : esc(g.name)}</div><div class="est-n">${when(g)}</div>`).join("")
        : '<div class="est-n">Sin promoción anunciada.</div>') + "</div>";
    $("#epicFree").innerHTML = card("Gratis ahora", e.current, (g) => `Hasta el ${dm.format(new Date(g.end))}`) +
      card("La próxima semana", e.upcoming, (g) => `Del ${dm.format(new Date(g.start))} al ${dm.format(new Date(g.end))}`);
  }

  // ---------- Datos atrasados ----------
  // Fuentes automáticas: si la última captura es más vieja que esto, algo dejó de funcionar.
  const STALE_HOURS = 3;
  function renderStale() {
    const now = Date.now() / 1000, out = [];
    const chk = (name, ts, href) => { if (ts && now - ts > STALE_HOURS * 3600) out.push(`<a href="${href}">${name}</a> (${timeAgo(ts)})`); };
    if (state.steam) chk("Steam en vivo", state.steam.generated_at, "#online");
    if (state.xbox) chk("Tienda Xbox", state.xbox.generated_at, "#populares");
    const st = state.stores || {};
    if (st.steam_top_sellers) chk("Steam más vendidos", st.steam_top_sellers.fetched_at, "#vendidos");
    if (st.steam_wishlist) chk("Steam más deseados", st.steam_wishlist.fetched_at, "#deseados");
    if (st.epic_free) chk("Epic gratis", st.epic_free.fetched_at, "#epic");
    const el = $("#stale");
    el.hidden = !out.length;
    el.innerHTML = out.length ? `<b>Datos atrasados:</b> ${out.join(", ")}. El recolector no ha corrido o una tienda cambió su página.` : "";
  }

  // ---------- C. Lo más popular en cada plataforma ----------
  const SUFFIX = /\s+(x|enhanced|remastered|definitive edition|game of the year edition)$/;
  function norm(n) {
    return n.replace(/[™®©]/g, "").normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase()
      .replace(/[’`]/g, "'").replace(/[™®©]/g, "").replace(/^tom clancy's\s+/, "")
      .replace(/[^a-z0-9']+/g, " ").replace(/'/g, "").trim().replace(SUFFIX, "");
  }
  function boardData() {
    const n = state.popCount;
    const cols = [];
    if (state.steam) {
      const g = state.steam.games.filter((x) => x.current != null).sort((a, b) => b.current - a.current);
      cols.push({ key: "steam", platform: "Steam", metric: "Más jugados ahora", date: `Jugadores conectados · ${timeAgo(state.steam.generated_at)}`,
        items: g.slice(0, n).map((x) => ({ name: x.name, val: `${NC.format(x.current)}` })), all: g.slice(0, 30).map((x, i) => ({ name: x.name, pos: `#${i + 1}` })),
        src: '<a href="https://store.steampowered.com/charts/mostplayed" target="_blank" rel="noopener">Steam</a>' });
    }
    if (state.plat) {
      const ps = state.plat.ps_store, cat = ps.categories.find((x) => x.id === "ps5");
      const list = cat[state.psRegion];
      const short = { ps5: "PS5", ps4: "PS4", psvr2: "PS VR2", f2p: "gratuitos" };
      const allPs = ps.categories.flatMap((x) => x[state.psRegion].map((nm, i) => ({ name: nm, pos: `${short[x.id]} #${i + 1}` })));
      cols.push({ key: "ps", platform: "PlayStation Store · PS5", metric: `Más descargados · ${state.psRegion === "us" ? "EE.UU./Canadá" : "Europa"}`,
        date: `${ym(ps.month)[0].toUpperCase() + ym(ps.month).slice(1)} · sin cifras`,
        items: list.slice(0, n).map((x) => ({ name: x, val: "" })), all: allPs,
        src: `<a href="${ps.source}" target="_blank" rel="noopener">PlayStation Blog</a>` });
    }
    if (state.xbox && state.xbox.most_popular) {
      const xi = state.xbox.most_popular.items;
      cols.push({ key: "xbox", platform: "Tienda Xbox · Series X|S", metric: "Más populares ahora · EE.UU.", date: `Sin cifras · captura de ${timeAgo(state.xbox.generated_at)}`,
        items: xi.slice(0, n).map((x) => ({ name: x.name, val: "" })), all: xi.map((x) => ({ name: x.name, pos: `#${x.rank}` })),
        src: `<a href="${state.xbox.most_popular.url}" target="_blank" rel="noopener">xbox.com</a>` });
    }
    if (state.nin) {
      ["switch2", "switch"].forEach((id) => {
        const p = state.nin.platforms.find((x) => x.id === id);
        cols.push({ key: id, wide: true, platform: p.name, metric: "Más vendidos (acumulado)", date: `Millones · al ${dLong(p.as_of)}`,
          items: p.titles.slice(0, n).map((t) => ({ name: t.name, val: `${N2.format(t.units)} M` })), all: [],
          src: `<a href="${state.nin.source}" target="_blank" rel="noopener">Nintendo IR</a>` });
      });
    }
    return cols;
  }
  const STORE_KEYS = ["steam", "ps", "xbox"];
  const STORE_NAME = { steam: "Steam", ps: "PS Store", xbox: "Xbox" };
  function renderBoard() {
    const cols = boardData();
    const stores = cols.filter((c) => STORE_KEYS.includes(c.key));
    // juego -> { tienda: posición } usando las listas completas de cada tienda
    const seen = new Map();
    stores.forEach((c) => c.all.forEach(({ name: nm, pos }) => {
      const k = norm(nm);
      if (!seen.has(k)) seen.set(k, { name: nm, ranks: {} });
      const e = seen.get(k);
      if (!(c.key in e.ranks)) e.ranks[c.key] = pos;
      if (c.key === "steam") e.name = nm;
    }));
    const multi = [...seen.values()].filter((e) => Object.keys(e.ranks).length >= 2)
      .sort((a, b) => Object.keys(b.ranks).length - Object.keys(a.ranks).length);
    const hitKeys = new Set(multi.map((e) => norm(e.name)));
    $("#board").innerHTML = cols.map((c) => `
      <div class="col${c.wide ? " wide" : ""}" data-brand="${{ steam: "steam", ps: "playstation", xbox: "xbox", switch2: "nintendo", switch: "nintendo" }[c.key] || ""}">
        <div class="col-head"><div class="col-platform">${esc(c.platform)}</div>
          <div class="col-metric">${esc(c.metric)}</div><div class="col-date">${esc(c.date)}</div></div>
        <ol>${c.items.map((it, i) => `<li class="${STORE_KEYS.includes(c.key) && hitKeys.has(norm(it.name)) ? "hit" : ""}">
          <span class="pos">${i + 1}</span><span class="nm" title="${esc(it.name)}">${gl(it.name)}</span><span class="val">${esc(it.val)}</span></li>`).join("")}</ol>
        <div class="col-src">Fuente: ${c.src}</div>
      </div>`).join("");
    if (stores.length < 2) { $("#overlap").innerHTML = ""; return; }
    const desc = (e) => `<b>${esc(e.name)}</b> (${STORE_KEYS.filter((k) => k in e.ranks).map((k) => `${STORE_NAME[k]} ${e.ranks[k]}`).join(", ")})`;
    $("#overlap").innerHTML = multi.length
      ? `<span class="mark">◆</span> Arriba en más de una tienda a la vez (top 30 de Steam, todos los rankings de PS Store en ${state.psRegion === "us" ? "EE.UU./Canadá" : "Europa"} y los populares de Xbox): ${multi.slice(0, 12).map(desc).join(", ")}.`
      : "Ningún juego aparece arriba en más de una tienda.";
  }

  // ---------- Usuarios conectados a Steam ----------
  function renderOnline() {
    const on = state.steam && state.steam.online;
    if (!on || !on.history || on.history.length < 2) {
      emptyState("chartOnline", "Sin datos todavía", " Corre el recolector para traer la serie de Steam.");
      return;
    }
    const c = css();
    const first = on.history[0][0];
    $("#onlineSub").textContent = `Toda la plataforma, cada 30 minutos. Desde ${DT.format(new Date(first * 1000))} · pico reportado por Steam: ${NF.format(on.peak_72h)}`;
    const ch = chart("chartOnline");
    ch.setOption({
      animationDuration: 500,
      grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
      tooltip: { ...baseTooltip(c), trigger: "axis", axisPointer: { type: "line", lineStyle: { color: c.axis, width: 1 } },
        formatter: (ps) => `<div style="color:${c.ink2};margin-bottom:4px">${DT.format(new Date(ps[0].value[0]))}</div>` + tipRow(c.brand.steam, "Conectados", NF.format(ps[0].value[1])) },
      xAxis: { type: "time", axisLabel: { color: c.ink3, fontFamily: c.font, fontSize: 11.5, hideOverlap: true },
        axisLine: { lineStyle: { color: c.axis } }, axisTick: { show: false }, splitLine: { show: false } },
      yAxis: { ...valAxis(c, (v) => `${NC1.format(v / 1e6)} M`), scale: true },
      series: [{ type: "line", showSymbol: false, smooth: 0.2, lineStyle: { width: 2, color: c.brand.steam }, itemStyle: { color: c.brand.steam, borderColor: c.surface, borderWidth: 2 },
        areaStyle: { color: c.brand.steam, opacity: 0.08 },
        data: on.history.map(([t, v]) => [t * 1000, v]) }],
    }, true);
  }

  // ---------- 1. Más jugados ahora ----------
  function renderNow() {
    const c = css();
    const key = state.nowMetric;
    const rows = state.steam.games.filter((g) => g[key] != null)
      .sort((a, b) => b[key] - a[key]).slice(0, state.nowCount);
    const noCount = state.steam.games.filter((g) => g.current == null && g.rank <= state.nowCount).map((g) => g.name);
    $("#nowSub").textContent = key === "current"
      ? `Jugadores conectados ${timeAgo(state.steam.generated_at)}.` +
        (noCount.length ? ` Steam no publica el conteo en vivo de ${noCount.join(", ")}; ve «Pico reportado».` : "")
      : `Máximo de jugadores simultáneos que reporta Steam en su corte del ${corte()}.`;
    const ch = chart("chartNow");
    document.getElementById("chartNow").style.height = `${Math.max(260, rows.length * 26 + 60)}px`;
    ch.resize();
    ch.setOption({
      animationDuration: 500,
      grid: { left: 8, right: 64, top: 8, bottom: 28, containLabel: true },
      tooltip: {
        ...baseTooltip(c), trigger: "item",
        formatter: (p) => {
          const g = rows[p.dataIndex];
          const d = g.last_week_rank ? g.last_week_rank - g.rank : null;
          return `<div style="font-weight:700;margin-bottom:4px">${esc(g.name)}</div>` +
            tipRow(null, "Puesto en Steam", `#${g.rank}`) +
            tipRow(key === "current" ? c.brand.steam : null, "Jugadores ahora", g.current != null ? NF.format(g.current) : "—") +
            tipRow(key === "peak_today" ? c.brand.steam : null, `Pico (corte ${corte()})`, NF.format(g.peak_today)) +
            (d != null ? tipRow(null, "Vs. semana anterior", d === 0 ? "=" : d > 0 ? `▲ ${d}` : `▼ ${-d}`) : tipRow(null, "Vs. semana anterior", "Nuevo"));
        },
      },
      xAxis: valAxis(c, (v) => NC.format(v)),
      yAxis: catAxis(c, rows.map((g) => g.name), narrow() ? 120 : 200),
      series: [{
        type: "bar", data: rows.map((g) => g[key]), barWidth: "62%",
        itemStyle: { color: c.brand.steam, borderRadius: [0, 4, 4, 0] },
        emphasis: { itemStyle: { color: c.brand.steam, opacity: 0.85 } },
        label: { show: true, position: "right", color: c.ink2, fontFamily: c.font, fontSize: 12, formatter: (p) => NC.format(p.value) },
      }],
    }, true);
  }

  // ---------- 2. Historial ----------
  function histGames() {
    const s = state.steam;
    return s.games.filter((g) => s.series[g.appid]);
  }
  function slotFor(appid) {
    if (!state.histSlot.has(appid)) {
      const used = new Set(state.histSlot.values()); // solo guarda juegos seleccionados
      let i = 0; while (used.has(i)) i++;
      state.histSlot.set(appid, i);
    }
    return state.histSlot.get(appid);
  }
  function removeHist(appid) {
    state.histSel = state.histSel.filter((a) => a !== appid);
    state.histSlot.delete(appid);
    renderHist();
  }
  function renderHistControls() {
    const c = css();
    const byId = new Map(state.steam.games.map((g) => [g.appid, g]));
    $("#histChips").innerHTML = state.histSel.map((a) =>
      `<button type="button" class="chip" data-remove="${a}" aria-label="Quitar ${esc(byId.get(a).name)}">` +
      `<span class="dot" style="background:${c.series[slotFor(a)]}"></span>${esc(byId.get(a).name)}<span class="x" aria-hidden="true">×</span></button>`).join("");
    const sel = $("#histAdd");
    const full = state.histSel.length >= MAX_SERIES;
    sel.disabled = full;
    sel.innerHTML = `<option value="">${full ? `Máximo ${MAX_SERIES} juegos` : "+ Agregar juego"}</option>` +
      histGames().filter((g) => !state.histSel.includes(g.appid))
        .map((g) => `<option value="${g.appid}">#${g.rank} ${esc(g.name)}</option>`).join("");
  }
  function renderHist() {
    const s = state.steam;
    renderHistControls();
    const since = s.history_since;
    $("#histSub").textContent = `Historial desde ${DT.format(new Date(since * 1000))} · ${NF.format(s.snapshots)} capturas.`;
    if (s.snapshots < 2) {
      emptyState("chartHist", "El historial empieza hoy",
        " Hay una sola captura. Deja corriendo el recolector (cada 15 min) y aquí aparecerán las líneas por día.");
      return;
    }
    if (!state.histSel.length) {
      emptyState("chartHist", "Elige un juego", " Usa «+ Agregar juego» para ver su curva de jugadores.");
      return;
    }
    const c = css();
    const now = s.generated_at;
    const from = state.histRange ? now - state.histRange * 86400 : 0;
    const byId = new Map(s.games.map((g) => [g.appid, g]));
    const series = state.histSel.map((a) => {
      const col = c.series[slotFor(a)];
      const name = byId.get(a).name;
      return {
        type: "line", name, showSymbol: false, symbolSize: 8, smooth: 0.15,
        lineStyle: { width: 2, color: col }, itemStyle: { color: col, borderColor: c.surface, borderWidth: 2 },
        emphasis: { focus: "series", lineStyle: { width: 2.5 } },
        endLabel: narrow() ? { show: false } : {
          show: true, color: c.ink2, fontFamily: c.font, fontSize: 12, distance: 8,
          formatter: () => (name.length > 18 ? name.slice(0, 17) + "…" : name),
        },
        data: (s.series[a] || []).filter(([t]) => t >= from).map(([t, v]) => [t * 1000, v]),
      };
    });
    const ch = chart("chartHist");
    ch.setOption({
      animationDuration: 500,
      grid: { left: 8, right: narrow() ? 16 : 150, top: 16, bottom: 8, containLabel: true },
      tooltip: {
        ...baseTooltip(c), trigger: "axis",
        axisPointer: { type: "line", lineStyle: { color: c.axis, width: 1 } },
        formatter: (ps) => {
          const t = DT.format(new Date(ps[0].value[0]));
          return `<div style="color:${c.ink2};margin-bottom:4px">${t}</div>` +
            [...ps].sort((a, b) => b.value[1] - a.value[1]).map((p) => tipRow(p.color, p.seriesName, NF.format(p.value[1]))).join("");
        },
      },
      xAxis: {
        type: "time",
        axisLabel: { color: c.ink3, fontFamily: c.font, fontSize: 11.5, hideOverlap: true },
        axisLine: { lineStyle: { color: c.axis } }, axisTick: { show: false }, splitLine: { show: false },
      },
      yAxis: valAxis(c, (v) => NC.format(v)),
      series,
    }, true);
  }

  // ---------- 3. Ranking semanal ----------
  function rankRows() {
    const moved = state.steam.games.filter((g) => g.last_week_rank && g.last_week_rank !== g.rank)
      .map((g) => ({ ...g, d: g.last_week_rank - g.rank }));
    const up = moved.filter((g) => g.d > 0).sort((a, b) => b.d - a.d).slice(0, 8);
    const down = moved.filter((g) => g.d < 0).sort((a, b) => b.d - a.d).slice(-8);
    return [...up, ...down];
  }
  function renderRank() {
    const c = css();
    const rows = rankRows();
    if (!rows.length) { emptyState("chartRank", "Sin cambios", " Ningún juego cambió de puesto esta semana."); return; }
    const ch = chart("chartRank");
    document.getElementById("chartRank").style.height = `${Math.max(240, rows.length * 28 + 50)}px`;
    ch.resize();
    ch.setOption({
      animationDuration: 500,
      grid: { left: 8, right: 48, top: 8, bottom: 28, containLabel: true },
      tooltip: {
        ...baseTooltip(c), trigger: "item",
        formatter: (p) => {
          const g = rows[p.dataIndex];
          return `<div style="font-weight:700;margin-bottom:4px">${esc(g.name)}</div>` +
            tipRow(null, "Puesto ahora", `#${g.rank}`) +
            tipRow(null, "Semana anterior", `#${g.last_week_rank}`) +
            tipRow(g.d > 0 ? c.pos : c.neg, g.d > 0 ? "Subió" : "Bajó", `${Math.abs(g.d)} puestos`);
        },
      },
      // eje simétrico: deja espacio a la izquierda para las etiquetas de las caídas
      xAxis: (() => {
        const m = Math.ceil(Math.max(...rows.map((g) => Math.abs(g.d))) * 1.3 / 10) * 10;
        return { ...valAxis(c, (v) => (v > 0 ? `+${v}` : `${v}`)), minInterval: 1, min: -m, max: m };
      })(),
      yAxis: { ...catAxis(c, rows.map((g) => g.name), narrow() ? 120 : 200), axisLine: { show: false, onZero: false } },
      series: [{
        type: "bar", barWidth: "60%",
        data: rows.map((g) => ({
          value: g.d,
          itemStyle: { color: g.d > 0 ? c.pos : c.neg, borderRadius: g.d > 0 ? [0, 4, 4, 0] : [4, 0, 0, 4] },
          label: { position: g.d > 0 ? "right" : "left" },
        })),
        label: { show: true, color: c.ink2, fontFamily: c.font, fontSize: 12, formatter: (p) => (p.value > 0 ? `▲ ${p.value}` : `▼ ${-p.value}`) },
        markLine: { silent: true, symbol: "none", label: { show: false }, lineStyle: { color: c.axis, type: "solid", width: 1 }, data: [{ xAxis: 0 }] },
      }],
    }, true);
  }

  // ---------- 4. Nintendo ----------
  function ninRows() {
    const plats = state.nin.platforms;
    if (state.ninPlatform === "all") {
      return plats.flatMap((p, i) => p.titles.map((t) => ({ ...t, platform: p.name, slot: i })))
        .sort((a, b) => b.units - a.units).slice(0, 15);
    }
    const i = plats.findIndex((p) => p.id === state.ninPlatform);
    return plats[i].titles.map((t) => ({ ...t, platform: plats[i].name, slot: i }));
  }
  function renderNinTabs() {
    const tabs = [{ id: "all", name: "Todas" }, ...state.nin.platforms.map((p) => ({ id: p.id, name: p.name.replace("Nintendo ", "") }))];
    $("#ninTabs").innerHTML = tabs.map((t) =>
      `<button type="button" data-value="${t.id}" aria-pressed="${t.id === state.ninPlatform}">${esc(t.name)}</button>`).join("");
  }
  function renderNin() {
    const c = css();
    const plats = state.nin.platforms;
    const rows = ninRows();
    const all = state.ninPlatform === "all";
    const cur = plats.find((p) => p.id === state.ninPlatform);
    $("#ninSub").textContent = all
      ? "Los 15 juegos más vendidos de Nintendo entre todas sus consolas, en millones de unidades."
      : `${cur.name}: millones de unidades vendidas en el mundo, al ${D.format(new Date(cur.as_of + "T12:00:00"))}.`;
    $("#ninFoot").innerHTML = `Fuente: <a href="${esc(state.nin.source)}" target="_blank" rel="noopener">${esc(state.nin.source_name)}</a>. Incluye versiones digitales y copias incluidas con consolas; solo juegos publicados por Nintendo.`;
    const names = rows.map((r) => r.name);
    const series = (all ? plats.map((p, i) => i) : [rows[0].slot]).map((slot) => ({
      type: "bar", name: plats[slot].name, stack: "u", barWidth: "62%",
      itemStyle: { color: c.nin[plats[slot].id], borderRadius: [0, 4, 4, 0] },
      data: rows.map((r) => (r.slot === slot ? r.units : null)),
      label: { show: true, position: "right", color: c.ink2, fontFamily: c.font, fontSize: 12, formatter: (p) => (p.value == null ? "" : `${N2.format(p.value)} M`) },
    }));
    const ch = chart("chartNin");
    document.getElementById("chartNin").style.height = `${Math.max(260, rows.length * 28 + (all ? (narrow() ? 120 : 96) : 60))}px`;
    ch.resize();
    ch.setOption({
      animationDuration: 500,
      legend: all ? {
        top: 0, left: 0, icon: "roundRect", itemWidth: 10, itemHeight: 10, itemGap: 16,
        textStyle: { color: c.ink2, fontFamily: c.font, fontSize: 12.5 }, selectedMode: false,
      } : { show: false },
      grid: { left: 8, right: 72, top: all ? (narrow() ? 64 : 40) : 8, bottom: 28, containLabel: true },
      tooltip: {
        ...baseTooltip(c), trigger: "item",
        formatter: (p) => {
          const r = rows[p.dataIndex];
          return `<div style="font-weight:700;margin-bottom:4px">${esc(r.name)}</div>` +
            tipRow(c.nin[plats[r.slot].id], r.platform, `${N2.format(r.units)} M`) +
            (r.note ? `<div style="color:${c.ink2};max-width:260px;white-space:normal;margin-top:4px">${esc(r.note)}</div>` : "");
        },
      },
      xAxis: valAxis(c, (v) => `${v} M`),
      yAxis: catAxis(c, names, narrow() ? 130 : 240),
      series,
    }, true);
  }

  // ---------- Tablas ----------
  function tableHtml(id) {
    if (id === "chartHw") {
      return `<table><thead><tr><th>Consola</th><th>Empresa</th><th class="num">Millones de unidades</th><th>Dato al</th></tr></thead><tbody>` +
        hwRows().map((h) => `<tr><td>${esc(h.name)}</td><td>${esc(h.company)}</td><td class="num">${hwLabel(h)}</td><td>${dLong(h.as_of)}${h.estimate ? " · estimado de " + h.estimate_sources.map((e) => `${esc(e.who)} (${esc(e.value)})`).join(" y ") : ""}</td></tr>`).join("") +
        "</tbody></table>";
    }
    if (id === "chartXbox") {
      return `<table><thead><tr><th>Trimestre</th><th>Año fiscal de Microsoft</th><th class="num">Cambio vs. año anterior</th><th class="num">Tipo de cambio constante</th><th>Nota</th></tr></thead><tbody>` +
        state.plat.xbox.content_services_yoy.rows.map((r) => `<tr><td>${quarterMonths(r.end)}</td><td>${r.quarter}</td><td class="num">${pctTxt(r.pct)}</td><td class="num">${r.pct_cc == null ? "—" : pctTxt(r.pct_cc)}</td><td>${esc(r.note || "")}</td></tr>`).join("") + "</tbody></table>";
    }
    if (id === "chartPs5q") {
      return `<table><thead><tr><th>Año fiscal</th><th class="num">T1 abr–jun</th><th class="num">T2 jul–sep</th><th class="num">T3 oct–dic</th><th class="num">T4 ene–mar</th></tr></thead><tbody>` +
        state.plat.ps5_quarterly.rows.map(([fy, qs]) => `<tr><td>${fy}</td>${qs.map((v) => `<td class="num">${v == null ? "—" : NC1.format(v)}</td>`).join("")}</tr>`).join("") + "</tbody></table>";
    }
    if (id === "chartNow") {
      const rows = state.steam.games.slice(0, 30);
      return `<table><thead><tr><th class="num">Puesto</th><th>Juego</th><th class="num">Jugadores ahora</th><th class="num">Pico reportado</th><th class="num">Semana anterior</th></tr></thead><tbody>` +
        rows.map((g) => `<tr><td class="num">${g.rank}</td><td>${gl(g.name)}</td><td class="num">${g.current != null ? NF.format(g.current) : "—"}</td><td class="num">${NF.format(g.peak_today)}</td><td class="num">${g.last_week_rank ? "#" + g.last_week_rank : "Nuevo"}</td></tr>`).join("") + "</tbody></table>";
    }
    if (id === "chartHist") {
      const byId = new Map(state.steam.games.map((g) => [g.appid, g]));
      return `<table><thead><tr><th>Juego</th><th class="num">Ahora</th><th class="num">Máximo observado</th><th>Cuándo</th></tr></thead><tbody>` +
        histGames().map((g) => `<tr><td>${gl(g.name)}</td><td class="num">${g.current != null ? NF.format(g.current) : "—"}</td><td class="num">${g.record != null ? NF.format(g.record) : "—"}</td><td>${g.record_ts ? DT.format(new Date(g.record_ts * 1000)) : "—"}</td></tr>`).join("") + "</tbody></table>";
    }
    if (id === "chartRank") {
      return `<table><thead><tr><th>Juego</th><th class="num">Puesto ahora</th><th class="num">Semana anterior</th><th class="num">Cambio</th></tr></thead><tbody>` +
        rankRows().map((g) => `<tr><td>${esc(g.name)}</td><td class="num">#${g.rank}</td><td class="num">#${g.last_week_rank}</td><td class="num">${g.d > 0 ? "+" : ""}${g.d}</td></tr>`).join("") + "</tbody></table>";
    }
    if (id === "chartNin") {
      return `<table><thead><tr><th>Juego</th><th>Consola</th><th class="num">Millones de unidades</th><th>Nota</th></tr></thead><tbody>` +
        ninRows().map((r) => `<tr><td>${gl(r.name)}</td><td>${esc(r.platform)}</td><td class="num">${N2.format(r.units)}</td><td>${esc(r.note || "")}</td></tr>`).join("") + "</tbody></table>";
    }
    return "";
  }
  function refreshOpenTables() {
    document.querySelectorAll(".table-wrap:not([hidden])").forEach((w) => { w.innerHTML = tableHtml(w.id.replace("table-", "")); });
  }

  // ---------- Render general ----------
  function renderAll() {
    renderKpis();
    if (state.plat) { renderHw(); renderPs5q(); renderXbox(); }
    if (state.stores) { renderSellers(); renderEpic(); }
    renderWish();
    renderBoard();
    if (state.steam) { renderOnline(); renderNow(); renderHist(); renderRank(); }
    if (state.nin) { renderNinTabs(); renderNin(); }
    refreshOpenTables();
  }

  // Enlace a la página del juego (juego/<slug>/) si GamePulse la generó
  const GAMES = new Map();
  function gl(name) {
    const slug = GAMES.get(norm(name));
    return slug ? `<a class="game-name" href="juego/${slug}/">${esc(name)}</a>` : esc(name);
  }
  async function loadGames() {
    try {
      const r = await fetch(`data/games.json?t=${Date.now()}`, { cache: "no-store" });
      if (!r.ok) return;
      Object.entries(await r.json()).forEach(([k, v]) => GAMES.set(k, v));
      renderAll();
    } catch (_) { /* sin índice: los nombres quedan como texto */ }
  }
  function steamError(msg) {
    $("#kpis").innerHTML = "";
    renderKpis();
    ["chartOnline", "chartNow", "chartHist", "chartRank"].forEach((id) => emptyState(id, "Sin datos de Steam", msg));
  }

  async function loadSteam(first) {
    try {
      const r = await fetch(`data/steam.json?t=${Date.now()}`, { cache: "no-store" });
      if (!r.ok) throw new Error(r.status);
      const data = await r.json();
      if (!first && state.steam && data.generated_at === state.steam.generated_at) return;
      state.steam = data;
      if (first) {
        state.histSel = histGames().slice(0, MAX_SERIES).map((g) => g.appid);
        state.histSel.forEach(slotFor);
      }
      renderKpis(); renderBoard(); renderOnline(); renderNow(); renderHist(); renderRank(); refreshOpenTables(); renderStale();
      $("#rankSub").textContent = `Puestos ganados o perdidos en el top 100 de Steam frente a la semana anterior (corte del ${corte()}).`;
    } catch (e) {
      if (first) steamError(location.protocol === "file:"
        ? " Abre la página con un servidor local (ver README)."
        : " Corre el recolector: python3 collector/collect.py");
    }
  }
  async function loadNin() {
    try {
      const r = await fetch("data/nintendo.json");
      state.nin = await r.json();
      renderNinTabs(); renderNin(); renderBoard();
    } catch (e) {
      emptyState("chartNin", "Sin datos de Nintendo", " No se pudo leer data/nintendo.json.");
    }
  }

  async function loadPlatforms() {
    try {
      const r = await fetch("data/platforms.json");
      state.plat = await r.json();
      renderKpis(); renderHw(); renderPs5q(); renderXbox(); renderBoard();
    } catch (e) {
      ["chartHw", "chartPs5q", "chartXbox"].forEach((id) => emptyState(id, "Sin datos de plataformas", " No se pudo leer data/platforms.json."));
    }
  }
  async function loadXbox() {
    try {
      const r = await fetch(`data/xbox.json?t=${Date.now()}`, { cache: "no-store" });
      if (!r.ok) throw new Error(r.status);
      state.xbox = await r.json();
    } catch (e) { state.xbox = null; }
    renderBoard(); renderWish(); renderStale();
  }

  async function loadStores() {
    try {
      const r = await fetch(`data/stores.json?t=${Date.now()}`, { cache: "no-store" });
      if (!r.ok) throw new Error(r.status);
      state.stores = await r.json();
    } catch (e) { state.stores = null; }
    renderSellers(); renderWish(); renderEpic(); renderStale();
  }

  // ---------- Eventos ----------
  document.addEventListener("click", (e) => {
    const segBtn = e.target.closest(".seg button");
    if (segBtn) {
      const seg = segBtn.closest(".seg");
      seg.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b === segBtn)));
      const v = segBtn.dataset.value;
      switch (seg.dataset.control) {
        case "nowMetric": state.nowMetric = v; renderNow(); break;
        case "nowCount": state.nowCount = Number(v); renderNow(); break;
        case "histRange": state.histRange = Number(v); renderHist(); break;
        case "ninPlatform": state.ninPlatform = v; renderNin(); break;
        case "hwScope": state.hwScope = v; renderHw(); break;
        case "popCount": state.popCount = Number(v); renderBoard(); break;
        case "psRegion": state.psRegion = v; renderBoard(); break;
      }
      refreshOpenTables();
      return;
    }
    const chip = e.target.closest("[data-remove]");
    if (chip) { removeHist(Number(chip.dataset.remove)); refreshOpenTables(); return; }
    const tb = e.target.closest("[data-table]");
    if (tb) {
      const w = document.getElementById(`table-${tb.dataset.table}`);
      w.hidden = !w.hidden;
      tb.textContent = w.hidden ? "Ver tabla" : "Ocultar tabla";
      if (!w.hidden) w.innerHTML = tableHtml(tb.dataset.table);
    }
  });
  $("#histAdd").addEventListener("change", (e) => {
    const a = Number(e.target.value);
    if (a && state.histSel.length < MAX_SERIES) { state.histSel.push(a); slotFor(a); renderHist(); }
  });

  const root = document.documentElement;
  try { const t = localStorage.getItem("theme"); if (t) root.dataset.theme = t; } catch (_) {}
  $("#themeToggle").addEventListener("click", () => {
    const dark = root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
    root.dataset.theme = dark ? "light" : "dark";
    try { localStorage.setItem("theme", root.dataset.theme); } catch (_) {}
    renderAll();
  });
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", renderAll);

  let rt;
  window.addEventListener("resize", () => {
    clearTimeout(rt);
    rt = setTimeout(() => { Object.values(charts).forEach((c) => c.resize()); renderAll(); }, 150);
  });

  function start() {
    if (!window.echarts) {
      ["chartHw", "chartPs5q", "chartXbox", "chartOnline", "chartNow", "chartHist", "chartRank", "chartNin"].forEach((id) =>
        emptyState(id, "No cargó la librería de gráficas", " Falta web/vendor/echarts-5.5.1.min.js."));
      return;
    }
    renderKpis();
    loadPlatforms();
    loadSteam(true);
    loadNin();
    loadXbox();
    loadStores();
    loadGames();
    setInterval(() => { loadSteam(false); loadXbox(); loadStores(); }, 5 * 60 * 1000);
  }
  start();
})();

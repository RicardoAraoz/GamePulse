/* Ludoradar — gráficas con ECharts.
   Lee data/steam.json (lo genera collector/collect.py) y data/nintendo.json. */
(() => {
  "use strict";

  // Idioma: la misma página sirve en español (/) y en inglés (/en/)
  const EN = document.documentElement.lang === "en";
  const L = (es, en) => (EN ? en : es);
  const LOC = L("es-MX", "en-US");
  const ROOT = EN ? "../" : "";          // los datos viven en la raíz del sitio
  const GAME_DIR = L("juego", "game");
  const tx = (o, k) => (EN && o && o[k + "_en"] != null ? o[k + "_en"] : o && o[k]);
  const NF = new Intl.NumberFormat(LOC);
  const NC = new Intl.NumberFormat(LOC, { notation: "compact", maximumFractionDigits: 1 });
  const N2 = new Intl.NumberFormat(LOC, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const DT = new Intl.DateTimeFormat(LOC, { dateStyle: "medium", timeStyle: "short" });
  const D = new Intl.DateTimeFormat(LOC, { dateStyle: "long" });
  const DU = new Intl.DateTimeFormat(LOC, { dateStyle: "long", timeZone: "UTC" });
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
    sellRegion: "global",
    prices: null,
    fortnite: null,
    interest: null,
    wikiLang: EN ? "en" : "es",
    wikiKind: "game",
    hws: null,
    hwsCat: "gpu",
    twitch: null,
    igdb: null,
    twMode: "now",
  };
  const charts = {};

  // ---------- utilidades ----------
  const $ = (sel, root = document) => root.querySelector(sel);
  // Solo enlaces https de datos externos (evita javascript: y similares)
  const safeUrl = (u) => (/^https:\/\//i.test(String(u || "")) ? esc(u) : "");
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
        nintendo: v("--brand-nintendo"), sony: v("--brand-sony"), xbox: v("--brand-xbox"), steam: v("--brand-steam"), epic: v("--brand-epic") },
      nin: { "3ds": v("--nin-1"), wiiu: v("--nin-2"), switch: v("--nin-3"), switch2: v("--nin-4") },
    };
  }

  function timeAgo(ts) {
    const m = Math.round((Date.now() / 1000 - ts) / 60);
    if (m < 1) return L("hace un momento", "just now");
    if (m < 60) return L(`hace ${m} min`, `${m} min ago`);
    const h = Math.round(m / 60);
    if (h < 48) return L(`hace ${h} h`, `${h} h ago`);
    return L(`hace ${Math.round(h / 24)} días`, `${Math.round(h / 24)} days ago`);
  }

  function chart(id) {
    if (!charts[id]) {
      const el = document.getElementById(id);
      el.innerHTML = "";
      // ECharts solo trae inglés y chino: sin esto los ejes de tiempo dicen «Dec» en la versión en español
      if (!EN) echarts.registerLocale("ES", { time: {
          month: ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
          monthAbbr: ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"],
          dayOfWeek: ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"],
          dayOfWeekAbbr: ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"] } });
      charts[id] = echarts.init(el, null, { renderer: "svg", locale: EN ? "EN" : "ES" });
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
  const MONTHS = L(["enero","febrero","marzo","abril","mayo","junio","julio","agosto","septiembre","octubre","noviembre","diciembre"],
    ["January","February","March","April","May","June","July","August","September","October","November","December"]);
  const ym = (s) => { const [y, m] = s.split("-").map(Number); return `${MONTHS[m - 1]} ${y}`; };
  const dLong = (iso) => D.format(new Date(iso + "T12:00:00"));
  const NC1 = new Intl.NumberFormat(LOC, { maximumFractionDigits: 1 });
  const NC2 = new Intl.NumberFormat(LOC, { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  function renderKpis() {
    const box = $("#kpis");
    const s = state.steam, pl = state.plat;
    const BR = { Steam: "steam", PlayStation: "playstation", Nintendo: "nintendo", Xbox: "xbox" };
    const tile = (platform, value, metric, note, empty) =>
      `<div class="kpi${empty ? " kpi-empty" : ""}" data-brand="${BR[platform] || ""}"><div class="kpi-platform">${platform}</div>` +
      `<div class="kpi-value">${value}</div><div class="kpi-metric">${metric}</div><div class="kpi-note">${note}</div></div>`;
    const on = s && s.online && s.online.current ? s.online : null;
    const steam = on
      ? tile("Steam", `${NC1.format(on.current / 1e6)} M`, L("Conectados ahora", "Online now"),
          L(`Pico de ${NC1.format(on.peak_72h / 1e6)} M en 72 h · dato de ${timeAgo(on.current_ms / 1000)}`,
            `Peak of ${NC1.format(on.peak_72h / 1e6)} M in 72 h · updated ${timeAgo(on.current_ms / 1000)}`))
      : tile("Steam", "—", L("Conectados ahora", "Online now"), L("Corre el recolector para ver este dato", "Run the collector to see this"), true);
    const loading = L("Cargando…", "Loading…");
    let psn = tile("PlayStation", "—", L("Usuarios activos al mes", "Monthly active users"), loading, true);
    let nin = tile("Nintendo", "—", L("Consolas Switch vendidas", "Switch consoles sold"), loading, true);
    let xbox = tile("Xbox", "—", L("Ingresos de contenido y servicios", "Content and services revenue"), loading, true);
    if (pl) {
      const u = pl.users.find((x) => x.id === "psn");
      psn = tile("PlayStation", `${NC1.format(u.value)} M`, tx(u, "metric"), `${ym(u.as_of)} · ${esc(tx(u, "note"))}`);
      const sw = pl.hardware.find((h) => h.id === "switch"), sw2 = pl.hardware.find((h) => h.id === "switch2");
      nin = tile("Nintendo", `${N2.format(sw.units)} M`, L("Consolas Switch vendidas", "Switch consoles sold"),
        L(`Más ${N2.format(sw2.units)} M de Switch 2 · al ${dLong(sw.as_of)}`, `Plus ${N2.format(sw2.units)} M Switch 2 · as of ${dLong(sw.as_of)}`));
      const xr = pl.xbox.content_services_yoy.rows.at(-1);
      xbox = tile("Xbox", `${xr.pct > 0 ? "+" : xr.pct < 0 ? "−" : ""}${Math.abs(xr.pct)}%`, L("Ingresos de contenido y servicios", "Content and services revenue"),
        L(`${quarterMonths(xr.end)} vs. año anterior · consolas: ≈ ${NC1.format(pl.hardware.find((h) => h.id === "xsx").units)} M (estimado)`,
          `${quarterMonths(xr.end)} vs. a year earlier · consoles: ≈ ${NC1.format(pl.hardware.find((h) => h.id === "xsx").units)} M (estimate)`));
    }
    box.innerHTML = steam + psn + nin + xbox;
  }

  // ---------- A. Consolas vendidas ----------
    function hwRows() {
    return state.plat.hardware.filter((h) => state.hwScope === "all" || h.current).sort((a, b) => b.units - a.units);
  }
  const hwLabel = (h) => (h.label && !EN ? h.label : h.label ? h.label.replace("Más de", "More than").replace("(estimado)", "(estimate)") : `${N2.format(h.units)} M`);
  function renderHw() {
    const c = css();
    const rows = hwRows();
    const companies = [...new Set(rows.map((h) => h.company))];
    $("#hwFoot").innerHTML = tx(state.plat, "hardware_notes").map(esc).join(" ") +
      L(" Fuentes: ", " Sources: ") + `<a href="${state.plat.sources.nintendo_hw}" target="_blank" rel="noopener">Nintendo IR</a> ${L("y", "and")} <a href="${state.plat.sources.sony_hw}" target="_blank" rel="noopener">Sony Interactive</a>.` +
      ((state.plat.hardware.find((h) => h.estimate) || {}).estimate_sources || []).map((e, i) =>
        `${i ? L(" y", " and") : L(" Estimado de Xbox:", " Xbox estimate:")} <a href="${e.url}" target="_blank" rel="noopener">${esc(e.who)}</a> (${esc(e.value)})`).join("") + ".";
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
          tipRow(null, L("Dato al", "As of"), dLong(h.as_of)) +
          (h.current ? "" : `<div style="color:${c.ink2};margin-top:4px">${L("Ya no se fabrica.", "No longer manufactured.")}</div>`) +
          (h.estimate ? `<div style="margin-top:6px;font-weight:700">${L("Estimado, no oficial", "Estimate, not official")}</div>` +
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
        const months = L(["abr–jun", "jul–sep", "oct–dic", "ene–mar"], ["Apr–Jun", "Jul–Sep", "Oct–Dec", "Jan–Mar"])[r.q - 1];
        return `<div style="font-weight:700;margin-bottom:4px">${L("Año fiscal", "Fiscal year")} ${r.fy.slice(2)} · ${L("T", "Q")}${r.q} (${months})</div>` + tipRow(c.brand.sony, L("PS5 enviadas", "PS5 shipped"), `${NC1.format(r.v)} M`);
      } },
      xAxis: { type: "category", data: rows.map((r) => (r.q === 1 || (r.fy === "FY2020" && r.q === 3) ? (narrow() ? `'${r.fy.slice(4)}` : r.fy.replace("FY", L("AF ", "FY "))) : "")),
        axisTick: { show: false }, axisLine: { lineStyle: { color: c.axis } },
        axisLabel: { color: c.ink3, fontFamily: c.font, fontSize: 11.5, interval: 0 } },
      yAxis: valAxis(c, (v) => `${v} M`),
      series: [{ type: "bar", barWidth: "64%", data: rows.map((r) => ({ value: r.v, itemStyle: { color: c.brand.sony, borderRadius: [4, 4, 0, 0], opacity: r.q === 3 ? 1 : 0.55 } })),
        label: { show: !narrow(), position: "top", color: c.ink2, fontFamily: c.font, fontSize: 11, formatter: (p) => (rows[p.dataIndex].q === 3 ? NC1.format(p.value) : "") } }],
    }, true);
  }

  // ---------- B1. Consolas alineadas a su lanzamiento ----------
  const LAUNCH_STYLE = { switch2: ["nintendo", "solid"], switch: ["nintendo", [5, 4]], ps5: ["sony", "solid"], ps4: ["sony", [5, 4]] };
  function renderLaunch() {
    const lc = state.plat && state.plat.launch_curves;
    if (!lc) { emptyState("chartLaunch", L("Sin datos", "No data"), ""); return; }
    const c = css();
    $("#launchFoot").innerHTML = esc(L(lc.note, lc.note_en)) + " " + L("Fuentes", "Sources") + ": " +
      [...new Map(lc.series.map((x) => [x.source_name, x.source]))].map(([n, u]) => [u, n]).map(([u, n]) => `<a href="${u}" target="_blank" rel="noopener">${esc(n)}</a>`).join(L(" y ", " and ")) + ".";
    const ch = chart("chartLaunch");
    ch.setOption({
      animationDuration: 500,
      grid: { left: 8, right: narrow() ? 16 : 112, top: 36, bottom: 24, containLabel: true },
      legend: { top: 0, left: 0, icon: "roundRect", itemWidth: 18, itemHeight: 3, textStyle: { color: c.ink2, fontFamily: c.font, fontSize: 12 } },
      tooltip: { ...baseTooltip(c), trigger: "item", formatter: (p) => {
        const x = lc.series[p.seriesIndex], pt = x.points[p.dataIndex];
        return `<div style="font-weight:700;margin-bottom:4px">${esc(x.name)}</div>` +
          tipRow(c.brand[LAUNCH_STYLE[x.id][0]], L(`Al ${dLong(pt[2])}`, `As of ${dLong(pt[2])}`), `${NC2.format(pt[1])} M`) +
          tipRow(null, L("Meses a la venta", "Months on sale"), NC1.format(pt[0]));
      } },
      xAxis: { type: "value", min: 0, name: L("Meses desde el lanzamiento", "Months since launch"), nameLocation: "middle", nameGap: 26,
        nameTextStyle: { color: c.ink3, fontFamily: c.font, fontSize: 11.5 }, interval: 12,
        axisLabel: { color: c.ink3, fontFamily: c.font, fontSize: 11.5 }, axisLine: { lineStyle: { color: c.axis } }, axisTick: { show: false }, splitLine: { show: false } },
      yAxis: valAxis(c, (v) => `${v} M`),
      series: lc.series.map((x) => {
        const [br, dash] = LAUNCH_STYLE[x.id] || ["steam", "solid"];
        const last = x.points.at(-1);
        return { name: x.name, type: "line", showSymbol: false, symbolSize: 8, smooth: 0.15, emphasis: { focus: "series" },
          lineStyle: { width: 2, type: dash, color: c.brand[br] }, itemStyle: { color: c.brand[br], borderColor: c.surface, borderWidth: 2 },
          endLabel: { show: !narrow(), color: c.ink2, fontFamily: c.font, fontSize: 11.5, backgroundColor: c.surface, padding: [2, 4], borderRadius: 4, offset: x.id === "switch2" ? [0, -14] : [0, 0], formatter: () => `${x.name.replace("Nintendo ", "").replace("PlayStation ", "PS")} ${NC1.format(last[1])} M` },
          data: x.points.map((pt) => [pt[0], pt[1]]) };
      }),
    }, true);
  }

  // ---------- Cifras oficiales de editoras ----------
  function renderPublishers() {
    const pb = state.plat && state.plat.publishers;
    if (!pb) return;
    $("#pubTable").innerHTML = `<table><thead><tr><th>${L("Juego o plataforma", "Game or platform")}</th><th class="num">${L("Cifra", "Figure")}</th><th>${L("Qué es", "What it is")}</th><th>${L("Dato al", "As of")}</th><th>${L("Fuente", "Source")}</th></tr></thead><tbody>` +
      pb.rows.map((r) => `<tr><td>${gl(L(r.name, r.name_en || r.name))}</td><td class="num">${esc(r.value)}</td><td>${esc(L(r.what, r.what_en))}</td><td>${dLong(r.as_of)}</td>` +
        `<td><a href="${r.source}" target="_blank" rel="noopener">${esc(r.source_name)}</a></td></tr>`).join("") + "</tbody></table>";
    const c = pb.circana;
    if (c) {
      const [y, m] = c.month.split("-").map(Number);
      const mes = `${MONTHS[m - 1]}${L(" de ", " ")}${y}`;
      $("#circanaTxt").innerHTML = L(
        `En EE.UU., los juegos más vendidos de ${mes} según Circana fueron: ${c.top.map((n, i) => `${i + 1}. ${gl(n)}`).join(", ")}. La consola más vendida fue ${esc(c.console)} y el gasto total en videojuegos fue de ${c.spend} millones de dólares (${pctTxt(c.spend_change)} frente al año anterior). Fuente: <a href="${c.source}" target="_blank" rel="noopener">${esc(c.source_name)}</a>.`,
        `In the US, the best-selling games of ${mes} according to Circana were: ${c.top.map((n, i) => `${i + 1}. ${gl(n)}`).join(", ")}. The best-selling console was ${esc(c.console)} and total video game spending was $${c.spend} million (${pctTxt(c.spend_change)} year over year). Source: <a href="${c.source}" target="_blank" rel="noopener">${esc(c.source_name)}</a>.`);
    }
  }

  // ---------- Precios oficiales ----------
  function renderOfficialPrices() {
    const op = state.plat && state.plat.official_prices;
    if (!op) return;
    const n2 = new Intl.NumberFormat(LOC, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const n0 = new Intl.NumberFormat(LOC, { maximumFractionDigits: 2 });
    const mx = (v) => (v == null ? "—" : `${EN ? "MX$" : "$"}${n0.format(v)}`);
    const us = (v) => (v == null ? "—" : `US$${n2.format(v)}`);
    const src = (r) => `<a href="${r.source}" target="_blank" rel="noopener">${esc(r.source_name)}</a>` +
      (r.source_us ? ` (<a href="${r.source_us}" target="_blank" rel="noopener">${L("EE.UU.", "US")}</a>)` : "");
    $("#priceHw").innerHTML = `<table><thead><tr><th>${L("Consola", "Console")}</th><th class="num">${L("México", "Mexico")}</th><th class="num">${L("EE.UU.", "US")}</th><th>${L("Último cambio", "Latest change")}</th><th>${L("Fuente", "Source")}</th></tr></thead><tbody>` +
      op.consoles.map((r) => `<tr><td>${esc(r.name)}</td><td class="num">${mx(r.mx)}</td><td class="num">${us(r.us)}</td>` +
        `<td>${r.change ? L(`${us(r.change.from)} → ${us(r.change.to)} desde el ${dLong(r.change.effective)}`, `${us(r.change.from)} → ${us(r.change.to)} from ${dLong(r.change.effective)}`) : "—"}</td><td>${src(r)}</td></tr>`).join("") + "</tbody></table>";
    const per = (p) => ({ mes: L("al mes", "per month"), "año": L("al año", "per year") }[p] || p);
    $("#priceSubs").innerHTML = `<table><thead><tr><th>${L("Suscripción", "Subscription")}</th><th>${L("Periodo", "Period")}</th><th class="num">${L("México", "Mexico")}</th><th class="num">${L("EE.UU.", "US")}</th><th>${L("Fuente", "Source")}</th></tr></thead><tbody>` +
      op.subscriptions.map((r) => `<tr><td>${esc(L(r.name, r.name_en || r.name))}</td><td>${per(r.period)}</td><td class="num">${mx(r.mx)}</td><td class="num">${us(r.us)}</td><td>${src(r)}</td></tr>`).join("") + "</tbody></table>";
    $("#priceNote").textContent = L(`${op.note} «—» = sin precio oficial publicado. Revisado el ${dLong(op.checked)}.`,
      `${op.note_en} “—” = no official price published. Checked ${dLong(op.checked)}.`);
  }

  // ---------- Interés: Wikipedia, Google Trends, App Store ----------
  const wikiUrl = (lang, title) => `https://${lang}.wikipedia.org/wiki/${encodeURIComponent(title.replace(/ /g, "_"))}`;
  function wikiRows() {
    const w = state.interest && state.interest.wiki;
    if (!w) return [];
    const lang = state.wikiLang;
    return w.items.filter((r) => r.kind === state.wikiKind && r[lang])
      .map((r) => ({ name: lang === "es" ? r.es_title || r.name : r.name, title: lang === "es" ? r.es_title : r.en_title,
        total: r[lang].reduce((a, b) => a + b, 0), last: r[lang].at(-1), first: r[lang][0] }))
      .sort((a, b) => b.total - a.total);
  }
  function renderWiki() {
    const w = state.interest && state.interest.wiki;
    if (!w) { emptyState("chartWiki", L("Sin datos todavía", "No data yet"), ""); return; }
    const c = css(), rows = wikiRows(), col = c.series[0];
    $("#wikiSub").textContent = L(`Visitas a cada artículo del ${dLong(w.dates[0])} al ${dLong(w.dates.at(-1))} en Wikipedia en ${state.wikiLang === "es" ? "español" : "inglés"}.`,
      `Views of each article from ${dLong(w.dates[0])} to ${dLong(w.dates.at(-1))} on ${state.wikiLang === "es" ? "Spanish" : "English"} Wikipedia.`);
    const ch = chart("chartWiki");
    document.getElementById("chartWiki").style.height = `${Math.max(240, rows.length * 28 + 50)}px`;
    ch.resize();
    ch.setOption({
      animationDuration: 500,
      grid: { left: 8, right: 72, top: 8, bottom: 28, containLabel: true },
      tooltip: { ...baseTooltip(c), trigger: "item", formatter: (p) => {
        const r = rows[p.dataIndex];
        return `<div style="font-weight:700;margin-bottom:4px">${esc(r.name)}</div>` + tipRow(col, L("Visitas en 30 días", "Views in 30 days"), NF.format(r.total)) +
          tipRow(null, L("Promedio diario", "Daily average"), NF.format(Math.round(r.total / w.dates.length))) + tipRow(null, L("Último día", "Latest day"), NF.format(r.last));
      } },
      xAxis: valAxis(c, (v) => NC.format(v)),
      yAxis: catAxis(c, rows.map((r) => r.name), narrow() ? 120 : 220),
      series: [{ type: "bar", data: rows.map((r) => r.total), barWidth: "62%", itemStyle: { color: col, borderRadius: [0, 4, 4, 0] },
        label: { show: true, position: "right", color: c.ink2, fontFamily: c.font, fontSize: 12, formatter: (p) => NC.format(p.value) } }],
    }, true);
  }
  function renderTrends() {
    const t = state.interest && state.interest.trends;
    const fill = (geo, el) => {
      const items = ((t && t.items) || []).filter((x) => x.geo === geo).slice(0, 10);
      $(el).innerHTML = items.length ? items.map((x, i) =>
        `<li><span class="pos">${i + 1}</span><span class="nm" title="${esc(x.title)}"><a href="https://trends.google.com/trends/explore?geo=${geo}&date=now%207-d&q=${encodeURIComponent(x.title)}" target="_blank" rel="noopener">${esc(x.title)}</a></span>` +
        `<span class="tag">${esc(x.traffic || "")}${x.traffic ? " · " : ""}${timeAgo(x.last_seen)}</span></li>`).join("")
        : `<li class="empty"><span class="nm">${L("Ninguna búsqueda de videojuegos fue tendencia en los últimos 7 días.", "No video game search has trended in the last 7 days.")}</span></li>`;
    };
    fill("MX", "#trendMX"); fill("US", "#trendUS");
    if (t) $("#trendSub").textContent = L(`Búsquedas de videojuegos que Google marcó como tendencia en México y en EE.UU. en los últimos 7 días. Revisado ${timeAgo(t.fetched_at)}.`,
      `Video game searches Google flagged as trending in Mexico and the US in the last 7 days. Checked ${timeAgo(t.fetched_at)}.`);
  }
  function renderIos() {
    const io = state.interest && state.interest.ios;
    const fill = (list, el) => { $(el).innerHTML = (list || []).map((x, i) =>
      `<li><span class="pos">${i + 1}</span><span class="nm" title="${esc(x.name)}">${safeUrl(x.url) ? `<a href="${safeUrl(x.url)}" target="_blank" rel="noopener">${esc(x.name)}</a>` : esc(x.name)}</span><span class="tag">${esc(x.artist || "")}</span></li>`).join("")
      || `<li class="empty"><span class="nm">${L("Sin datos todavía.", "No data yet.")}</span></li>`; };
    fill(io && io.free, "#iosFree"); fill(io && io.grossing, "#iosGross");
    if (io) $("#iosSub").textContent = L(`Top 10 de la App Store de México en la categoría Juegos. Captura de ${timeAgo(io.fetched_at)}.`,
      `Top 10 of the Mexico App Store in the Games category. Captured ${timeAgo(io.fetched_at)}.`);
  }
  function renderInterest() { renderWiki(); renderTrends(); renderIos(); }

  // ---------- Encuesta de Steam ----------
  const HWS_ES = { "Less than 4 GB": "Menos de 4 GB", "More than 64 GB": "Más de 64 GB", English: "Inglés", "Simplified Chinese": "Chino simplificado",
    "Traditional Chinese": "Chino tradicional", Russian: "Ruso", "Spanish - Spain": "Español de España", "Spanish - Latin America": "Español de Latinoamérica",
    "Portuguese-Brazil": "Portugués de Brasil", Portuguese: "Portugués", German: "Alemán", French: "Francés", Japanese: "Japonés", Polish: "Polaco",
    Korean: "Coreano", Turkish: "Turco", Thai: "Tailandés", Ukrainian: "Ucraniano", Italian: "Italiano", Czech: "Checo", Hungarian: "Húngaro",
    Swedish: "Sueco", Dutch: "Neerlandés", Vietnamese: "Vietnamita", Indonesian: "Indonesio", Danish: "Danés", Finnish: "Finés", Norwegian: "Noruego",
    Romanian: "Rumano", Greek: "Griego", Bulgarian: "Búlgaro", Arabic: "Árabe" };
  const hwsName = (n) => (EN ? n : HWS_ES[n] || n.replace(/ 64 bit$/, "").replace(/ Laptop GPU$/, " (portátil)")).replace(/ 64 bit$/, "");
  const hwsRows = () => ((state.hws && state.hws.cats[state.hwsCat]) || []);
  const sgn = (v) => `${v > 0 ? "+" : v < 0 ? "−" : "±"}${NF2.format(Math.abs(v))}`;
  const PC = EN ? "%" : " %";
  const NF2 = new Intl.NumberFormat(LOC, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  function hwsMonth() {
    const [y, m] = state.hws.month.split("-").map(Number);
    return `${MONTHS[m - 1]}${L(" de ", " ")}${y}`;
  }
  function renderHws() {
    const h = state.hws;
    if (!h) { emptyState("chartHws", L("Sin datos todavía", "No data yet"), ""); return; }
    const c = css(), col = c.brand.steam || c.series[0];
    const ordinal = state.hwsCat === "ram" || state.hwsCat === "vram";
    let rows = hwsRows();
    if (ordinal) rows = rows.filter((r) => r.pct >= 0.3);
    $("#hwsSub").textContent = L(`Encuesta de hardware y software de Valve de ${hwsMonth()}: qué tarjeta de video, memoria, sistema e idioma usan.`,
      `Valve's hardware and software survey for ${hwsMonth()}: which graphics card, memory, system and language they use.`);
    const o = h.os_totals, part = (k, n) => (o[k] ? `${n} ${NF2.format(o[k][0])}${PC} (${sgn(o[k][1])})` : "");
    const es = (h.cats.lang || []).filter((r) => r.name.startsWith("Spanish")).reduce((a, r) => a + r.pct, 0);
    $("#hwsOs").textContent = L(`Sistema: ${[part("Windows", "Windows"), part("Linux", "Linux"), part("macOS", "macOS")].filter(Boolean).join(" · ")}. En español juega el ${NF2.format(es)}${PC} de la muestra.`,
      `System: ${[part("Windows", "Windows"), part("Linux", "Linux"), part("macOS", "macOS")].filter(Boolean).join(" · ")}. ${NF2.format(es)}% of the sample plays in Spanish.`);
    const ch = chart("chartHws");
    document.getElementById("chartHws").style.height = `${Math.max(220, rows.length * 26 + 50)}px`;
    ch.resize();
    ch.setOption({
      animationDuration: 500,
      grid: { left: 8, right: 64, top: 8, bottom: 28, containLabel: true },
      tooltip: { ...baseTooltip(c), trigger: "item", formatter: (p) => {
        const r = rows[p.dataIndex];
        return `<div style="font-weight:700;margin-bottom:4px">${esc(hwsName(r.name))}</div>` + tipRow(col, L("Usuarios", "Users"), `${NF2.format(r.pct)}${PC}`) +
          tipRow(null, L("Cambio en el mes", "Monthly change"), `${sgn(r.change)} ${L("puntos", "pts")}`);
      } },
      xAxis: valAxis(c, (v) => `${v}${PC}`),
      yAxis: catAxis(c, rows.map((r) => hwsName(r.name)), narrow() ? 130 : 230),
      series: [{ type: "bar", data: rows.map((r) => r.pct), barWidth: "62%", itemStyle: { color: col, borderRadius: [0, 4, 4, 0] },
        label: { show: true, position: "right", color: c.ink2, fontFamily: c.font, fontSize: 12, formatter: (p) => `${NF2.format(p.value)}${PC}` } }],
    }, true);
  }

  // ---------- Famitsu ----------
  function renderFamitsu() {
    const f = state.plat && state.plat.famitsu;
    if (!f) return;
    $("#famSub").textContent = L(`Los 5 juegos más vendidos en tiendas de Japón del ${dLong(f.week_start)} al ${dLong(f.week_end)}, según Famitsu.`,
      `The 5 best-selling games in Japanese stores from ${dLong(f.week_start)} to ${dLong(f.week_end)}, according to Famitsu.`);
    $("#famTable").innerHTML = `<table><thead><tr><th class="num">#</th><th>${L("Juego", "Game")}</th><th>${L("Consola", "Console")}</th><th class="num">${L("Vendidos en la semana", "Sold this week")}</th><th class="num">${L("Total en Japón", "Total in Japan")}</th><th>${L("Salió", "Released")}</th></tr></thead><tbody>` +
      f.top.map((r, i) => `<tr><td class="num">${i + 1}</td><td>${gl(r.name)}${r.name_ja !== r.name ? `<br><span lang="ja" class="muted">${esc(r.name_ja)}</span>` : ""}</td><td>${esc(r.platform)}</td>` +
        `<td class="num">${NF.format(r.week)}</td><td class="num">${NF.format(r.total)}</td><td>${dLong(r.release)}</td></tr>`).join("") + "</tbody></table>";
  }

  // ---------- Twitch e IGDB (las tarjetas se muestran solo con datos) ----------
  const showNeeds = (key, on) => document.querySelectorAll(`[data-needs="${key}"]`).forEach((el) => { el.hidden = !on; });
  const twRows = () => {
    const t = state.twitch;
    if (!t || !t.games) return [];
    const k = state.twMode === "avg" ? "avg_7d" : "viewers";
    return t.games.filter((g) => g[k]).slice().sort((a, b) => b[k] - a[k]).map((g) => ({ ...g, v: g[k] }));
  };
  function renderTwitch() {
    const t = state.twitch;
    showNeeds("twitch", !!(t && t.games && t.games.length));
    if (!t || !t.games || !t.games.length) return;
    const c = css(), col = "#9146FF", rows = twRows();
    const tot = t.games.reduce((a, g) => a + g.viewers, 0), es = t.games.reduce((a, g) => a + (g.es_viewers || 0), 0);
    $("#twSub").textContent = L(`Espectadores de los juegos más vistos en Twitch. Medición de ${timeAgo(t.updated)}.`,
      `Viewers of the most watched games on Twitch. Measured ${timeAgo(t.updated)}.`);
    $("#twEs").textContent = tot ? L(`De los ${NF.format(tot)} espectadores medidos, ${NC1.format(es / tot * 100)} % ven transmisiones en español.`,
      `Of the ${NF.format(tot)} viewers measured, ${NC1.format(es / tot * 100)}% watch Spanish-language streams.`) : "";
    const ch = chart("chartTwitch");
    document.getElementById("chartTwitch").style.height = `${Math.max(220, rows.length * 28 + 50)}px`;
    ch.resize();
    ch.setOption({
      animationDuration: 500,
      grid: { left: 8, right: 64, top: 8, bottom: 28, containLabel: true },
      tooltip: { ...baseTooltip(c), trigger: "item", formatter: (p) => {
        const r = rows[p.dataIndex];
        return `<div style="font-weight:700;margin-bottom:4px">${esc(r.name)}</div>` +
          tipRow(col, L("Espectadores ahora", "Viewers now"), NF.format(r.viewers)) +
          (r.avg_7d ? tipRow(null, L("Promedio de 7 días", "7-day average"), NF.format(r.avg_7d)) : "") +
          tipRow(null, L("Transmisiones medidas", "Streams measured"), NF.format(r.streams)) +
          tipRow(null, L("En español", "In Spanish"), r.viewers ? `${NC1.format((r.es_viewers || 0) / r.viewers * 100)} %` : "—");
      } },
      xAxis: valAxis(c, (v) => NC.format(v)),
      yAxis: catAxis(c, rows.map((r) => r.name), narrow() ? 130 : 220),
      series: [{ type: "bar", data: rows.map((r) => r.v), barWidth: "62%", itemStyle: { color: col, borderRadius: [0, 4, 4, 0] },
        label: { show: true, position: "right", color: c.ink2, fontFamily: c.font, fontSize: 12, formatter: (p) => NC.format(p.value) } }],
    }, true);
  }
  function renderIgdb() {
    const g = state.igdb;
    const ok = !!(g && ((g.upcoming && g.upcoming.length) || (g.want && g.want.length)));
    showNeeds("igdb", ok);
    if (!ok) return;
    const link = (x) => x.slug ? `<a href="https://www.igdb.com/games/${encodeURIComponent(x.slug)}" target="_blank" rel="noopener">${esc(x.name)}</a>` : esc(x.name);
    const day = (ts) => ts ? new Date(ts * 1000).toLocaleDateString(LOC, { day: "numeric", month: "short", timeZone: "UTC" }) : "";
    const empty = `<li class="empty"><span class="nm">${L("Sin datos.", "No data.")}</span></li>`;
    $("#igdbUp").innerHTML = (g.upcoming || []).map((x, i) => `<li><span class="pos">${i + 1}</span><span class="nm" title="${esc(x.name)}">${link(x)}</span>` +
      `<span class="tag" title="${esc((x.platforms || []).join(", "))}">${day(x.date)}</span></li>`).join("") || empty;
    $("#igdbWant").innerHTML = (g.want || []).map((x, i) => `<li><span class="pos">${i + 1}</span><span class="nm" title="${esc(x.name)}">${link(x)}</span>` +
      `<span class="tag">${x.release ? new Date(x.release * 1000).getUTCFullYear() : L("Sin fecha", "TBA")}</span></li>`).join("") || empty;
  }

  // ---------- Fortnite ----------
  function renderFortnite() {
    const f = state.fortnite;
    if (!f || !f.history || f.history.length < 2) { emptyState("chartFortnite", L("Sin datos todavía", "No data yet"), ""); return; }
    const c = css(), col = c.brand.epic;
    const H = (ts) => new Date(ts * 1000);
    $("#fnSub").textContent = L(
      `${NF.format(f.in_match)} jugadores en partida y ${NF.format(f.in_client)} con el juego abierto (máximo de la hora de ${DT.format(H(f.updated))}). ` +
      `Pico de 24 h: ${NF.format(f.peak_24h)} · máximo registrado: ${NF.format(f.record)} (${DT.format(H(f.record_ts))}).`,
      `${NF.format(f.in_match)} players in a match and ${NF.format(f.in_client)} in the game (peak of the hour starting ${DT.format(H(f.updated))}). ` +
      `24-hour peak: ${NF.format(f.peak_24h)} · highest recorded: ${NF.format(f.record)} (${DT.format(H(f.record_ts))}).`);
    const top = state.steam && state.steam.games.filter((g) => g.current != null).sort((a, b) => b.current - a.current)[0];
    $("#fnVs").textContent = top ? L(
      `Para comparar: el juego más jugado de Steam ahora, ${top.name}, tiene ${NF.format(top.current)} jugadores; Fortnite en partida tiene ${NC1.format(f.in_match / top.current)} veces más.`,
      `For comparison: Steam's most played game right now, ${top.name}, has ${NF.format(top.current)} players; Fortnite in a match has ${NC1.format(f.in_match / top.current)} times as many.`) : "";
    const ch = chart("chartFortnite");
    ch.setOption({
      animationDuration: 500,
      grid: { left: 8, right: 16, top: 36, bottom: 8, containLabel: true },
      legend: { top: 0, left: 0, icon: "roundRect", itemWidth: 18, itemHeight: 3, textStyle: { color: c.ink2, fontFamily: c.font, fontSize: 12 } },
      tooltip: { ...baseTooltip(c), trigger: "axis", axisPointer: { type: "line", lineStyle: { color: c.axis, width: 1 } },
        formatter: (ps) => `<div style="color:${c.ink2};margin-bottom:4px">${DT.format(new Date(ps[0].value[0]))}</div>` +
          ps.map((p) => tipRow(p.seriesIndex ? null : col, p.seriesName, NF.format(p.value[1]))).join("") },
      xAxis: { type: "time", axisLabel: { color: c.ink3, fontFamily: c.font, fontSize: 11.5, hideOverlap: true },
        axisLine: { lineStyle: { color: c.axis } }, axisTick: { show: false }, splitLine: { show: false } },
      yAxis: { ...valAxis(c, (v) => `${NC1.format(v / 1e6)} M`) },
      series: [
        { name: L("En partida", "In a match"), type: "line", showSymbol: false, smooth: 0.2, lineStyle: { width: 2, color: col },
          itemStyle: { color: col, borderColor: c.surface, borderWidth: 2 }, areaStyle: { color: col, opacity: 0.08 },
          data: f.history.map((r) => [r[0] * 1000, r[1]]) },
        { name: L("Con el juego abierto", "In the game"), type: "line", showSymbol: false, smooth: 0.2, lineStyle: { width: 2, type: [5, 4], color: c.ink3 },
          itemStyle: { color: c.ink3, borderColor: c.surface, borderWidth: 2 },
          data: f.history.filter((r) => r[2] != null).map((r) => [r[0] * 1000, r[2]]) },
      ],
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
    $("#xboxFoot").innerHTML = L(
      `Fuente: comunicados de resultados de Microsoft ante la SEC (<a href="${rows.at(-1).source}" target="_blank" rel="noopener">último</a>). ` +
      `En ${quarterMonths(rl.end)} los ingresos totales de Xbox fueron ${NF.format(rl.usd_millions)} millones de dólares (${NF.format(rl.prev_usd_millions)} un año antes). ` +
      "Los dos primeros trimestres suben por la compra de Activision Blizzard.",
      `Source: Microsoft earnings releases filed with the SEC (<a href="${rows.at(-1).source}" target="_blank" rel="noopener">latest</a>). ` +
      `In ${quarterMonths(rl.end)} total Xbox revenue was $${NF.format(rl.usd_millions)} million ($${NF.format(rl.prev_usd_millions)} million a year earlier). ` +
      "The first two quarters are boosted by the Activision Blizzard acquisition.");
    const est = x.estimates, xs = state.plat.hardware.find((h) => h.id === "xsx");
    const link = (u, t) => `<a href="${u}" target="_blank" rel="noopener">${esc(t)}</a>`;
    $("#xboxEst").innerHTML =
      `<div class="est"><div class="est-k">${L("Consolas Series X|S vendidas", "Series X|S consoles sold")}</div><div class="est-v">≈ ${NC1.format(xs.units)} M</div>` +
        `<div class="est-n">${xs.estimate_sources.map((e) => `${link(e.url, e.who)}: ${esc(e.value)}`).join(" · ")}</div></div>` +
      `<div class="est"><div class="est-k">${L("Suscriptores de Game Pass", "Game Pass subscribers")}</div><div class="est-v">${est.game_pass.map((g) => esc(g.label)).join(" → ")}</div>` +
        `<div class="est-n">${est.game_pass.map((g) => `${link(g.url, g.kind === "official" ? L("Oficial", "Official") : L("Reportado", "Reported"))} (${ym(g.as_of)}): ${esc(tx(g, "who"))}. ${esc(tx(g, "note"))}`).join("<br>")}</div></div>` +
      `<div class="est"><div class="est-k">${L("Usuarios activos", "Active users")}</div><div class="est-v">${L("Sin dato", "No data")}</div><div class="est-n">${esc(tx(est.users, "note"))}</div></div>`;
    const ch = chart("chartXbox");
    ch.setOption({
      animationDuration: 500,
      grid: { left: 8, right: 8, top: 24, bottom: 8, containLabel: true },
      tooltip: { ...baseTooltip(c), trigger: "item", formatter: (p) => {
        const r = rows[p.dataIndex];
        return `<div style="font-weight:700;margin-bottom:4px">${quarterMonths(r.end)} <span style="color:${c.ink2};font-weight:400">(${L(r.quarter.replace("AF", "año fiscal "), r.quarter.replace("AF", "fiscal year ").replace(" T", " Q"))})</span></div>` +
          tipRow(r.pct >= 0 ? c.brand.xbox : c.neg, L("Vs. año anterior", "Vs. a year earlier"), pctTxt(r.pct)) +
          (r.pct_cc != null ? tipRow(null, L("A tipo de cambio constante", "In constant currency"), pctTxt(r.pct_cc)) : "") +
          (r.note ? `<div style="color:${c.ink2};margin-top:4px">${esc(tx(r, "note"))}</div>` : "");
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
  const moveTag = (it) => it.last_week_rank == null ? `<span class="tag tag-soon">${L("Nuevo", "New")}</span>`
    : it.last_week_rank > it.rank ? `<span class="mv up">▲ ${it.last_week_rank - it.rank}</span>`
    : it.last_week_rank < it.rank ? `<span class="mv down">▼ ${it.rank - it.last_week_rank}</span>` : '<span class="mv">=</span>';
  function renderSellers() {
    const key = { global: "steam_top_sellers", us: "steam_top_sellers_us", es: "steam_top_sellers_es" }[state.sellRegion];
    const t = state.stores && (state.stores[key] || state.stores.steam_top_sellers);
    if (!t) { $("#sellList").innerHTML = `<li><span></span><span class="nm">${L("Corre el recolector para traer los más vendidos de Steam.", "Run the collector to fetch Steam top sellers.")}</span><span></span></li>`; return; }
    const ini = new Date(t.week_start * 1000), fin = new Date((t.week_start + 6 * 86400) * 1000);
    const dm = new Intl.DateTimeFormat(LOC, { day: "numeric", month: "short", timeZone: "UTC" });
    const where = { global: L("en todo el mundo", "worldwide"), us: L("en EE.UU.", "in the US"), es: L("en España", "in Spain") }[state.sellRegion];
    $("#sellSub").textContent = L(`Juegos que más dinero hicieron en Steam ${where} del ${dm.format(ini)} al ${dm.format(fin)}, con su cambio frente a la semana anterior.`,
      `Games that made the most money on Steam ${where} from ${dm.format(ini)} to ${dm.format(fin)}, with their change from the previous week.`);
    $("#sellList").innerHTML = t.items.slice(0, 20).map((it) =>
      `<li><span class="pos">${it.rank}</span><span class="nm" title="${esc(it.name)}">${gl(it.name)}${it.free ? ` <span class="tag">${L("Gratis", "Free")}</span>` : ""}</span>${moveTag(it)}</li>`).join("");
  }
  function renderDeals() {
    const p = state.prices, el = $("#dealList");
    if (!el) return;
    if (!p || !p.mx) { el.innerHTML = `<li><span></span><span class="nm">${L("Corre el recolector para traer los precios de Steam.", "Run the collector to fetch Steam prices.")}</span><span></span></li>`; return; }
    // Pesos con «$» en español y «MX$» en inglés; dólares siempre como «US$» para no confundirlos.
    const mxn = new Intl.NumberFormat(LOC, { style: "currency", currency: "MXN", currencyDisplay: EN ? "symbol" : "narrowSymbol" });
    const n2 = new Intl.NumberFormat(LOC, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const usd = { format: (v) => `US$${n2.format(v)}` };
    const us = (p.us && p.us.prices) || {};
    const rows = Object.entries(p.mx.prices).filter(([, v]) => v[2] > 0)
      .map(([a, v]) => ({ a, name: (p.names || {})[a], ini: v[0], fin: v[1], off: v[2], us: us[a] }))
      .filter((r) => r.name).sort((x, y) => y.off - x.off || y.ini - x.ini).slice(0, 20);
    $("#dealSub").textContent = L(`Juegos populares con descuento en Steam México, con su precio en pesos y en dólares. Precios de ${timeAgo(p.fetched_at)}.`,
      `Popular games on sale in the Steam Mexico store, priced in pesos and US dollars. Prices from ${timeAgo(p.fetched_at)}.`);
    el.innerHTML = rows.length ? rows.map((r) =>
      `<li><span class="pos off">−${r.off}%</span><span class="nm" title="${esc(r.name)}">${gl(r.name)}</span>` +
      `<span class="price"><s>${mxn.format(r.ini)}</s> <b>${mxn.format(r.fin)}</b>${r.us ? ` <span class="usd">(${usd.format(r.us[1])})</span>` : ""}</span></li>`).join("")
      : `<li><span></span><span class="nm">${L("Hoy no hay descuentos en los juegos que sigue Ludoradar.", "No discounts today on the games Ludoradar tracks.")}</span><span></span></li>`;
  }
  const NODATE = () => `<span class="tag">${L("Sin fecha", "No date")}</span>`;
  const relTag = (txt) => !txt || /to be announced|coming soon/i.test(txt) ? NODATE() : `<span class="tag tag-soon">${esc(txt)}</span>`;
  function renderWish() {
    const xb = state.xbox, sw = state.stores && state.stores.steam_wishlist, N = 15;
    $("#wishSteamDate").textContent = sw ? L(`Captura de ${timeAgo(sw.fetched_at)}`, `Captured ${timeAgo(sw.fetched_at)}`) : "";
    $("#wishSteam").innerHTML = sw ? sw.items.slice(0, N).map((it) =>
      `<li><span class="pos">${it.rank}</span><span class="nm" title="${esc(it.name)}">${gl(it.name)}</span>${relTag(it.release)}</li>`).join("")
      : `<li><span></span><span class="nm">${L("Corre el recolector.", "Run the collector.")}</span><span></span></li>`;
    if (xb && xb.most_wishlisted) {
      $("#wishXboxDate").textContent = L(`Captura de ${timeAgo(xb.generated_at)}`, `Captured ${timeAgo(xb.generated_at)}`);
      $("#wishList").innerHTML = xb.most_wishlisted.items.slice(0, N).map((it) => {
        // Xbox no da fecha de algunos juegos ya lanzados (GTA VI, Forza Horizon 6): sin fecha no se sabe, así que no se etiqueta
        const tag = it.upcoming ? `<span class="tag tag-soon">${dLong(it.release_date)}</span>` : "<span></span>";
        return `<li><span class="pos">${it.rank}</span><span class="nm" title="${esc(it.title)}">${gl(it.name)}</span>${tag}</li>`;
      }).join("");
    } else $("#wishList").innerHTML = `<li><span></span><span class="nm">${L("Corre el recolector.", "Run the collector.")}</span><span></span></li>`;
    if (sw && xb && xb.most_wishlisted) {
      const xm = new Map(xb.most_wishlisted.items.map((x) => [norm(x.name), x.rank]));
      const both = sw.items.filter((x) => xm.has(norm(x.name))).slice(0, 10);
      $("#wishOverlap").innerHTML = both.length ? `<span class="mark">◆</span> ${L("Deseados en las dos tiendas", "Wishlisted on both stores")}: ${both.map((x) => `<b>${esc(x.name)}</b> (Steam #${x.rank}, Xbox #${xm.get(norm(x.name))})`).join(", ")}.` : "";
    }
  }
  function renderEpic() {
    const e = state.stores && state.stores.epic_free;
    if (!e) { $("#epicFree").innerHTML = `<p class="sub">${L("Corre el recolector para traer la promoción de Epic.", "Run the collector to fetch the Epic promotion.")}</p>`; return; }
    const dm = new Intl.DateTimeFormat(LOC, { day: "numeric", month: "long", hour: "numeric", minute: "2-digit" });
    const card = (label, list, when) => `<div class="epic"><div class="est-k">${label}</div>` +
      (list.length ? list.map((g) => `<div class="epic-name">${safeUrl(g.url) ? `<a href="${safeUrl(g.url)}" target="_blank" rel="noopener">${esc(g.name)}</a>` : esc(EN && g.name === "Juego sorpresa" ? "Mystery game" : g.name)}</div><div class="est-n">${when(g)}</div>`).join("")
        : `<div class="est-n">${L("Sin promoción anunciada.", "No promotion announced.")}</div>`) + "</div>";
    $("#epicFree").innerHTML = card(L("Gratis ahora", "Free now"), e.current, (g) => L(`Hasta el ${dm.format(new Date(g.end))}`, `Until ${dm.format(new Date(g.end))}`)) +
      card(L("La próxima semana", "Next week"), e.upcoming, (g) => L(`Del ${dm.format(new Date(g.start))} al ${dm.format(new Date(g.end))}`, `From ${dm.format(new Date(g.start))} to ${dm.format(new Date(g.end))}`));
  }

  // ---------- Datos atrasados ----------
  // Fuentes automáticas: si la última captura es más vieja que esto, algo dejó de funcionar.
  // El horario de GitHub Actions se pide cada hora, pero GitHub lo corre con retrasos (en la
  // práctica, unas pocas veces al día), así que el aviso solo salta si pasa un día entero.
  const STALE_HOURS = 24;
  function renderStale() {
    const now = Date.now() / 1000, out = [];
    const chk = (name, ts, href) => { if (ts && now - ts > STALE_HOURS * 3600) out.push(`<a href="${href}">${name}</a> (${timeAgo(ts)})`); };
    if (state.steam) chk(L("Steam en vivo", "Steam live"), state.steam.generated_at, "#online");
    if (state.xbox) chk(L("Tienda Xbox", "Xbox Store"), state.xbox.generated_at, "#populares");
    const st = state.stores || {};
    if (st.steam_top_sellers) chk(L("Steam más vendidos", "Steam top sellers"), st.steam_top_sellers.fetched_at, "#vendidos");
    if (st.steam_wishlist) chk(L("Steam más deseados", "Steam most wishlisted"), st.steam_wishlist.fetched_at, "#deseados");
    if (st.epic_free) chk(L("Epic gratis", "Epic free"), st.epic_free.fetched_at, "#epic");
    // Arriba de la portada: qué tan reciente es la última captura automática.
    const stamps = [state.steam && state.steam.generated_at, state.xbox && state.xbox.generated_at,
      st.steam_top_sellers && st.steam_top_sellers.fetched_at].filter(Boolean);
    const fresh = $("#freshness");
    if (fresh && stamps.length) fresh.textContent = L(`última captura ${timeAgo(Math.max(...stamps))}`, `last update ${timeAgo(Math.max(...stamps))}`);
    const el = $("#stale");
    el.hidden = !out.length;
    el.innerHTML = out.length ? L(`<b>Datos atrasados:</b> ${out.join(", ")}. El recolector no ha corrido o una tienda cambió su página.`,
      `<b>Stale data:</b> ${out.join(", ")}. The collector hasn't run or a store changed its page.`) : "";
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
      cols.push({ key: "steam", platform: "Steam", metric: L("Más jugados ahora", "Most played now"), date: `${L("Jugadores conectados", "Players online")} · ${timeAgo(state.steam.generated_at)}`,
        items: g.slice(0, n).map((x) => ({ name: x.name, val: `${NC.format(x.current)}` })), all: g.slice(0, 30).map((x, i) => ({ name: x.name, pos: `#${i + 1}` })),
        src: '<a href="https://store.steampowered.com/charts/mostplayed" target="_blank" rel="noopener">Steam</a>' });
    }
    if (state.plat) {
      const ps = state.plat.ps_store, cat = ps.categories.find((x) => x.id === "ps5");
      const list = cat[state.psRegion];
      const short = { ps5: "PS5", ps4: "PS4", psvr2: "PS VR2", f2p: L("gratuitos", "free-to-play") };
      const allPs = ps.categories.flatMap((x) => x[state.psRegion].map((nm, i) => ({ name: nm, pos: `${short[x.id]} #${i + 1}` })));
      cols.push({ key: "ps", platform: "PlayStation Store · PS5", metric: `${L("Más descargados", "Most downloaded")} · ${state.psRegion === "us" ? L("EE.UU./Canadá", "US/Canada") : L("Europa", "Europe")}`,
        date: `${ym(ps.month)[0].toUpperCase() + ym(ps.month).slice(1)} · ${L("sin cifras", "no figures")}`,
        items: list.slice(0, n).map((x) => ({ name: x, val: "" })), all: allPs,
        src: `<a href="${ps.source}" target="_blank" rel="noopener">PlayStation Blog</a>` });
    }
    if (state.xbox && state.xbox.most_popular) {
      const xi = state.xbox.most_popular.items;
      cols.push({ key: "xbox", platform: L("Tienda Xbox · Series X|S", "Xbox Store · Series X|S"), metric: L("Más populares ahora · EE.UU.", "Most popular now · US"), date: L(`Sin cifras · captura de ${timeAgo(state.xbox.generated_at)}`, `No figures · captured ${timeAgo(state.xbox.generated_at)}`),
        items: xi.slice(0, n).map((x) => ({ name: x.name, val: "" })), all: xi.map((x) => ({ name: x.name, pos: `#${x.rank}` })),
        src: `<a href="${safeUrl(state.xbox.most_popular.url)}" target="_blank" rel="noopener">xbox.com</a>` });
    }
    if (state.nin) {
      ["switch2", "switch"].forEach((id) => {
        const p = state.nin.platforms.find((x) => x.id === id);
        cols.push({ key: id, wide: true, platform: p.name, metric: L("Más vendidos (acumulado)", "Best sellers (lifetime)"), date: L(`Millones · al ${dLong(p.as_of)}`, `Millions · as of ${dLong(p.as_of)}`),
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
        <div class="col-src">${L("Fuente", "Source")}: ${c.src}</div>
      </div>`).join("");
    if (stores.length < 2) { $("#overlap").innerHTML = ""; return; }
    const desc = (e) => `<b>${esc(e.name)}</b> (${STORE_KEYS.filter((k) => k in e.ranks).map((k) => `${STORE_NAME[k]} ${e.ranks[k]}`).join(", ")})`;
    $("#overlap").innerHTML = multi.length
      ? L(`<span class="mark">◆</span> Arriba en más de una tienda a la vez (top 30 de Steam, todos los rankings de PS Store en ${state.psRegion === "us" ? "EE.UU./Canadá" : "Europa"} y los populares de Xbox): ${multi.slice(0, 12).map(desc).join(", ")}.`,
          `<span class="mark">◆</span> Near the top of more than one store at once (Steam top 30, every PS Store ranking in ${state.psRegion === "us" ? "US/Canada" : "Europe"} and Xbox's most popular): ${multi.slice(0, 12).map(desc).join(", ")}.`)
      : L("Ningún juego aparece arriba en más de una tienda.", "No game is near the top of more than one store.");
  }

  // ---------- Usuarios conectados a Steam ----------
  function renderOnline() {
    const on = state.steam && state.steam.online;
    if (!on || !on.history || on.history.length < 2) {
      emptyState("chartOnline", L("Sin datos todavía", "No data yet"), L(" Corre el recolector para traer la serie de Steam.", " Run the collector to fetch the Steam series."));
      return;
    }
    const c = css();
    const first = on.history[0][0];
    const top = on.history.reduce((m, p) => (p[1] > m[1] ? p : m), on.history[0]);
    $("#onlineSub").textContent = L(`Toda la plataforma, cada 30 minutos. Desde ${DT.format(new Date(first * 1000))} · máximo registrado por Ludoradar: ${NF.format(top[1])} (${DT.format(new Date(top[0] * 1000))}) · pico reportado por Steam: ${NF.format(on.peak_72h)}`,
      `The whole platform, every 30 minutes. Since ${DT.format(new Date(first * 1000))} · highest recorded by Ludoradar: ${NF.format(top[1])} (${DT.format(new Date(top[0] * 1000))}) · peak reported by Steam: ${NF.format(on.peak_72h)}`);
    const ch = chart("chartOnline");
    ch.setOption({
      animationDuration: 500,
      grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
      tooltip: { ...baseTooltip(c), trigger: "axis", axisPointer: { type: "line", lineStyle: { color: c.axis, width: 1 } },
        formatter: (ps) => `<div style="color:${c.ink2};margin-bottom:4px">${DT.format(new Date(ps[0].value[0]))}</div>` + tipRow(c.brand.steam, L("Conectados", "Online"), NF.format(ps[0].value[1])) },
      xAxis: { type: "time", axisLabel: { color: c.ink3, fontFamily: c.font, fontSize: 11.5, hideOverlap: true },
        axisLine: { lineStyle: { color: c.axis } }, axisTick: { show: false }, splitLine: { show: false } },
      yAxis: { ...valAxis(c, (v) => `${NC1.format(v / 1e6)} M`), scale: true },
      series: [{ type: "line", showSymbol: false, smooth: 0.2, lineStyle: { width: 2, color: c.brand.steam }, itemStyle: { color: c.brand.steam, borderColor: c.surface, borderWidth: 2 },
        areaStyle: { color: c.brand.steam, opacity: 0.08 },
        markPoint: { symbol: "circle", symbolSize: 8, itemStyle: { color: c.brand.steam, borderColor: c.surface, borderWidth: 2 },
          label: { show: true, position: "top", distance: 6, color: c.ink2, fontFamily: c.font, fontSize: 11.5, formatter: () => `${L("Máximo", "High")} ${NC1.format(top[1] / 1e6)} M` },
          data: [{ coord: [top[0] * 1000, top[1]] }] },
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
      ? L(`Jugadores conectados ${timeAgo(state.steam.generated_at)}.`, `Players online ${timeAgo(state.steam.generated_at)}.`) +
        (noCount.length ? L(` Steam no publica el conteo en vivo de ${noCount.join(", ")}; ve «Pico reportado».`, ` Steam doesn't publish a live count for ${noCount.join(", ")}; see “Reported peak”.`) : "")
      : L(`Máximo de jugadores simultáneos que reporta Steam en su corte del ${corte()}.`, `Peak concurrent players reported by Steam in its ${corte()} snapshot.`);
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
            tipRow(null, L("Puesto en Steam", "Steam rank"), `#${g.rank}`) +
            tipRow(key === "current" ? c.brand.steam : null, L("Jugadores ahora", "Players now"), g.current != null ? NF.format(g.current) : "—") +
            tipRow(key === "peak_today" ? c.brand.steam : null, L(`Pico (corte ${corte()})`, `Peak (${corte()})`), NF.format(g.peak_today)) +
            tipRow(null, L("Vs. semana anterior", "Vs. previous week"), d != null ? (d === 0 ? "=" : d > 0 ? `▲ ${d}` : `▼ ${-d}`) : L("Nuevo", "New"));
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
      `<button type="button" class="chip" data-remove="${a}" aria-label="${L("Quitar", "Remove")} ${esc(byId.get(a).name)}">` +
      `<span class="dot" style="background:${c.series[slotFor(a)]}"></span>${esc(byId.get(a).name)}<span class="x" aria-hidden="true">×</span></button>`).join("");
    const sel = $("#histAdd");
    const full = state.histSel.length >= MAX_SERIES;
    sel.disabled = full;
    sel.innerHTML = `<option value="">${full ? L(`Máximo ${MAX_SERIES} juegos`, `Up to ${MAX_SERIES} games`) : L("+ Agregar juego", "+ Add game")}</option>` +
      histGames().filter((g) => !state.histSel.includes(g.appid))
        .map((g) => `<option value="${g.appid}">#${g.rank} ${esc(g.name)}</option>`).join("");
  }
  function renderHist() {
    const s = state.steam;
    renderHistControls();
    const since = s.history_since;
    $("#histSub").textContent = L(`Historial desde ${DT.format(new Date(since * 1000))} · ${NF.format(s.snapshots)} capturas.`,
      `History since ${DT.format(new Date(since * 1000))} · ${NF.format(s.snapshots)} snapshots.`);
    if (s.snapshots < 2) {
      emptyState("chartHist", L("El historial empieza hoy", "History starts today"),
        L(" Hay una sola captura. Deja corriendo el recolector y aquí aparecerán las líneas por día.", " There is only one snapshot. Keep the collector running and the daily lines will appear here."));
      return;
    }
    if (!state.histSel.length) {
      emptyState("chartHist", L("Elige un juego", "Pick a game"), L(" Usa «+ Agregar juego» para ver su curva de jugadores.", " Use “+ Add game” to see its player curve."));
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
    if (!rows.length) { emptyState("chartRank", L("Sin cambios", "No changes"), L(" Ningún juego cambió de puesto esta semana.", " No game changed rank this week.")); return; }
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
            tipRow(null, L("Puesto ahora", "Rank now"), `#${g.rank}`) +
            tipRow(null, L("Semana anterior", "Previous week"), `#${g.last_week_rank}`) +
            tipRow(g.d > 0 ? c.pos : c.neg, g.d > 0 ? L("Subió", "Up") : L("Bajó", "Down"), L(`${Math.abs(g.d)} puestos`, `${Math.abs(g.d)} places`));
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
    const tabs = [{ id: "all", name: L("Todas", "All") }, ...state.nin.platforms.map((p) => ({ id: p.id, name: p.name.replace("Nintendo ", "") }))];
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
      ? L("Los 15 juegos más vendidos de Nintendo entre todas sus consolas, en millones de unidades.", "Nintendo's 15 best-selling games across all its consoles, in millions of units.")
      : L(`${cur.name}: millones de unidades vendidas en el mundo, al ${D.format(new Date(cur.as_of + "T12:00:00"))}.`, `${cur.name}: millions of units sold worldwide, as of ${D.format(new Date(cur.as_of + "T12:00:00"))}.`);
    $("#ninFoot").innerHTML = L(`Fuente: <a href="${esc(state.nin.source)}" target="_blank" rel="noopener">${esc(state.nin.source_name)}</a>. Incluye versiones digitales y copias incluidas con consolas; solo juegos publicados por Nintendo.`,
      `Source: <a href="${esc(state.nin.source)}" target="_blank" rel="noopener">${esc(state.nin.source_name)}</a>. Includes digital versions and copies bundled with consoles; Nintendo-published games only.`);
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
            (r.note ? `<div style="color:${c.ink2};max-width:260px;white-space:normal;margin-top:4px">${esc(tx(r, "note"))}</div>` : "");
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
      return `<table><thead><tr><th>${L("Consola", "Console")}</th><th>${L("Empresa", "Company")}</th><th class="num">${L("Millones de unidades", "Million units")}</th><th>${L("Dato al", "As of")}</th></tr></thead><tbody>` +
        hwRows().map((h) => `<tr><td>${esc(h.name)}</td><td>${esc(h.company)}</td><td class="num">${hwLabel(h)}</td><td>${dLong(h.as_of)}${h.estimate ? L(" · estimado de ", " · estimate from ") + h.estimate_sources.map((e) => `${esc(e.who)} (${esc(e.value)})`).join(L(" y ", " and ")) : ""}</td></tr>`).join("") +
        "</tbody></table>";
    }
    if (id === "chartXbox") {
      return `<table><thead><tr><th>${L("Trimestre", "Quarter")}</th><th>${L("Año fiscal de Microsoft", "Microsoft fiscal year")}</th><th class="num">${L("Cambio vs. año anterior", "Change vs. a year earlier")}</th><th class="num">${L("Tipo de cambio constante", "Constant currency")}</th><th>${L("Nota", "Note")}</th></tr></thead><tbody>` +
        state.plat.xbox.content_services_yoy.rows.map((r) => `<tr><td>${quarterMonths(r.end)}</td><td>${L(r.quarter, r.quarter.replace("AF", "FY").replace(" T", " Q"))}</td><td class="num">${pctTxt(r.pct)}</td><td class="num">${r.pct_cc == null ? "—" : pctTxt(r.pct_cc)}</td><td>${esc(tx(r, "note") || "")}</td></tr>`).join("") + "</tbody></table>";
    }
    if (id === "chartLaunch") {
      const lc = state.plat.launch_curves;
      return `<table><thead><tr><th>${L("Consola", "Console")}</th><th>${L("Al", "As of")}</th><th class="num">${L("Meses a la venta", "Months on sale")}</th><th class="num">${L("Millones acumulados", "Cumulative millions")}</th></tr></thead><tbody>` +
        lc.series.flatMap((x) => x.points.map((pt) => `<tr><td>${esc(x.name)}</td><td>${dLong(pt[2])}</td><td class="num">${NC1.format(pt[0])}</td><td class="num">${NC2.format(pt[1])}</td></tr>`)).join("") + "</tbody></table>";
    }
    if (id === "chartFortnite") {
      return `<table><thead><tr><th>${L("Hora", "Hour")}</th><th class="num">${L("En partida", "In a match")}</th><th class="num">${L("Con el juego abierto", "In the game")}</th></tr></thead><tbody>` +
        state.fortnite.history.slice(-48).reverse().map((r) => `<tr><td>${DT.format(new Date(r[0] * 1000))}</td><td class="num">${NF.format(r[1])}</td><td class="num">${r[2] == null ? "—" : NF.format(r[2])}</td></tr>`).join("") + "</tbody></table>";
    }
    if (id === "chartTwitch") {
      return `<table><thead><tr><th>${L("Juego", "Game")}</th><th class="num">${L("Espectadores ahora", "Viewers now")}</th><th class="num">${L("Promedio de 7 días", "7-day average")}</th><th class="num">${L("Transmisiones", "Streams")}</th><th class="num">${L("En español", "In Spanish")}</th></tr></thead><tbody>` +
        twRows().map((r) => `<tr><td>${gl(r.name)}</td><td class="num">${NF.format(r.viewers)}</td><td class="num">${r.avg_7d ? NF.format(r.avg_7d) : "—"}</td><td class="num">${NF.format(r.streams)}</td><td class="num">${r.viewers ? NC1.format((r.es_viewers || 0) / r.viewers * 100) + (EN ? "%" : " %") : "—"}</td></tr>`).join("") + "</tbody></table>";
    }
    if (id === "chartHws") {
      return `<table><thead><tr><th>${L("Opción", "Option")}</th><th class="num">${L("Usuarios", "Users")}</th><th class="num">${L("Cambio en el mes (puntos)", "Monthly change (pts)")}</th></tr></thead><tbody>` +
        hwsRows().map((r) => `<tr><td>${esc(hwsName(r.name))}</td><td class="num">${NF2.format(r.pct)}${PC}</td><td class="num">${sgn(r.change)}</td></tr>`).join("") + "</tbody></table>";
    }
    if (id === "chartWiki") {
      const lang = state.wikiLang;
      return `<table><thead><tr><th>${L("Artículo", "Article")}</th><th class="num">${L("Visitas en 30 días", "Views in 30 days")}</th><th class="num">${L("Promedio diario", "Daily average")}</th><th class="num">${L("Último día", "Latest day")}</th></tr></thead><tbody>` +
        wikiRows().map((r) => `<tr><td><a href="${wikiUrl(lang, r.title)}" target="_blank" rel="noopener">${esc(r.name)}</a></td><td class="num">${NF.format(r.total)}</td><td class="num">${NF.format(Math.round(r.total / 30))}</td><td class="num">${NF.format(r.last)}</td></tr>`).join("") + "</tbody></table>";
    }
    if (id === "chartPs5q") {
      return L(`<table><thead><tr><th>Año fiscal</th><th class="num">T1 abr–jun</th><th class="num">T2 jul–sep</th><th class="num">T3 oct–dic</th><th class="num">T4 ene–mar</th></tr></thead><tbody>`,
        `<table><thead><tr><th>Fiscal year</th><th class="num">Q1 Apr–Jun</th><th class="num">Q2 Jul–Sep</th><th class="num">Q3 Oct–Dec</th><th class="num">Q4 Jan–Mar</th></tr></thead><tbody>`) +
        state.plat.ps5_quarterly.rows.map(([fy, qs]) => `<tr><td>${fy}</td>${qs.map((v) => `<td class="num">${v == null ? "—" : NC1.format(v)}</td>`).join("")}</tr>`).join("") + "</tbody></table>";
    }
    if (id === "chartNow") {
      const rows = state.steam.games.slice(0, 30);
      return `<table><thead><tr><th class="num">${L("Puesto", "Rank")}</th><th>${L("Juego", "Game")}</th><th class="num">${L("Jugadores ahora", "Players now")}</th><th class="num">${L("Pico reportado", "Reported peak")}</th><th class="num">${L("Semana anterior", "Previous week")}</th></tr></thead><tbody>` +
        rows.map((g) => `<tr><td class="num">${g.rank}</td><td>${gl(g.name)}</td><td class="num">${g.current != null ? NF.format(g.current) : "—"}</td><td class="num">${NF.format(g.peak_today)}</td><td class="num">${g.last_week_rank ? "#" + g.last_week_rank : L("Nuevo", "New")}</td></tr>`).join("") + "</tbody></table>";
    }
    if (id === "chartHist") {
      const byId = new Map(state.steam.games.map((g) => [g.appid, g]));
      return `<table><thead><tr><th>${L("Juego", "Game")}</th><th class="num">${L("Ahora", "Now")}</th><th class="num">${L("Máximo observado", "Highest observed")}</th><th>${L("Cuándo", "When")}</th></tr></thead><tbody>` +
        histGames().map((g) => `<tr><td>${gl(g.name)}</td><td class="num">${g.current != null ? NF.format(g.current) : "—"}</td><td class="num">${g.record != null ? NF.format(g.record) : "—"}</td><td>${g.record_ts ? DT.format(new Date(g.record_ts * 1000)) : "—"}</td></tr>`).join("") + "</tbody></table>";
    }
    if (id === "chartRank") {
      return `<table><thead><tr><th>${L("Juego", "Game")}</th><th class="num">${L("Puesto ahora", "Rank now")}</th><th class="num">${L("Semana anterior", "Previous week")}</th><th class="num">${L("Cambio", "Change")}</th></tr></thead><tbody>` +
        rankRows().map((g) => `<tr><td>${esc(g.name)}</td><td class="num">#${g.rank}</td><td class="num">#${g.last_week_rank}</td><td class="num">${g.d > 0 ? "+" : ""}${g.d}</td></tr>`).join("") + "</tbody></table>";
    }
    if (id === "chartNin") {
      return `<table><thead><tr><th>${L("Juego", "Game")}</th><th>${L("Consola", "Console")}</th><th class="num">${L("Millones de unidades", "Million units")}</th><th>${L("Nota", "Note")}</th></tr></thead><tbody>` +
        ninRows().map((r) => `<tr><td>${gl(r.name)}</td><td>${esc(r.platform)}</td><td class="num">${N2.format(r.units)}</td><td>${esc(tx(r, "note") || "")}</td></tr>`).join("") + "</tbody></table>";
    }
    return "";
  }
  function refreshOpenTables() {
    document.querySelectorAll(".table-wrap:not([hidden])").forEach((w) => { w.innerHTML = tableHtml(w.id.replace("table-", "")); });
  }

  // ---------- Render general ----------
  function renderAll() {
    renderKpis();
    if (state.plat) { renderHw(); renderPs5q(); renderLaunch(); renderXbox(); renderPublishers(); renderOfficialPrices(); renderFamitsu(); }
    if (state.stores) { renderSellers(); renderEpic(); }
    if (state.prices) renderDeals();
    if (state.fortnite) renderFortnite();
    if (state.interest) renderInterest();
    if (state.hws) renderHws();
    if (state.twitch) renderTwitch();
    renderWish();
    renderBoard();
    if (state.steam) { renderOnline(); renderNow(); renderHist(); renderRank(); }
    if (state.nin) { renderNinTabs(); renderNin(); }
    refreshOpenTables();
  }

  // Enlace a la página del juego (juego/<slug>/) si Ludoradar la generó
  const GAMES = new Map();
  function gl(name) {
    const slug = GAMES.get(norm(name));
    return slug ? `<a class="game-name" href="${GAME_DIR}/${slug}/">${esc(name)}</a>` : esc(name);
  }
  async function loadGames() {
    try {
      const r = await fetch(`${ROOT}data/games.json?t=${Date.now()}`, { cache: "no-store" });
      if (!r.ok) return;
      Object.entries(await r.json()).forEach(([k, v]) => GAMES.set(k, v));
      renderAll();
    } catch (_) { /* sin índice: los nombres quedan como texto */ }
  }
  function steamError(msg) {
    $("#kpis").innerHTML = "";
    renderKpis();
    ["chartOnline", "chartNow", "chartHist", "chartRank"].forEach((id) => emptyState(id, L("Sin datos de Steam", "No Steam data"), msg));
  }

  async function loadSteam(first) {
    try {
      const r = await fetch(`${ROOT}data/steam.json?t=${Date.now()}`, { cache: "no-store" });
      if (!r.ok) throw new Error(r.status);
      const data = await r.json();
      if (!first && state.steam && data.generated_at === state.steam.generated_at) return;
      state.steam = data;
      if (first) {
        state.histSel = histGames().slice(0, MAX_SERIES).map((g) => g.appid);
        state.histSel.forEach(slotFor);
      }
      renderKpis(); renderBoard(); renderOnline(); renderNow(); renderHist(); renderRank(); refreshOpenTables(); renderStale();
      $("#rankSub").textContent = L(`Puestos ganados o perdidos en el top 100 de Steam frente a la semana anterior (corte del ${corte()}).`,
        `Places gained or lost in Steam's top 100 versus the previous week (${corte()} snapshot).`);
    } catch (e) {
      if (first) steamError(location.protocol === "file:"
        ? L(" Abre la página con un servidor local (ver README).", " Open the page with a local server (see README).")
        : L(" Corre el recolector: python3 collector/collect.py", " Run the collector: python3 collector/collect.py"));
    }
  }
  async function loadNin() {
    try {
      const r = await fetch(`${ROOT}data/nintendo.json`);
      state.nin = await r.json();
      renderNinTabs(); renderNin(); renderBoard();
    } catch (e) {
      emptyState("chartNin", L("Sin datos de Nintendo", "No Nintendo data"), L(" No se pudo leer data/nintendo.json.", " Couldn't read data/nintendo.json."));
    }
  }

  async function loadPlatforms() {
    try {
      const r = await fetch(`${ROOT}data/platforms.json?d=${new Date().toISOString().slice(0, 10)}`);
      state.plat = await r.json();
      renderKpis(); renderHw(); renderPs5q(); renderLaunch(); renderXbox(); renderPublishers(); renderOfficialPrices(); renderFamitsu(); renderBoard();
    } catch (e) {
      ["chartHw", "chartPs5q", "chartLaunch", "chartXbox"].forEach((id) => emptyState(id, L("Sin datos de plataformas", "No platform data"), L(" No se pudo leer data/platforms.json.", " Couldn't read data/platforms.json.")));
    }
  }
  async function loadXbox() {
    try {
      const r = await fetch(`${ROOT}data/xbox.json?t=${Date.now()}`, { cache: "no-store" });
      if (!r.ok) throw new Error(r.status);
      state.xbox = await r.json();
    } catch (e) { state.xbox = null; }
    renderBoard(); renderWish(); renderStale();
  }

  async function loadStores() {
    try {
      const r = await fetch(`${ROOT}data/stores.json?t=${Date.now()}`, { cache: "no-store" });
      if (!r.ok) throw new Error(r.status);
      state.stores = await r.json();
    } catch (e) { state.stores = null; }
    renderSellers(); renderWish(); renderEpic(); renderStale();
  }

  async function loadOptional(file, key, render) {
    try {
      const r = await fetch(`${ROOT}data/${file}?t=${Date.now()}`, { cache: "no-store" });
      state[key] = r.ok ? await r.json() : null;
    } catch (e) { state[key] = null; }
    render();
  }

  async function loadHws() {
    try {
      const r = await fetch(`${ROOT}data/hwsurvey.json?t=${Date.now()}`, { cache: "no-store" });
      if (!r.ok) throw new Error(r.status);
      state.hws = await r.json();
    } catch (e) { state.hws = null; }
    renderHws();
  }

  async function loadInterest() {
    try {
      const r = await fetch(`${ROOT}data/interest.json?t=${Date.now()}`, { cache: "no-store" });
      if (!r.ok) throw new Error(r.status);
      state.interest = await r.json();
    } catch (e) { state.interest = null; }
    renderInterest();
  }

  async function loadFortnite() {
    try {
      const r = await fetch(`${ROOT}data/fortnite.json?t=${Date.now()}`, { cache: "no-store" });
      if (!r.ok) throw new Error(r.status);
      state.fortnite = await r.json();
    } catch (e) { state.fortnite = null; }
    renderFortnite();
  }

  async function loadPrices() {
    try {
      const r = await fetch(`${ROOT}data/prices.json?t=${Date.now()}`, { cache: "no-store" });
      if (!r.ok) throw new Error(r.status);
      state.prices = await r.json();
    } catch (e) { state.prices = null; }
    renderDeals();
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
        case "sellRegion": state.sellRegion = v; renderSellers(); break;
        case "wikiLang": state.wikiLang = v; renderWiki(); break;
        case "wikiKind": state.wikiKind = v; renderWiki(); break;
        case "hwsCat": state.hwsCat = v; renderHws(); break;
        case "twMode": state.twMode = v; renderTwitch(); break;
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
      tb.textContent = w.hidden ? L("Ver tabla", "View table") : L("Ocultar tabla", "Hide table");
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
      ["chartHw", "chartPs5q", "chartLaunch", "chartXbox", "chartOnline", "chartNow", "chartHist", "chartRank", "chartNin"].forEach((id) =>
        emptyState(id, L("No cargó la librería de gráficas", "The chart library didn't load"), L(" Falta web/vendor/echarts-5.5.1.min.js.", " Missing web/vendor/echarts-5.5.1.min.js.")));
      return;
    }
    renderKpis();
    loadPlatforms();
    loadSteam(true);
    loadNin();
    loadXbox();
    loadStores();
    loadPrices();
    loadFortnite();
    loadInterest();
    loadHws();
    loadOptional("twitch.json", "twitch", renderTwitch);
    loadOptional("igdb.json", "igdb", renderIgdb);
    loadGames();
    setInterval(() => { loadSteam(false); loadXbox(); loadStores(); loadFortnite(); loadOptional("twitch.json", "twitch", renderTwitch); }, 5 * 60 * 1000);
  }
  start();
})();

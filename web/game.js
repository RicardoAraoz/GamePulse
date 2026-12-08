/* Ludoradar — páginas por juego y el índice de juegos: tema, gráfica de jugadores y búsqueda. */
(function () {
  "use strict";
  const root = document.documentElement;
  const $ = (s) => document.querySelector(s);

  // ---------- tema ----------
  const toggle = $("#themeToggle");
  if (toggle) toggle.addEventListener("click", () => {
    const dark = root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
    root.dataset.theme = dark ? "light" : "dark";
    try { localStorage.setItem("theme", root.dataset.theme); } catch (_) {}
    draw();
  });

  // ---------- búsqueda en el índice ----------
  const search = $("#gameSearch");
  if (search) {
    const items = [...document.querySelectorAll("#gameIndex li")];
    const norm = (s) => s.normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
    search.addEventListener("input", () => {
      const q = norm(search.value);
      items.forEach((li) => { li.hidden = q && !li.dataset.n.includes(q); });
    });
  }

  // ---------- gráfica de jugadores ----------
  const el = $("#gameChart"), dataEl = $("#gameSeries");
  let chart = null;
  function draw() {
    if (!el || !dataEl || !window.echarts) return;
    const s = getComputedStyle(root), v = (n) => s.getPropertyValue(n).trim();
    const c = { steam: v(`--brand-${el.dataset.brand || "steam"}`), ink: v("--ink"), ink2: v("--ink-2"), ink3: v("--ink-3"), grid: v("--grid"), axis: v("--axis"), surface: v("--surface"), border: v("--hairline"), font: v("--font") };
    const pts = JSON.parse(dataEl.textContent).map(([t, n]) => [t * 1000, n]);
    const EN = root.lang === "en", LOC = EN ? "en-US" : "es-MX";
    const NF = new Intl.NumberFormat(LOC);
    const DT = new Intl.DateTimeFormat(LOC, { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
    if (!chart) {
      // ECharts solo trae inglés y chino: sin esto el eje de tiempo dice «Dec» en la versión en español
      if (!EN) echarts.registerLocale("ES", { time: {
          month: ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
          monthAbbr: ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"],
          dayOfWeek: ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"],
          dayOfWeekAbbr: ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"] } });
      chart = echarts.init(el, null, { renderer: "svg", locale: EN ? "EN" : "ES" });
    }
    chart.setOption({
      animationDuration: 500,
      grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
      tooltip: { trigger: "axis", backgroundColor: c.surface, borderColor: c.border, textStyle: { color: c.ink, fontFamily: c.font, fontSize: 13 },
        axisPointer: { type: "line", lineStyle: { color: c.axis } },
        formatter: (p) => `<div style="color:${c.ink2};margin-bottom:4px">${DT.format(new Date(p[0].value[0]))}</div><b>${NF.format(p[0].value[1])}</b> ${EN ? "players" : "jugadores"}` },
      xAxis: { type: "time", axisLine: { lineStyle: { color: c.axis } }, axisTick: { show: false }, splitLine: { show: false },
        axisLabel: { color: c.ink3, fontFamily: c.font, fontSize: 11.5, hideOverlap: true } },
      yAxis: { type: "value", splitLine: { lineStyle: { color: c.grid } }, axisLabel: { color: c.ink3, fontFamily: c.font, fontSize: 11.5,
        formatter: (n) => (n >= 1e6 ? `${n / 1e6} M` : n >= 1e3 ? `${n / 1e3} k` : n) } },
      series: [{ type: "line", showSymbol: pts.length < 3, symbolSize: 8, data: pts, lineStyle: { width: 2, color: c.steam },
        itemStyle: { color: c.steam, borderColor: c.surface, borderWidth: 2 }, areaStyle: { color: c.steam, opacity: 0.08 } }],
    }, true);
  }
  if (el) {
    window.addEventListener("load", draw);
    window.addEventListener("resize", () => chart && chart.resize());
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", draw);
  }
})();

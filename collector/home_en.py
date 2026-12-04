"""Portada en inglés (web/en/index.html), generada a partir de web/index.html.

La portada en español es la fuente: aquí solo se cambian textos, rutas y metadatos.
Si un texto de la lista ya no existe en index.html (porque se editó), se avisa en
la consola y la página en inglés conserva ese texto en español hasta actualizar la lista.
"""
import re

HEAD = [
    ('<html lang="es">', '<html lang="en">'),
    ("<title>GamePulse · Juegos más jugados y consolas vendidas</title>",
     "<title>GamePulse · Most played games and consoles sold</title>"),
    ('content="Jugadores de Steam en vivo, juegos más vendidos y deseados, y consolas vendidas de PS5, Switch y Xbox. Datos oficiales con fuente y fecha."',
     'content="Live Steam players, best-selling and most wishlisted games, and PS5, Switch and Xbox consoles sold. Official data with source and date."'),
    ('<meta property="og:locale" content="es_MX">',
     '<meta property="og:locale" content="en_US">\n  <meta property="og:locale:alternate" content="es_MX">'),
    ('<meta property="og:title" content="GamePulse · Juegos más jugados y consolas vendidas">',
     '<meta property="og:title" content="GamePulse · Most played games and consoles sold">'),
    ('<meta property="og:description" content="Jugadores de Steam en vivo, más vendidos, más deseados y consolas vendidas, con datos oficiales.">',
     '<meta property="og:description" content="Live Steam players, best sellers, most wishlisted and consoles sold, with official data.">'),
    ('content="GamePulse: lo que se juega y se vende en Steam, PlayStation, Xbox, Nintendo y Epic."',
     'content="GamePulse: what people play and buy on Steam, PlayStation, Xbox, Nintendo and Epic."'),
    ('<meta name="twitter:title" content="GamePulse · Juegos más jugados y consolas vendidas">',
     '<meta name="twitter:title" content="GamePulse · Most played games and consoles sold">'),
    ('<meta name="twitter:description" content="Steam, PlayStation, Xbox y Nintendo lado a lado, con datos oficiales.">',
     '<meta name="twitter:description" content="Steam, PlayStation, Xbox and Nintendo side by side, with official data.">'),
    ('href="favicon.svg"', 'href="../favicon.svg"'),
    ('href="apple-touch-icon.png"', 'href="../apple-touch-icon.png"'),
    ('href="styles.css"', 'href="../styles.css"'),
    ('src="vendor/', 'src="../vendor/'),
    ('src="app.js"', 'src="../app.js"'),
]

BODY = [
    ('aria-label="Inicio"', 'aria-label="Home"'),
    ('aria-label="Secciones"', 'aria-label="Sections"'),
    ('<a href="#consolas">Consolas</a>', '<a href="#consolas">Consoles</a>'),
    ('<a href="#populares">Lo más popular</a>', '<a href="#populares">Most popular</a>'),
    ('<a href="#vendidos">Más vendidos</a>', '<a href="#vendidos">Top sellers</a>'),
    ('<a href="#deseados">Deseados</a>', '<a href="#deseados">Wishlisted</a>'),
    ('<a href="#preguntas">Datos clave</a>', '<a href="#preguntas">Key facts</a>'),
    ('<a href="#fuentes">Fuentes</a>', '<a href="#fuentes">Sources</a>'),
    ('<a href="juegos/">Juegos</a>\n', '<a href="games/">Games</a>\n'),
    ('<a href="semana/">Semana</a>', '<a href="week/">Week</a>'),
    ('<a href="comparar/">Comparar</a>', '<a href="compare/">Compare</a>'),
    ('<a class="lang" href="en/" hreflang="en" lang="en" title="English version">EN</a>',
     '<a class="lang" href="../" hreflang="es" lang="es" title="Versión en español">ES</a>'),
    ('aria-label="Cambiar tema"', 'aria-label="Toggle theme"'),
    ("· datos oficiales</p>", "· official data</p>"),
    ("<h1>Las plataformas de videojuegos, lado a lado</h1>", "<h1>Video game platforms, side by side</h1>"),
    ("Steam, PlayStation, Nintendo y Xbox en una sola página: cuánta gente juega, cuántas consolas se han vendido y qué es lo más popular en cada tienda. Cada dato dice de dónde viene.",
     "Steam, PlayStation, Nintendo and Xbox on one page: how many people play, how many consoles have sold and what's most popular on each store. Every figure says where it comes from."),
    ("Cada plataforma publica una métrica distinta (conectados ahora, usuarios al mes, consolas vendidas), así que no se suman ni se comparan en una misma escala.",
     "Each platform publishes a different metric (online now, monthly users, consoles sold), so they aren't added up or compared on the same scale."),
    # Consolas
    ("<h2>Consolas vendidas</h2>", "<h2>Consoles sold</h2>"),
    ("Millones de unidades en el mundo desde su lanzamiento, según cada empresa.", "Million units worldwide since launch, according to each company."),
    ("Oficial · Nintendo y Sony", "Official · Nintendo and Sony"),
    ("Xbox: estimado", "Xbox: estimate"),
    ('aria-label="Consolas"', 'aria-label="Consoles"'),
    ('aria-pressed="true">En venta</button>', 'aria-pressed="true">On sale</button>'),
    ("Incluir anteriores", "Include older"),
    ("Barras horizontales con consolas vendidas por plataforma", "Horizontal bars with consoles sold by platform"),
    # PS5
    ("<h2>Ritmo de ventas de PS5</h2>", "<h2>PS5 sales pace</h2>"),
    ("Millones de consolas enviadas a tiendas en cada trimestre fiscal de Sony (abril a marzo).",
     "Million consoles shipped to stores in each Sony fiscal quarter (April to March)."),
    ("Columnas con ventas trimestrales de PS5", "Columns with quarterly PS5 sales"),
    ('<span>Fuente: <a href="https://sonyinteractive.com', '<span>Source: <a href="https://sonyinteractive.com'),
    ("Las barras oscuras son el tercer trimestre (oct–dic), la temporada navideña. Incluye devueltos y reacondicionados.",
     "The dark bars are the third quarter (Oct–Dec), the holiday season. Includes returns and refurbished units."),
    # Xbox
    ("<h2>Xbox: cómo van sus ingresos</h2>", "<h2>Xbox: how its revenue is doing</h2>"),
    ("Microsoft no publica consolas vendidas ni usuarios activos. Lo que sí reporta cada trimestre es cuánto cambiaron sus ingresos de contenido y servicios (juegos, Game Pass y servicios) frente al año anterior. Abajo, los estimados de terceros.",
     "Microsoft doesn't publish consoles sold or active users. What it does report each quarter is how much its content and services revenue (games, Game Pass and services) changed versus a year earlier. Below, third-party estimates."),
    ("Barras con el cambio porcentual de ingresos de Xbox por trimestre", "Bars with the percentage change in Xbox revenue by quarter"),
    ('<span class="badge badge-est">Estimado</span> Lo que Microsoft no publica, según analistas y prensa',
     '<span class="badge badge-est">Estimate</span> What Microsoft doesn\'t publish, according to analysts and press'),
    # Populares
    ("<h2>Lo más popular en cada plataforma</h2>", "<h2>Most popular on each platform</h2>"),
    ("Cada columna usa la métrica que publica esa plataforma, por eso se leen por separado.",
     "Each column uses the metric that platform publishes, so read them separately."),
    ("Oficial · 5 fuentes", "Official · 5 sources"),
    ('aria-label="Cantidad"', 'aria-label="Count"'),
    ('aria-label="Región de PS Store"', 'aria-label="PS Store region"'),
    ("PS Store EE.UU./Canadá</button>", "PS Store US/Canada</button>"),
    ("PS Store Europa</button>", "PS Store Europe</button>"),
    # Vendidos
    ("<h2>Lo más vendido esta semana en Steam</h2>", "<h2>This week's top sellers on Steam</h2>"),
    ("Juegos que más dinero hicieron en Steam en la semana (EE.UU.), con su cambio frente a la semana anterior.",
     "Games that made the most money on Steam this week (US), with their change from the previous week."),
    ("Steam ordena por ingresos y no publica cifras. Los juegos gratuitos entran por lo que venden dentro del juego. Fuente:",
     "Steam ranks by revenue and doesn't publish figures. Free-to-play games rank by in-game sales. Source:"),
    # Deseados
    ("<h2>Lo más deseado</h2>", "<h2>Most wishlisted</h2>"),
    ("Juegos que más gente agregó a su lista de deseos. En Steam casi todos aún no salen; en Xbox la lista incluye juegos ya a la venta que la gente quiere comprar.",
     "Games the most people added to their wishlist. On Steam almost none are out yet; on Xbox the list includes games already on sale that people want to buy."),
    ("Oficial · Steam y Xbox", "Official · Steam and Xbox"),
    ('<div class="col-metric">Más deseados · EE.UU.</div>', '<div class="col-metric">Most wishlisted · US</div>', 2),
    ('<div class="col-src">Fuente:', '<div class="col-src">Source:', 2),
    ('<div class="col-platform">Tienda Xbox · Series X|S</div>', '<div class="col-platform">Xbox Store · Series X|S</div>'),
    ("Solo posiciones: ninguna tienda publica cuántas personas tienen cada juego en su lista. La fecha es la que muestra cada tienda; «sin fecha» = la tienda no la muestra. Steam incluye juegos ya en acceso anticipado.",
     "Positions only: no store publishes how many people have each game on their list. The date is the one each store shows; “no date” = the store doesn't show one. Steam includes games already in early access."),
    # Epic
    ("<h2>Gratis en la Epic Games Store</h2>", "<h2>Free on the Epic Games Store</h2>"),
    ("El juego que Epic regala cada semana, y el que sigue.", "The game Epic gives away each week, and the next one."),
    ("Epic no publica jugadores ni ventas por juego, y sus listas de más vendidos no se pueden leer de forma automática. Lo que sí expone abiertamente es su promoción semanal. Fuente:",
     "Epic doesn't publish players or sales per game, and its best-seller lists can't be read automatically. What it does expose openly is its weekly promotion. Source:"),
    # Nintendo
    ("<h2>Los más vendidos de Nintendo</h2>", "<h2>Nintendo's best sellers</h2>"),
    ("Millones de unidades vendidas en el mundo desde su lanzamiento.</p>", "Million units sold worldwide since launch.</p>"),
    ('aria-label="Plataforma"', 'aria-label="Platform"'),
    ("Barras horizontales con los juegos más vendidos de Nintendo", "Horizontal bars with Nintendo's best-selling games"),
    # Steam
    ("<h2>Steam en detalle</h2>", "<h2>Steam in detail</h2>"),
    ("<p>La única plataforma que publica jugadores en vivo por juego.</p>", "<p>The only platform that publishes live players per game.</p>"),
    ("<h2>Usuarios conectados a Steam</h2>", "<h2>Users online on Steam</h2>"),
    ("Toda la plataforma, cada 30 minutos.</p>", "The whole platform, every 30 minutes.</p>"),
    ("Línea con usuarios conectados a Steam", "Line with users online on Steam"),
    ('<span>Fuente: <a href="https://store.steampowered.com/charts/"', '<span>Source: <a href="https://store.steampowered.com/charts/"'),
    ("Steam muestra las últimas 72 horas; el recolector guarda cada captura para acumular más historial.",
     "Steam shows the last 72 hours; the collector saves every snapshot to build a longer history."),
    ("<h2>Los más jugados en Steam ahora</h2>", "<h2>Most played on Steam right now</h2>"),
    ("Jugadores conectados en este momento.</p>", "Players online at this moment.</p>"),
    ('aria-label="Métrica"', 'aria-label="Metric"'),
    ('aria-pressed="true">Jugadores ahora</button>', 'aria-pressed="true">Players now</button>'),
    ('aria-pressed="false">Pico reportado</button>', 'aria-pressed="false">Reported peak</button>'),
    ('aria-label="Cantidad de juegos"', 'aria-label="Number of games"'),
    ("Barras horizontales con los juegos más jugados en Steam", "Horizontal bars with the most played games on Steam"),
    ('<span>Fuente: <a href="https://partner.steamgames.com', '<span>Source: <a href="https://partner.steamgames.com'),
    ('</a> y <a href="https://api.steampowered.com', '</a> and <a href="https://api.steampowered.com'),
    ("<h2>Jugadores en el tiempo</h2>", "<h2>Players over time</h2>"),
    ("Elige hasta 5 juegos para comparar.", "Pick up to 5 games to compare."),
    ("Oficial · historial propio", "Official · own history"),
    ('aria-label="Rango de tiempo"', 'aria-label="Time range"'),
    (">7 días</button>", ">7 days</button>"),
    (">30 días</button>", ">30 days</button>"),
    (">Todo</button>", ">All</button>"),
    ('<span class="sr-only">Agregar juego</span>', '<span class="sr-only">Add game</span>'),
    ('<option value="">+ Agregar juego</option>', '<option value="">+ Add game</option>'),
    ('aria-label="Juegos seleccionados"', 'aria-label="Selected games"'),
    ("Líneas con jugadores a lo largo del tiempo", "Lines with players over time"),
    ("Steam no guarda historial público: esta serie se arma con capturas propias cada 15 minutos.",
     "Steam keeps no public history: this series is built from our own snapshots every 15 minutes."),
    ("<h2>Quién sube y quién baja en el ranking</h2>", "<h2>Who's rising and falling in the ranking</h2>"),
    ("Puestos ganados o perdidos en el top 100 de Steam frente a la semana anterior.</p>",
     "Places gained or lost in Steam's top 100 versus the previous week.</p>"),
    ("Barras divergentes con cambios de puesto en el ranking", "Diverging bars with rank changes"),
    ("Los juegos que entraron nuevos al top 100 no aparecen porque no tienen puesto anterior.",
     "Games that newly entered the top 100 don't appear because they have no previous rank."),
    # Datos clave
    ("<h2>Datos clave</h2>", "<h2>Key facts</h2>"),
    ("<p>Las preguntas más comunes, respondidas con el último dato oficial.</p>",
     "<p>The most common questions, answered with the latest official figure.</p>"),
    ("<h2>Respuestas rápidas</h2>", "<h2>Quick answers</h2>"),
    # Fuentes
    ("<h2>Fuentes y qué tan reales son los datos</h2>", "<h2>Sources and how real the data is</h2>"),
    ("Qué viene de cada plataforma y qué falta por agregar.", "What comes from each platform and what's still missing."),
    ("<tr><th>Fuente</th><th>Qué da</th><th>Frecuencia</th><th>Tipo de dato</th><th>En esta página</th></tr>",
     "<tr><th>Source</th><th>What it provides</th><th>Frequency</th><th>Data type</th><th>On this page</th></tr>"),
    ("<td>Jugadores conectados por juego</td><td>Cada 15 min (recolector propio)</td>",
     "<td>Players online per game</td><td>Every 15 min (own collector)</td>"),
    ("<td>Top 100, pico de jugadores y puesto de la semana anterior</td><td>Diario, con ~2 días de retraso</td>",
     "<td>Top 100, player peak and previous week's rank</td><td>Daily, ~2 days behind</td>"),
    ("<td>Ventas acumuladas por título y consola</td><td>Trimestral</td><td>Real (solo juegos de Nintendo)</td>",
     "<td>Lifetime sales by title and console</td><td>Quarterly</td><td>Real (Nintendo games only)</td>"),
    ("<td>Nintendo IR (hardware)</td><td>Consolas vendidas por plataforma</td>",
     "<td>Nintendo IR (hardware)</td><td>Consoles sold by platform</td>"),
    ("<td>Consolas PlayStation enviadas a tiendas, total y por trimestre</td><td>Trimestral</td><td>Real (sell-in, «más de»)</td>",
     "<td>PlayStation consoles shipped to stores, total and by quarter</td><td>Quarterly</td><td>Real (sell-in, “more than”)</td>"),
    ("<td>Reporte trimestral de Sony (vía GamesBeat)</td><td>Usuarios activos al mes en PlayStation</td><td>Trimestral</td><td>Real, sin desglose por juego</td>",
     "<td>Sony quarterly report (via GamesBeat)</td><td>PlayStation monthly active users</td><td>Quarterly</td><td>Real, no per-game breakdown</td>"),
    ("<td>Ranking mensual de descargas de PS Store</td><td>Mensual</td>",
     "<td>Monthly PS Store download ranking</td><td>Monthly</td>"),
    ("<td>Steam Charts (tienda)</td><td>Usuarios conectados a toda la plataforma</td><td>Cada 30 min</td>",
     "<td>Steam Charts (store)</td><td>Users online across the platform</td><td>Every 30 min</td>"),
    ("<td>Comunicados trimestrales de Microsoft (SEC)</td><td>Cambio % en ingresos de contenido y servicios de Xbox; ingresos de Xbox en dólares (desde jul–sep 2026)</td>",
     "<td>Microsoft quarterly releases (SEC)</td><td>% change in Xbox content and services revenue; Xbox revenue in dollars (since Jul–Sep 2026)</td>"),
    ("<td>Tienda de Xbox (xbox.com)</td><td>Rankings «Most Popular» y «Most Wishlisted» de Series X|S</td><td>Cada 15 min (recolector propio)</td>",
     "<td>Xbox Store (xbox.com)</td><td>Series X|S “Most Popular” and “Most Wishlisted” rankings</td><td>Every 15 min (own collector)</td>"),
    ("<td>Consolas Xbox vendidas, usuarios activos, suscriptores de Game Pass (último dato oficial: 34 M en feb 2024)</td><td>—</td><td>No publicado</td><td>Solo Game Pass 2024</td>",
     "<td>Xbox consoles sold, active users, Game Pass subscribers (latest official figure: 34 M in Feb 2024)</td><td>—</td><td>Not published</td><td>Game Pass 2024 only</td>"),
    ("<td>John Welfare (Install Base) y VGChartz</td><td>Consolas Xbox Series X|S vendidas</td><td>Irregular / semanal</td><td>Estimado</td><td>Sí, marcado «estimado»</td>",
     "<td>John Welfare (Install Base) and VGChartz</td><td>Xbox Series X|S consoles sold</td><td>Irregular / weekly</td><td>Estimate</td><td>Yes, marked “estimate”</td>"),
    ("<td>The Wall Street Journal (vía prensa)</td><td>Suscriptores de Game Pass (≈ 30 M, jul 2026, fuente anónima)</td><td>Ocasional</td><td>Reportado, no confirmado</td><td>Sí, marcado «estimado»</td>",
     "<td>The Wall Street Journal (via press)</td><td>Game Pass subscribers (≈ 30 M, Jul 2026, anonymous source)</td><td>Occasional</td><td>Reported, unconfirmed</td><td>Yes, marked “estimate”</td>"),
    ("<td>Ranking de juegos más deseados</td><td>Cada corrida del recolector</td>",
     "<td>Most wishlisted games ranking</td><td>Every collector run</td>"),
    ("<td>Más vendidos de la semana por ingresos, con el puesto de la semana anterior</td><td>Semanal</td>",
     "<td>Weekly best sellers by revenue, with the previous week's rank</td><td>Weekly</td>"),
    ("<td>Juego gratis de la semana y el siguiente</td><td>Semanal</td>",
     "<td>Free game of the week and the next one</td><td>Weekly</td>"),
    ("<td>Epic Games Store (más vendidos, más jugados)</td><td>Rankings de la tienda</td><td>—</td><td>Bloquea la lectura automática</td>",
     "<td>Epic Games Store (best sellers, most played)</td><td>Store rankings</td><td>—</td><td>Blocks automated reading</td>"),
    ("<td>PlayStation Store (preventas)</td><td>Juegos en preventa</td><td>—</td><td>Solo por API interna, no pública</td>",
     "<td>PlayStation Store (pre-orders)</td><td>Games on pre-order</td><td>—</td><td>Internal API only, not public</td>"),
    ("<td>Nombre del juego cuando la tienda no lo muestra en la región</td><td>Al descubrir un juego nuevo</td><td>Solo el nombre</td><td>Sí (solo nombres)</td>",
     "<td>Game name when the store doesn't show it in the region</td><td>When a new game is found</td><td>Name only</td><td>Yes (names only)</td>"),
    ("<td>Dueños estimados por juego</td><td>Diario</td><td>Estimado</td>",
     "<td>Estimated owners per game</td><td>Daily</td><td>Estimate</td>"),
    ("Esta página no está afiliada con Valve, Nintendo, Sony, Microsoft ni Epic Games. Los nombres de los juegos son de sus respectivos dueños.",
     "This site isn't affiliated with Valve, Nintendo, Sony, Microsoft or Epic Games. Game names belong to their respective owners."),
    ("<p>GamePulse junta los datos que publica cada plataforma, con su fuente y su fecha.</p>",
     "<p>GamePulse gathers the data each platform publishes, with its source and date.</p>"),
    ('<p><a href="juegos/">Juegos</a> · <a href="semana/">Resumen semanal</a> · <a href="comparar/">Comparaciones</a> · <a href="acerca/">Acerca de y metodología</a></p>',
     '<p><a href="games/">Games</a> · <a href="week/">Weekly summary</a> · <a href="compare/">Comparisons</a> · <a href="about/">About and methodology</a></p>'),
]

# Celdas sueltas que se repiten en la tabla de fuentes (al final, para no pisar las frases largas)
CELLS = [
    ("<td>Trimestral</td>", "<td>Quarterly</td>"),
    ("<td>Semanal</td>", "<td>Weekly</td>"),
    ("<td>Real, sin cifras</td>", "<td>Real, no figures</td>"),
    ("<td>Sí</td>", "<td>Yes</td>"),
    ("<td>Sí (octubre 2026)</td>", "<td>Yes (October 2026)</td>"),
    ("<td>Ranking mensual", "<td>Monthly ranking"),
    ("<td>Consolas vendidas por plataforma</td>", "<td>Consoles sold by platform</td>"),
    ('aria-pressed="false">Top', 'aria-pressed="false">Top'),
    ("Ver tabla</button>", "View table</button>"),
    (">Oficial · ", ">Official · "),
]


def build(page):
    """Devuelve la portada en inglés a partir del HTML en español ya generado (sin resumen ni JSON-LD propios)."""
    missing = []
    for item in HEAD + BODY:
        a, b = item[0], item[1]
        if a not in page:
            missing.append(a[:70])
            continue
        page = page.replace(a, b)
    for a, b in CELLS:
        page = page.replace(a, b)
    # Meses en la tabla de fuentes
    page = re.sub(r"<td>Sí \((\w+) (\d{4})\)</td>", lambda m: f"<td>Yes ({EN_MONTH.get(m.group(1), m.group(1))} {m.group(2)})</td>", page)
    if missing:
        print("  aviso: textos de la portada sin traducir (cambió index.html):", *missing, sep="\n    ")
    return page


EN_MONTH = {"enero": "January", "febrero": "February", "marzo": "March", "abril": "April", "mayo": "May", "junio": "June",
            "julio": "July", "agosto": "August", "septiembre": "September", "octubre": "October",
            "noviembre": "November", "diciembre": "December"}

# GamePulse: qué más hacer para cubrir los datos que faltan y sumar gráficas que la gente busca

Fecha: 2026-12-04. Todas las cifras de Semrush, FUTBIN, Sensor Tower, Circana, Famitsu, The CIU y Newzoo son **estimaciones de terceros**. Sirven para priorizar o para citarse con atribución, pero no son datos oficiales.

## 1. Resumen

1. **Ajustar las páginas por juego al formato "player count" / "jugadores de X en Steam hoy"**, con el pico de 24 h y el récord del SQLite en la primera línea. "steam charts" y "<juego> player count" son las consultas más grandes del nicho y casi no hay competencia en español. Es poco trabajo, solo plantillas.
2. **Sumar Fortnite con la Fortnite Data API oficial de Epic.** Es pública, no pide clave y da el CCU de todo el ecosistema cada hora, por modo y por género. Cubre el hueco de Epic y lo que más buscan los mexicanos (Fortnite). Guarda solo 7 días, así que el historial tiene que vivir en SQLite.
3. **Precios en MXN y México en Steam**: `appdetails?cc=mx` para precio y descuento, y `GetWeeklyTopSellers` con country_code MX para el más vendido en México. Las dos fuentes ya están en collect.py, así que el esfuerzo es muy bajo.
4. **Gráficas nuevas con datos que ya tienen**: ventas acumuladas alineadas al lanzamiento (Switch 2 vs Switch 1, PS5 vs PS4), el récord histórico de usuarios en Steam y la "curva de lanzamiento" de los primeros 30 días.
5. **Rellenar a mano lo de consolas cada mes o trimestre**: top 10 de Circana (EE. UU.), Player Engagement Tracker (Circana en Bluesky), ventas de software de Sony (sie.com), Capcom Platinum Titles, Take-Two (GTA V/VI) y DAU de Roblox. Con un registro manual de precios oficiales en MXN y de suscripciones.

## 2. Lo que más busca la gente

**Español (Google autocompletar, hl=es, gl=mx, consultado el 2026-12-04).** El autocompletado da el orden de las sugerencias, no el volumen. Úsese solo a mano para elegir títulos de páginas.
- **Ventas de consolas.** "cuantas consolas ha vendido" sugiere Switch 2, Switch, PS5 y Xbox Series. "consola mas vendida" sugiere "de la historia", "2026", "en mexico" y "de xbox" (https://suggestqueries.google.com/complete/search?client=firefox&hl=es&gl=mx&q=cuantas%20consolas%20ha%20vendido).
- **Comparaciones cara a cara.** "ventas switch 2" sugiere "vs ps5" y "vs switch 1". "ventas ps5" sugiere "vs xbox series" y "vs ps4" (https://suggestqueries.google.com/complete/search?client=firefox&hl=es&gl=mx&q=ventas%20switch%202). "ps5 vs" sugiere xbox series x, ps5 pro, ps5 slim y switch 2 (https://suggestqueries.google.com/complete/search?client=firefox&hl=es&gl=mx&q=ps5%20vs).
- **Jugadores fuera de Steam.** "jugadores activos" sugiere fortnite, marvel rivals, apex, battlefield 6, warzone, lol y arc raiders. "cuantos jugadores tiene" sugiere fortnite y roblox (https://suggestqueries.google.com/complete/search?client=firefox&hl=es&gl=mx&q=jugadores%20activos).
- **Precios en México.** "precio switch 2 mexico" sugiere "nuevo precio", "subida de precio" y "precio de salida". "precio game pass mexico" sugiere ultimate, premium, essential, core y "aumento" (https://suggestqueries.google.com/complete/search?client=firefox&hl=es&gl=mx&q=precio%20switch%202%20mexico). "ofertas steam" sugiere "hoy", "fechas", "invierno" y "black friday".
- **Calendario.** "lanzamientos videojuegos" sugiere cada mes de 2026 y 2027. "gta 6 fecha" sugiere "de salida", "mexico", "precio" y "de preventa" (https://suggestqueries.google.com/complete/search?client=firefox&hl=es&gl=mx&q=lanzamientos%20videojuegos).
- **Más vendidos.** "juegos mas vendidos" sugiere "de la historia", "de switch", "de ps5" y "del 2026". "cuantas copias vendio" sugiere gta 5, gta 6, rdr2, elden ring y minecraft (https://www.levelup.com/noticias/mexico-sigue-siendo-territorio-de-xbox-switch-2-y-ps5-fueron-las-consolas-mas-vendidas-de-2025-en-nuestro-pais-y-el-dominio-de-microsoft-podria-estar-en-jaque/).
- **Suscripciones.** "xbox game pass" sugiere ultimate, "ultimate 12 meses", precio, premium y essential.
- **Interés en es.wikipedia, octubre de 2026.** PS5 tuvo 9,954 vistas, Switch 2 5,732 y Xbox Series 4,075 (https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/es.wikipedia/all-access/user/PlayStation_5/monthly/20261001/20261031).

**Inglés (Semrush, EE. UU., octubre de 2026; estimaciones consultadas a mano, no para republicar).**
- "steam charts" ~110,000 al mes y "steamcharts" 40,500. steamcharts.com recibe ~1.19 M de visitas orgánicas (https://www.semrush.com/website/steamcharts.com/overview).
- "marathon steam charts" 90,500, "arc raiders player count" 40,500 y "marathon player count" 33,100. SteamDB recibe ~4.08 M de visitas orgánicas (https://www.semrush.com/website/steamdb.info/overview).
- "fortnite player count" 27,100, "robux to usd" 12,100 y "4000 vbucks to usd" 9,900, según el ranking de activeplayer.io, que usa "modelado" (https://www.semrush.com/website/activeplayer.io/overview, https://activeplayer.io/how-we-collect-data/).
- "twitch tracker" 40,500 y "twitch statistics" 9,900. TwitchTracker recibió 5.1 M de visitas (https://www.semrush.com/website/twitchtracker.com/overview/).
- fortnite.gg recibió 32.5 M de visitas y **México es su 5.º país (4.83%)**. Es el único sitio grande de estadísticas con México en su top 5 (https://www.semrush.com/website/fortnite.gg/overview/).
- Los sitios de ventas estimadas tienen poco tráfico: vgchartz.com tuvo 1.08 M de visitas (-6.8%) (https://www.semrush.com/website/vgchartz.com/overview).

**Picos de interés.**
- GTA VI tuvo 4.6 M de vistas en en.wikipedia en noviembre de 2026. "List of best-selling video games" saltó a 574 K, desde ~201 K de promedio previo (https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/Grand_Theft_Auto_VI/monthly/20251101/20261130).
- Juegos en tendencia en Google 2025, que mide crecimiento y no volumen: ARC Raiders, Battlefield 6, Strands, Split Fiction, Clair Obscur, PoE 2, GTA 6, Pokémon Legends Z-A, Minecraft y Roblox (https://www.eteknix.com/google-reveals-the-10-most-searched-video-games-of-2025-call-of-duty-missing-gta-6-surprisingly-low/).
- En el Year in Search de Google México, el único tema de juegos es Switch 2, en el puesto 5 de Tecnología (https://trends.withgoogle.com/year-in-search/2025/mx/).
- FUTBIN (estudio de terceros con Keyword Planner) pone a PS5 al frente en 129 países, con ~11.1 M de búsquedas al mes (cifra por confirmar) (https://www.ibtimes.co.uk/ps5-crowned-king-129-countries-fc25-becomes-worlds-top-sports-game-1759575).

## 3. Nuevas fuentes de datos para cubrir lo que falta

| Fuente | Qué da | Frecuencia | Requisitos/términos | Esfuerzo | Fuente URL |
|---|---|---|---|---|---|
| Fortnite Data API (Epic) | CCU del ecosistema cada hora (inMatch/inClient), métricas por isla o modo (battle-royale ~1.11 M), rankings por género | Cada hora | Pública, sin clave. Límite de peticiones (429) sin cifra publicada. Guarda solo 7 días de historial | Medio | https://dev.epicgames.com/documentation/en-us/fortnite/using-fortnite-data-api-in-fortnite ; https://api.fortnite.com/ecosystem/v1/docs/openapi.yaml |
| Steam appdetails cc=mx | Precio en MXN y % de descuento por juego (también BR, CL, CO, PE; AR cobra en USD) | Diaria | Sin clave. No está documentado ni cubierto formalmente por los términos de la Web API. ~200 peticiones cada 5 min. Con filters=price_overview acepta varios appids por llamada | Bajo | https://store.steampowered.com/api/appdetails?appids=1245620&cc=mx&filters=price_overview |
| Steam GetWeeklyTopSellers (MX) | Más vendidos de la semana en México | Semanal | Sin clave. Copiar el payload que ya funciona (con page_start) | Muy bajo | https://api.steampowered.com/IStoreTopSellersService/GetWeeklyTopSellers/v1/ |
| Steam IUserReviewsService/GetAppReviews | % positivo, totales y filtro por idioma o fecha. /appreviews ya redirige a la portada | Diaria | Sin clave (opcional). Puede responder 429 | Bajo | https://partner.steamgames.com/doc/webapi/IUserReviewsService |
| Steam GetGlobalAchievementPercentagesForApp | % de jugadores que desbloqueó cada logro | Semanal | Sin clave. El logro de "final" se mapea a mano por juego | Bajo | https://partner.steamgames.com/doc/webapi/ISteamUserStats |
| Twitch Helix (Get Top Games / Get Streams) | Espectadores por juego (suma aproximada), filtro language=es | Cada hora | App gratis con 2FA, Client ID/Secret en Secrets. Revisar el Developer Agreement antes de guardar historial | Medio | https://dev.twitch.tv/docs/api/reference/streams#get-streams |
| IGDB | Fechas de lanzamiento por plataforma, popularidad (PopScore) | Diaria | Credenciales de Twitch, 4 peticiones/s. Gratis para uso no comercial; con anuncios hay que firmar acuerdo con partner@igdb.com (con atribución) | Medio | https://api-docs.igdb.com/ |
| RAWG (respaldo) | Metadatos y calendario | Diaria | Clave gratis, 20 K peticiones al mes. Enlace visible a RAWG en cada página. Uso comercial gratis por debajo de 100 K MAU | Bajo | https://rawg.io/apidocs |
| Wikimedia Pageviews | Interés mensual o diario por artículo (es/en) | Diaria o mensual | Sin clave. User-Agent descriptivo y llamadas espaciadas | Bajo | https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/es.wikipedia/all-access/user/PlayStation_5/monthly/20261001/20261031 |
| Google Trends RSS "Trending now" | Búsquedas del momento (US/MX) con tráfico aproximado | Cada 1 a 3 h | No documentado. Filtrar por catálogo de juegos, fallar sin romper nada y republicar solo títulos con enlace | Bajo | https://trends.google.com/trending/rss?geo=US |
| Google Trends API (alfa) | Interés estable por región y estado | — | Solo por solicitud, sin garantía. No planear funciones que dependan de ella | — | https://developers.google.com/search/apis/trends |
| Apple App Store RSS | Top de juegos MX (gratis, pago, ingresos), solo posición | Diaria | El feed oficial no filtra juegos. El legacy (genre=6014) sí filtra, pero no está documentado y puede desaparecer | Bajo | https://rss.marketingtools.apple.com/api/v2/us/apps/top-free/10/apps.json |
| Roblox games/v1 (por confirmar) | "playing" en vivo por experiencia | Cada hora | Legacy y "Experimental". Los verificadores no coinciden en si cumple la regla de no usar APIs internas. Si se usa: lista manual de 20 a 50 IDs, una llamada por hora | Bajo | https://create.roblox.com/docs/cloud/legacy/games/v1 |
| Banxico SIE (SF43718) | Tipo de cambio FIX peso-dólar | Diaria | Token gratis en la cabecera Bmx-Token | Bajo | https://www.banxico.org.mx/SieAPIRest/service/v1/ |
| INEGI BIE (INPC) | Inflación de videojuegos frente a la general | Quincenal o mensual | Token gratis. Falta ubicar el ID del genérico | Medio | https://vanguardia.com.mx/noticias/mexico/gamers-enfrentan-alzas-de-precios-en-consolas-y-videojuegos-sin-precedentes-JA18900898 |
| YouTube Data API v3 | Vistas y likes de tráilers (lista fija de IDs) | Diaria | Clave gratis, 10 K unidades/día. videos.list cuesta 1 unidad y search.list 100. Las políticas limitan guardar datos más de 30 días | Bajo | https://developers.google.com/youtube/v3/getting-started |
| SEC EDGAR, Take-Two (CIK 946581) | Unidades acumuladas (GTA V >230 M, RDR2 >87 M) | Trimestral | Las unidades vienen en la presentación de resultados, no en el texto del 8-K: mejor captura manual | Bajo a medio | https://www.take2games.com/ir |
| Sony "Business Data & Sales" | Tabla de software PS4+PS5 por trimestre (>1,795 M acumulado) y 127 M de usuarios activos al mes | Trimestral | Es la misma página que ya se usa | Bajo | https://www.sie.com/en/corporate/data.html |
| **Captura manual** | | | | | |
| Circana top 10 EE. UU. | Top 10 del mes, consola líder, gasto (oct. 2026: MW4 n.º 1, Switch 2 líder, ~4,250 M USD, -12%) | Mensual | Citar a Circana, sin tablas completas | Bajo | https://www.circana.com/post/top-10-video-games |
| Circana Player Engagement Tracker | Top 10 por usuarios activos semanales en PS5 (EE. UU.), Xbox Series (mundial) y Steam (EE. UU.). Ej.: GTA VI 58% / 53% | Semanal | API pública de Bluesky para los textos; el ranking viene en imagen y va a mano | Bajo | https://bsky.app/profile/matpiscatella.bsky.social |
| Famitsu | Ventas físicas en Japón por juego y consola | Semanal | Copyright de KADOKAWA: solo top 5 a 10 a mano, con enlace | Bajo | https://www.famitsu.com/ranking/game-sales/ |
| Capcom Platinum Titles | Unidades por juego (al 30-sep-2026: MH World 22.5 M, RE2 20.3 M según secundarias) | Trimestral | El sitio bloquea peticiones automáticas: solo manual | Bajo | https://www.capcom.co.jp/ir/english/finance/million.html |
| Bandai Namco / Square Enix | Unidades por saga, total y % digital | Anual / trimestral | PDFs de IR. Las cifras de 2026 están por confirmar | Bajo | https://www.bandainamco.co.jp/en/ir/library/assets/pdf/2025/factbook2025_en.pdf |
| Roblox IR | DAU, horas, bookings (3T26: 138 M DAU) | Trimestral | Verificar contra la carta y el 10-Q (hay discrepancia de horas: 29 contra 34 mil M) | Bajo | https://gamesbeat.com/roblox-grows-revenues-in-q3-by-16-but-stock-falls-in-after-hours-trading/ |
| Sensor Tower | Top 5 móvil mundial (ingresos y descargas). Oct. 2026: ROBLOX n.º 1, 6,260 M USD | Mensual | Estimación, citar la fuente | Bajo | https://sensortower.com/blog/top-10-worldwide-mobile-games-by-revenue-and-downloads-in-october-2026 |
| Precios oficiales en MXN/USD | Consolas y suscripciones; PS Store MX ahora en pesos, con el IVA sumado al pagar | Cuando cambien | Páginas oficiales y blogs | Bajo | https://expansion.mx/tecnologia/2026/07/17/playstation-finalmente-cobrara-en-pesos-mexicanos-tras-polemica-con-profeco |
| México: The CIU / INEGI ENDUTIH / Newzoo | 73.8 M de jugadores en MX (85.9% en celular), 42,362 M MXN; internautas que se conectan por consola; LatAm 372.3 M | Anual | Estimaciones de consultora (The CIU, Newzoo) o encuesta oficial (INEGI). Confirmar en las fuentes primarias | Bajo | https://www.publimetro.com.mx/nacional/2026/11/18/gta-vi-datos-gamers-mexico/ ; https://www.inegi.org.mx/contenidos/saladeprensa/boletines/2026/endutih/ENDUTIH_25.pdf |
| Steam Hardware Survey | Sistema operativo (Linux superó el 5% en mar-2026), GPU, RAM | Mensual | Sin API: captura manual | Bajo | https://www.phoronix.com/news/steam-on-linux-tops-5p |

## 4. Nuevas gráficas y secciones propuestas

| Gráfica o sección | Búsqueda que atiende | Fuente |
|---|---|---|
| "Consolas más vendidas de la historia y de esta generación" (Xbox marcado como estimado) | "consola mas vendida de la historia / 2026" | Nintendo IR y Sony IR que ya tienen (https://suggestqueries.google.com/complete/search?client=firefox&hl=es&gl=mx&q=cuantas%20consolas%20ha%20vendido) |
| Ventas acumuladas alineadas al mes 0: Switch 2 vs Switch 1, PS5 vs PS4. No mezclar Circana (EE. UU.) con cifras globales | "ventas switch 2 vs switch 1", "ps5 vs ps4" | IR ya recolectado más una captura histórica única (https://www.videogameschronicle.com/news/switch-2-continues-to-break-us-launch-sales-records-selling-more-in-its-first-three-months-than-ps4) |
| Página por juego "Jugadores de X en Steam hoy / X player count" con pico de 24 h, récord y etiqueta "cifra verificada" | "<juego> steam charts / player count" | SQLite actual (https://www.semrush.com/website/steamdb.info/overview) |
| Curva de lanzamiento (días 1 a 30) y "Duelo de lanzamientos" (72 h desde la hora 0). Aclarar que CoD agrupa títulos en un solo appid | picos de lanzamiento (Silksong, BF6 vs BO7) | SQLite actual (https://www.gamesradar.com/games/action/hollow-knight-silksong-breaks-535-000-concurrent-players-on-steam-making-it-one-of-the-biggest-launches-of-all-time-and-nearly-8x-bigger-than-the-first-game) |
| Récord histórico de usuarios en Steam (línea de máximo, aviso de nuevo récord, conectados contra jugando). Récord: 43.5 M el 11-oct-2026; el anterior, 42.69 M (mar-2026) | "steam record usuarios" | Serie horaria propia (https://www.gosugamers.net/entertainment/news/79344-steam-sets-new-peak-concurrent-user-record-with-43-5-million-online-at-once) |
| "Jugando ahora: Steam vs Fortnite", con aviso de métricas no equivalentes. Roblox solo trimestral (DAU) mientras su endpoint esté por confirmar | "cuantos jugadores tiene fortnite / roblox" | Fortnite Data API (https://api.fortnite.com/ecosystem/v1/docs/openapi.yaml) |
| Páginas por modo de Fortnite (Battle Royale, LEGO, Festival) y "Top islas por género" | "fortnite player count" (México es el 5.º país de fortnite.gg) | Fortnite Data API (https://www.semrush.com/website/fortnite.gg/overview/) |
| "Ofertas de Steam hoy en México" y el precio en MXN en cada página de juego; precio MX vs US en dólares | "ofertas steam hoy", "precio ... mexico" | appdetails más Banxico (https://store.steampowered.com/api/appdetails?appids=1091500&cc=mx&filters=price_overview) |
| "Lo más vendido en Steam en México" vs EE. UU. | "juegos mas vendidos en mexico" | GetWeeklyTopSellers MX (https://store.steampowered.com/charts/topselling/MX) |
| Historial de precios oficiales en escalones (USD y MXN): PS5 649.99 USD desde abr-2026; Switch 2 449.99 → 499.99 USD desde el 1-sep-2026. Verificar el modelo de la Series X a 799.99 | "subida de precio switch 2", "nuevo precio" | Anuncios oficiales (https://www.statista.com/chart/36756/video-game-console-price-increases/) |
| Tabla de suscripciones en MXN/USD (Game Pass, PS Plus, NSO) y línea de tiempo oficial de Game Pass (10/18/25/34 M) sin cifra actual inventada | "precio game pass mexico" | Páginas oficiales (https://www.purexbox.com/news/2026/07/xbox-game-pass-reportedly-drops-to-30m-subscribers-but-has-started-to-grow-again) |
| "¿Dónde sale más barato el juego en México?" (PS Store, Xbox, eShop, Steam, con IVA), capturado a mano | "gta 6 precio ps5 mexico" | https://www.xataka.com.mx/videojuegos/oficial-playstation-muestra-mexico-precios-pesos-sorpresa-tu-pagaras-iva/amp |
| Ficha "GTA VI en cifras": oficial (32.5 M antes del lanzamiento, 3,790 M USD el día 1) frente a estimado (Sensor Tower, Alinea), y GTA VI vs GTA V | "gta 6 sales", "cuantas copias vendio gta 6" | Take-Two IR (https://www.gamedeveloper.com/business/grand-theft-auto-vi-is-officially-the-biggest-video-game-launch-ever) |
| "Más vendidos en EE. UU. este mes" y "Lo más jugado en consolas esta semana" junto al top de Steam | cifras por juego en PS/Xbox | Circana (https://www.circana.com/post/top-10-video-games ; https://bsky.app/profile/matpiscatella.bsky.social) |
| Ventas semanales en Japón (Switch 2 vs PS5) | ventas por país ("japon") | Famitsu a mano (https://www.famitsu.com/ranking/game-sales/) |
| "Sagas y juegos más vendidos (oficial)": Capcom, Take-Two, Bandai Namco, más el software de Sony por trimestre | "juegos mas vendidos de la historia" | IR (https://www.sie.com/en/corporate/data.html) |
| Calendario mensual "Lanzamientos de [mes] [año]" con URL estable; "más esperados" con los wishlists de Steam y Xbox | "lanzamientos videojuegos diciembre 2026" | IGDB (https://api-docs.igdb.com/) |
| Twitch: juegos más vistos ahora, "en español" y espectadores frente a jugadores en Steam | "twitch statistics" | Helix (https://dev.twitch.tv/docs/api/reference/streams#get-streams) |
| "% de reseñas positivas" del top 100 y alertas de review bombing | reseñas | GetAppReviews (https://partner.steamgames.com/doc/webapi/IUserReviewsService) |
| "¿Cuántos terminaron el juego?" | "cuanta gente termino X" | Logros globales (https://partner.steamgames.com/doc/webapi/ISteamUserStats) |
| Índice de interés (es vs en.wikipedia) y "lo más buscado vs lo más jugado" en diciembre | sustituto legítimo de Trends | Wikimedia y Year in Search (https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/Grand_Theft_Auto_VI/monthly/20251101/20261130) |
| "Tendencias gamer hoy en EE. UU./México" | búsquedas del momento | Trends RSS (https://trends.google.com/trending/rss?geo=MX) |
| Top móvil en México (iOS) y top 5 móvil mundial mensual | nada de móvil hoy | Apple RSS y Sensor Tower (https://sensortower.com/blog/top-10-worldwide-mobile-games-by-revenue-and-downloads-in-october-2026) |
| Tarjetas "Mercado de videojuegos en México" e "Inflación de videojuegos vs general" (7.3% anual en dic-2025, desde la serie del BIE) | contexto México | The CIU, INEGI (https://www.publimetro.com.mx/nacional/2026/11/18/gta-vi-datos-gamers-mexico/) |
| Robux/V-Bucks a MXN/USD con precios oficiales y el FIX | "robux to usd", "4000 vbucks to usd" | Banxico (https://www.semrush.com/website/activeplayer.io/overview) |
| Tendencia de Linux, GPU y RAM en Steam | encuesta de hardware | Captura manual (https://www.phoronix.com/news/steam-on-linux-tops-5p) |

## 5. Lo que NO conviene hacer

- **No automatizar la tienda de Nintendo MX** (`__NEXT_DATA__`) ni `api.ec.nintendo.com/v1/price`. Los términos de nintendo.com prohíben scrapers y medios automatizados, y el segundo es una API interna. Solo captura manual.
- **No usar `displaycatalog.mp.microsoft.com`** para precios de Xbox. Es una API interna sin documentar y además devolvió ListPrice 0.0. Solo captura manual.
- **No usar pytrends** ni scrapers de Google Trends. Tampoco automatizar `suggestqueries`, que no está documentado: es solo para investigar a mano (https://developers.google.com/search/apis/trends).
- **No usar** la API interna de PS Store ni `apis.roblox.com/explore-api`, que no está documentada y pide un sessionId inventado. Nada de scrapers de pago de Google Play: el móvil Android queda como hueco.
- **No automatizar Capcom, Gematsu ni Famitsu.** Bloquean peticiones automáticas o tienen copyright.
- **No copiar las estimaciones de VGChartz** (Europa incluida) ni las tablas completas de Circana o Newzoo. **No republicar las cifras de Semrush ni Similarweb.**
- **No publicar como dato:** la cifra de Game Pass "30 M" (WSJ, sin confirmar), cifras de Minecraft sin fuente primaria, una serie "Free Fire" (Sea solo reporta Garena completo; los >100 M de DAU del 2T26 fueron una declaración puntual), ventas estimadas con el "método Boxleiter" sin etiqueta, ni la tienda de objetos de Fortnite (no tiene API oficial).
- **No planear funciones que dependan de la API alfa de Trends** ni de que Roblox games/v1 siga funcionando.

## 6. Plan priorizado (impacto / esfuerzo)

| Prioridad | Acción | Impacto | Esfuerzo |
|---|---|---|---|
| 1 | Plantillas SEO "player count / jugadores hoy" con pico de 24 h y récord; crear la página en cuanto un juego entra al top 100 | Alto | Bajo |
| 2 | Steam MX: precio y descuento en MXN (diario, por lotes) y top sellers MX (semanal) | Alto | Muy bajo |
| 3 | Gráficas con datos propios: alineadas al lanzamiento, récord de Steam, curva de lanzamiento, consolas más vendidas | Alto | Bajo |
| 4 | Fortnite Data API: CCU del ecosistema cada hora, páginas por modo, top por género, "Steam vs Fortnite" | Alto | Medio |
| 5 | Rutina manual mensual o trimestral: Circana (top 10 y Engagement Tracker), software de Sony, Take-Two/GTA VI, Capcom, Roblox DAU, Sensor Tower | Alto | Bajo (~1 a 2 h al mes) |
| 6 | Registro de precios oficiales en MXN/USD (consolas y suscripciones) más Banxico FIX | Medio a alto | Bajo |
| 7 | Reseñas de Steam (GetAppReviews) y logros globales | Medio | Bajo |
| 8 | Twitch Helix más IGDB (una sola credencial): espectadores en vivo y calendario mensual. Antes, revisar los términos y la monetización | Medio a alto | Medio |
| 9 | Wikimedia pageviews y Trends RSS (filtrado): índice de interés y tendencias | Medio | Bajo |
| 10 | Apple RSS (top de México), tarjetas de mercado México (The CIU, INEGI, inflación del BIE), Famitsu, Hardware Survey | Medio | Bajo a medio |
| 11 | Pedir acceso a la API alfa de Google Trends; decidir sobre Roblox games/v1 (por confirmar) | Bajo hoy | Bajo |

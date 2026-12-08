# Ludoradar

Página que pone lado a lado Steam, PlayStation, Nintendo, Xbox y Epic: consolas
vendidas, usuarios, lo más popular, más vendido y más deseado de cada tienda, y jugadores de Steam en vivo. Sin dependencias: Python 3 (solo biblioteca estándar) y
ECharts 5.5.1 incluido en `web/vendor/` (bajado de jsDelivr), así que la página
funciona sin internet.

## Estructura

| Ruta | Qué es |
|---|---|
| `collector/collect.py` | Recolector: consulta Steam, Xbox y Epic, guarda en SQLite y exporta JSON |
| `collector/site_static.py` | Escribe el bloque «Datos clave» en texto dentro de `index.html`, la fecha del JSON-LD, `robots.txt` y `sitemap.xml` |
| `collector/games.py` | Páginas por juego (`web/juego/<slug>/`) e índice `web/juegos/`; las que tienen poco dato llevan `noindex` y no entran al sitemap |
| `collector/pages.py` | Resumen semanal (`web/semana/`), comparaciones de consolas (`web/comparar/`) y Acerca de (`web/acerca/`) |
| `collector/i18n.py` | Idioma de las páginas generadas: el sitio está en español (`/`) y en inglés (`/en/`), con las mismas páginas en las dos rutas (`juego/` → `en/game/`, `juegos/` → `en/games/`, `semana/` → `en/week/`, `comparar/` → `en/compare/`, `acerca/` → `en/about/`), etiquetas hreflang y botón ES/EN |
| `collector/home_en.py` | Arma `web/en/index.html` a partir de `web/index.html` traduciendo sus textos. Si cambias un texto de la portada, agrega su traducción aquí (el recolector avisa en la consola qué textos quedaron sin traducir) |
| `collector/ogimg.py` | Imagen para compartir de cada página (1200×630, con Pillow; sin Pillow se usa `web/og.png`) |
| `data/estado/` | Registro de juegos publicados (para que su página no desaparezca) y semanas cerradas; vive en la caché de Actions |
| `collector/indexnow.py` | Avisa a Bing por IndexNow de las páginas del sitemap (en cada push y una vez al día); la clave es `web/<clave>.txt` |
| `site.json` | URL pública del sitio (para canonical, Open Graph y sitemap). En GitHub Actions se toma sola |
| `.github/workflows/publicar.yml` | Recolecta y publica en GitHub Pages |
| `data/telemetria.db` | Base de datos SQLite con el historial (se crea sola) |
| `web/index.html`, `web/styles.css`, `web/app.js` | La página |
| `web/data/steam.json` | Datos de Steam que genera el recolector |
| `web/data/nintendo.json` | Ventas oficiales de juegos de Nintendo, capturadas a mano |
| `web/data/stores.json` | Steam más vendidos de la semana (mundial, EE.UU. y España) y más deseados, y juegos gratis de Epic, que genera el recolector |
| `web/data/fortnite.json` | Jugadores de Fortnite por hora (historial en SQLite, tabla `fortnite`) e islas mejor clasificadas por género, de la Fortnite Data API de Epic |
| `web/data/interest.json` | Visitas diarias en Wikipedia (es/en, API de Wikimedia), búsquedas de videojuegos en tendencia en Google (RSS de Trends, MX y EE.UU., 7 días) y top 10 de juegos para iPhone en México (feed clásico de Apple, sin documentar; puede desaparecer) |
| `web/data/hwsurvey.json` | Encuesta mensual de hardware y software de Steam (página pública de Valve, sin API): tarjetas de video, RAM, VRAM, sistema, idioma, resolución y visores VR, más un historial por mes |
| `web/data/twitch.json` | Espectadores por hora de los juegos más vistos en Twitch (API Helix; historial en SQLite, tabla `twitch`). Requiere claves |
| `web/data/igdb.json` | Próximos lanzamientos con más seguidores y juegos más agregados a «Want to Play» en IGDB. Requiere claves |
| `web/data/prices.json` | Precio y descuento en Steam México (MXN) y EE.UU. (USD) de los juegos que sigue Ludoradar; se renueva cada 6 horas |
| `web/data/xbox.json` | Rankings de la tienda de Xbox (más populares y más deseados), que genera el recolector |
| `web/data/platforms.json` | Consolas vendidas (Nintendo, Sony), PS5 por trimestre, curvas acumuladas desde el lanzamiento (Switch, Switch 2, PS4, PS5), cifras oficiales de editoras (`publishers`: Take-Two, Sony, Roblox, Circana) y precios oficiales de consolas y suscripciones (`official_prices`), usuarios de PlayStation y ranking de PS Store, capturados a mano |
| `web/vendor/echarts-5.5.1.min.js` | Librería de gráficas (Apache 2.0) |

## Uso

Capturar datos una vez:

```bash
python3 collector/collect.py
```

Dejarlo capturando cada 15 minutos (hasta Ctrl+C):

```bash
python3 collector/collect.py --loop 15
```

Ver la página en http://127.0.0.1:8787:

```bash
python3 -m http.server 8787 --bind 127.0.0.1 --directory web
```

La página no funciona abriendo `index.html` con doble clic: el navegador
bloquea la lectura de los JSON desde `file://`.

Con `--strict` el recolector termina con error si alguna fuente falló (lo usa
GitHub Actions para avisarte por correo). Si una tienda falla, se conserva su
último dato y la página muestra «Datos atrasados» arriba cuando una fuente
automática lleva más de 24 horas sin actualizarse.

## Publicar en GitHub Pages

1. Crea un repositorio público y sube el proyecto a la rama `main`.
2. En el repositorio: Settings → Pages → Source: **GitHub Actions**.
3. Actions → «Recolectar y publicar» → Run workflow. Cada push a `main` también publica.
4. Cambia la URL de `site.json` por la real (`https://<usuario>.github.io/<repo>/`).
5. El horario ya está activo: se pide cada hora (minuto 7, UTC), pero GitHub retrasa los horarios y en la práctica corre unas pocas veces al día. El día 1 de cada mes
   hace un commit vacío, porque GitHub apaga los horarios tras 60 días sin commits.

## Buscadores (Google y Bing)

1. Entra a <https://search.google.com/search-console>, agrega una propiedad de tipo
   **Prefijo de URL** con `https://ricardoaraoz.github.io/GamePulse/` y elige el método
   **Etiqueta HTML**.
2. Copia solo el código del `content="..."` y pégalo en `google_verification` de `site.json`.
3. Sube el cambio (o corre el flujo) y presiona **Verificar** en Search Console.
4. En Sitemaps, envía `sitemap.xml`.
5. Bing: en <https://www.bing.com/webmasters> puedes importar el sitio desde Search Console;
   si te pide etiqueta, va en `bing_verification`.

## Visitas (GoatCounter)

La página cuenta visitas con [GoatCounter](https://www.goatcounter.com): sin cookies ni datos personales,
así que no necesita aviso de cookies. Muestra de dónde llega la gente, incluidos ChatGPT (`chatgpt.com`),
Perplexity, Copilot y Google. Para activarlo, crea la cuenta y pon su código en `site.json`
(`"goatcounter": "gamepulse"` para `gamepulse.goatcounter.com`). Vacío, no se carga nada.

## Imagen para compartir

`web/og.png` (1200×630) es la vista previa en WhatsApp, X, Discord, etc. Su fuente es
`assets/og.html`; para regenerarla:

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless --hide-scrollbars --window-size=1200,630 --screenshot=web/og.png "file://$PWD/assets/og.html"
```

El historial SQLite vive en la caché de GitHub Actions, no en el repositorio, para
que este no crezca en cada corrida. Una vez al día (y en cada push) se copia a la rama
`respaldo` (un solo commit, que se reemplaza). Si GitHub borra la caché, la siguiente
corrida recupera el historial de esa rama.

## Historial

La API de Steam solo da los jugadores de este momento. El historial lo arma el
recolector desde la primera vez que se corre, así que las gráficas de líneas se
llenan con el tiempo. 100 juegos cada 15 minutos son unas 9,600 llamadas al día;
el límite de Steam es 100,000.

Para que capture aunque no tengas la terminal abierta, prográmalo con `cron`
(`crontab -e`):

```
*/15 * * * * cd /Users/ricardoaraoz/Documents/TelemetriaVideoJuegos && /usr/bin/env python3 collector/collect.py >> data/collector.log 2>&1
```

## Actualizar Nintendo

Nintendo publica cada trimestre en
<https://www.nintendo.co.jp/ir/en/finance/software/index.html>. Actualiza las
cifras y la fecha `as_of` de cada consola en `web/data/nintendo.json`.

## Actualizar plataformas

En `web/data/platforms.json`, con la fecha de cada dato:

- Consolas Nintendo: <https://www.nintendo.co.jp/ir/en/finance/hard_soft/index.html> (trimestral).
- Consolas PlayStation, total y por trimestre: <https://sonyinteractive.com/en/our-company/business-data-sales/> (trimestral).
- Usuarios activos de PlayStation: reporte trimestral de Sony. Sony bloquea la descarga automática de sus PDFs, así que la cifra actual se tomó de la cobertura de GamesBeat.
- Xbox: Microsoft no publica consolas vendidas ni usuarios. Cada trimestre agrega a `xbox.content_services_yoy` el cambio % de «Xbox content and services revenue» de su comunicado de resultados (Exhibit 99.1 en SEC EDGAR, CIK 789019).
- Xbox, estimados (se muestran con la etiqueta «Estimado» y borde punteado): consolas Series X|S en la entrada `xsx` de `hardware` (`estimate: true`, con sus fuentes en `estimate_sources`: John Welfare/Install Base y VGChartz <https://www.vgchartz.com/charts/platform_totals/Hardware.php>), y suscriptores de Game Pass en `xbox.estimates.game_pass` (34 M oficial de feb 2024, que incluye Core; ≈ 30 M reportado por el WSJ en jul 2026, sin confirmar). No hay cifra pública de usuarios activos de Xbox.
- Ranking de PS Store: post mensual «PlayStation Store: <mes>'s top downloads» en blog.playstation.com.

## Fuentes

- Steam: `ISteamChartsService/GetMostPlayedGames` y `ISteamUserStats/GetNumberOfCurrentPlayers` (sin key).
- Usuarios conectados a toda la plataforma Steam: la serie que trae embebida <https://store.steampowered.com/charts/> (cada 30 min, últimas 72 h). El recolector la guarda en la tabla `online` para acumular más historial.
- Nombres de juegos: `store.steampowered.com/api/appdetails`; si la tienda no muestra el juego en tu región, se usa el nombre de SteamSpy. Se guardan en la base para no repetir.
- El pico de jugadores y el puesto de la semana anterior vienen del corte diario de Steam, que llega con unos 2 días de retraso.
- Nintendo IR: Top Selling Title Sales Units.
- Steam más vendidos: `IStoreTopSellersService/GetWeeklyTopSellers` (sin key), por ingresos de la semana. Sin país en el nivel superior da la lista mundial; con `country_code` arriba da la de ese país (EE.UU., España…). Para México, Argentina, Chile y Colombia Steam responde vacío.
- Fortnite: `api.fortnite.com/ecosystem/v1` (pública, sin clave): `/metrics/hour` (7 días) y `/genres/{slug}/rankings`. Los modos propios de Epic no están en esta API.
- Steam precios: `store.steampowered.com/api/appdetails?filters=price_overview&cc=mx|us` (varios juegos por llamada, sin key).
- Steam más deseados: búsqueda «Top Wishlisted» de la tienda (`filter=popularwishlist`).
- Epic Games Store: promoción semanal de juegos gratis (`freeGamesPromotions`). Epic no publica jugadores ni ventas, y sus listas de más vendidos bloquean la lectura automática.
- PlayStation Store: las preventas solo salen de una API interna no pública, por eso no se incluyen.
- Tienda de Xbox: <https://www.xbox.com/en-US/games/browse> ordenada por «Most Popular» y «Most Wishlisted», filtrada a Xbox Series X|S. El recolector lee los datos que la página trae embebidos y guarda cada captura en la tabla `xbox_ranks`.

Famitsu (`famitsu` en `platforms.json`): extracto breve del top semanal de Japón, capturado a mano con su fuente. Los términos de Famitsu prohíben copiar su sitio, así que no se lee de forma automática ni se reproduce la lista completa.

## Claves de Twitch e IGDB (opcional)

Las tarjetas de Twitch y de IGDB aparecen solas en cuanto hay datos; sin claves, el recolector las omite.

1. En https://dev.twitch.tv/console registra una aplicación (Category: Analytics Tool, OAuth Redirect URL: `http://localhost`, Client Type: Confidential). Twitch pide tener activada la verificación en dos pasos.
2. Copia el **Client ID** y genera un **Client Secret**.
3. Guárdalos como secretos del repositorio (pide cada valor y no queda en el historial de la terminal):

```bash
gh secret set TWITCH_CLIENT_ID -R RicardoAraoz/GamePulse
gh secret set TWITCH_CLIENT_SECRET -R RicardoAraoz/GamePulse
```

Para probar en local, expórtalos como variables de entorno antes de correr `collector/collect.py`. IGDB pide citar la fuente (enlace a IGDB.com), que ya está en la tarjeta.

## Mudanza a Cloudflare Pages con dominio propio y repositorio privado

El workflow ya está preparado: publica en Cloudflare Pages en cuanto existan sus claves, y sigue publicando en GitHub Pages hasta que lo apagues. Cloudflare aplica las cabeceras de seguridad de `web/_headers` (se genera solo, con la misma CSP de las páginas).

1. **Cuenta.** En https://dash.cloudflare.com crea la cuenta y activa la verificación en dos pasos. El proyecto de Pages (`ludoradar`) lo crea el workflow solo la primera vez.
2. **Token.** En *My Profile → API Tokens → Create Token* usa la plantilla *Edit Cloudflare Workers* o un token personalizado con permiso *Account → Cloudflare Pages → Edit*. Copia también tu *Account ID* (aparece en la página de inicio de la cuenta).
3. **Secretos en GitHub** (cada comando pide el valor):

```bash
gh secret set CLOUDFLARE_API_TOKEN -R RicardoAraoz/GamePulse
gh secret set CLOUDFLARE_ACCOUNT_ID -R RicardoAraoz/GamePulse
```

   La siguiente corrida publica en `https://ludoradar.pages.dev/`. Revisa que todo se vea bien ahí.
4. **Dominio.** Cómpralo (Cloudflare Registrar lo vende a precio de costo) y conéctalo en el proyecto: *Custom domains → Set up a custom domain*. Activa el bloqueo del registrador y DNSSEC.
5. **Avisar al sitio de su dirección nueva:**

```bash
gh variable set SITE_URL -R RicardoAraoz/GamePulse --body "https://TU-DOMINIO/"
```

   y cambia `"url"` en `site.json`. En Google Search Console y Bing Webmaster Tools agrega el dominio nuevo y envía su sitemap.
6. **Apagar GitHub Pages** (ahorra minutos de Actions):

```bash
gh variable set GITHUB_PAGES -R RicardoAraoz/GamePulse --body off
```

7. **Repositorio privado y redirección de la dirección vieja.** Renombra este repositorio (p. ej. `ludoradar-src`) y hazlo privado. Crea un repositorio público nuevo llamado `GamePulse` (el nombre viejo, para que sus direcciones sigan funcionando) con las páginas de `python3 collector/redirect_site.py https://TU-DOMINIO/ ../GamePulse-redireccion` y activa GitHub Pages en él («Deploy from a branch»). Así `ricardoaraoz.github.io/GamePulse/...` manda cada página a su ruta en el dominio nuevo.
8. **Minutos de Actions.** Un repositorio privado gratis tiene 2,000 minutos al mes. Cada corrida cuesta ~2 minutos (~1,450 al mes cada hora) con GitHub Pages apagado; con los dos destinos activos se pasaría del límite.
9. Cuando el dominio funcione bien en HTTPS, sube `Strict-Transport-Security` en `collector/site_static.py` de `max-age=300` a `max-age=63072000`.

"""Genera un sitio de redirección para la dirección vieja (ricardoaraoz.github.io/GamePulse/).

Cuando el sitio se mude a un dominio propio y este repositorio pase a privado, GitHub Pages deja de
servirlo. Para no perder visitas ni posicionamiento, la dirección vieja se puede servir desde un
repositorio público nuevo llamado «GamePulse» que solo contenga estas páginas: cada una manda al
visitante (y a Google) a la misma ruta en el dominio nuevo.

Uso:
    python3 collector/site_static.py                     # primero, para tener web/ completo
    python3 collector/redirect_site.py https://ludoradar.com/ ../GamePulse-redireccion
"""

import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"

PAGE = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <title>GamePulse ahora es Ludoradar</title>
  <link rel="canonical" href="{url}">
  <meta http-equiv="refresh" content="0; url={url}">
  <meta name="viewport" content="width=device-width, initial-scale=1">
</head>
<body>
  <p>GamePulse ahora es Ludoradar: <a href="{url}">{url}</a>. / GamePulse is now Ludoradar: <a href="{url}">{url}</a>.</p>
</body>
</html>
"""

# Para rutas que no existen como archivo: conserva la ruta al mandar al dominio nuevo
NOT_FOUND = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <title>GamePulse ahora es Ludoradar</title>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <script>
    var p = location.pathname.replace(/^\\/GamePulse\\/?/, "");
    location.replace({base} + p + location.search + location.hash);
  </script>
</head>
<body>
  <p>GamePulse ahora es Ludoradar: <a href={base_attr}>{base_text}</a>.</p>
</body>
</html>
"""


def main():
    if len(sys.argv) != 3 or not sys.argv[1].startswith("https://"):
        sys.exit("Uso: python3 collector/redirect_site.py https://dominio-nuevo/ carpeta-de-salida")
    base = sys.argv[1].rstrip("/") + "/"
    out = Path(sys.argv[2]).resolve()
    if out == WEB or WEB in out.parents:
        sys.exit("La carpeta de salida no puede estar dentro de web/")
    n = 0
    for page in WEB.rglob("*.html"):
        rel = page.relative_to(WEB).as_posix()
        path = rel[: -len("index.html")] if rel.endswith("index.html") else rel
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(PAGE.format(url=html.escape(base + path)), encoding="utf-8")
        n += 1
    import json
    (out / "404.html").write_text(NOT_FOUND.format(base=json.dumps(base), base_attr=f'"{html.escape(base)}"',
                                                   base_text=html.escape(base)), encoding="utf-8")
    (out / "robots.txt").write_text("User-agent: *\nAllow: /\n", encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    print(f"{n} páginas de redirección en {out} → {base}")


if __name__ == "__main__":
    main()

"""Avisa a Bing (y a los demás buscadores de IndexNow) de las páginas publicadas.

IndexNow es el protocolo oficial de Bing para avisar de URLs nuevas o cambiadas; Copilot usa el
índice de Bing. Lee el sitemap ya publicado y manda sus URLs. La clave es pública por diseño: el
archivo web/<clave>.txt demuestra que el sitio es nuestro.

GitHub Actions lo corre después de publicar: en cada push y una vez al día (las cifras cambian
cada hora, pero avisar cada hora de las mismas páginas sería ruido para los buscadores).
"""
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone

KEY = "6d232ba3e8b074ddefa5db92c97ed3e2"


def main(site):
    if "--daily" in sys.argv and datetime.now(timezone.utc).hour != 6:
        print("IndexNow: solo se avisa una vez al día (06 UTC)")
        return
    with urllib.request.urlopen(f"{site}sitemap.xml", timeout=30) as r:
        urls = re.findall(r"<loc>([^<]+)</loc>", r.read().decode("utf-8"))
    host = site.split("/")[2]
    body = json.dumps({"host": host, "key": KEY, "keyLocation": f"{site}{KEY}.txt", "urlList": urls[:10000]}).encode()
    req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body,
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print(f"IndexNow: {len(urls)} URLs enviadas, respuesta {r.status}")
    except urllib.error.HTTPError as err:
        print(f"IndexNow: respuesta {err.code} {err.read()[:200]!r}")  # no detiene la publicación


if __name__ == "__main__":
    s = next(a for a in sys.argv[1:] if a.startswith("http"))
    main(s if s.endswith("/") else s + "/")

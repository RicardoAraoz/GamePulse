"""Idioma de las páginas generadas (español en /, inglés en /en/).

Una sola fuente para el idioma activo, las fechas, las cifras y las rutas. Los módulos
leen el idioma al momento de llamar (i18n.LANG), nunca al importar.

Las rutas se escriben siempre en español ("juego/x/") y aquí se traducen:
  es: juego/x/   ->   en: en/game/x/
"""
LANG = "es"

MONTHS = {"es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
                 "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
          "en": ["January", "February", "March", "April", "May", "June", "July",
                 "August", "September", "October", "November", "December"]}
SEG = {"juego": "game", "juegos": "games", "semana": "week", "comparar": "compare", "acerca": "about", "legal": "legal"}


def set_lang(lang):
    global LANG
    LANG = lang


def is_en():
    return LANG == "en"


def T(es, en):
    return en if LANG == "en" else es


def fdate(iso, lang=None):
    """«4 de diciembre de 2026» / «December 4, 2026»; con solo año-mes: «diciembre de 2026» / «December 2026»."""
    lang = lang or LANG
    y, m, *d = iso.split("-")
    mo = MONTHS[lang][int(m) - 1]
    if lang == "en":
        return f"{mo} {int(d[0])}, {y}" if d else f"{mo} {y}"
    return f"{int(d[0])} de {mo} de {y}" if d else f"{mo} de {y}"


def mill(v, dec=2, lang=None):
    txt = f"{v:,.{dec}f}"
    if "." in txt:
        txt = txt.rstrip("0").rstrip(".")
    return txt + (" million" if (lang or LANG) == "en" else " millones")


def seg(name):
    """Segmento de ruta en el idioma activo: seg("juego") -> "game" en inglés."""
    return SEG.get(name, name) if LANG == "en" else name


def to_lang(es_path, lang=None):
    """Ruta en español -> ruta del idioma pedido (con el prefijo en/)."""
    if (lang or LANG) != "en":
        return es_path
    parts = es_path.split("/")
    if parts and parts[0] in SEG:
        parts[0] = SEG[parts[0]]
    return "en/" + "/".join(parts)


def rels(es_path):
    """(root, home): prefijo relativo hasta la raíz del sitio (archivos) y hasta la portada del idioma (enlaces)."""
    depth = to_lang(es_path).count("/")
    root = "../" * depth
    return root, root + ("en/" if LANG == "en" else "")


def alternates(base, es_path):
    """hreflang recíprocos de una página: español, inglés y la versión por defecto (español)."""
    es, en = base + to_lang(es_path, "es"), base + to_lang(es_path, "en")
    return (f'  <link rel="alternate" hreflang="es" href="{es}">\n'
            f'  <link rel="alternate" hreflang="en" href="{en}">\n'
            f'  <link rel="alternate" hreflang="x-default" href="{es}">\n')


def switch_link(es_path):
    """Botón ES/EN que lleva a la misma página en el otro idioma."""
    root, _ = rels(es_path)
    if LANG == "en":
        return f'<a class="lang" href="{root}{to_lang(es_path, "es")}" hreflang="es" lang="es" title="Versión en español">ES</a>'
    return f'<a class="lang" href="{root}{to_lang(es_path, "en")}" hreflang="en" lang="en" title="English version">EN</a>'


def local(es_path):
    """Ruta relativa a la portada del idioma activo: "juego/x/" -> "game/x/" en inglés."""
    p = to_lang(es_path)
    return p[3:] if p.startswith("en/") else p

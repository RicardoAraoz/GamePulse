"""Imágenes para compartir (1200×630) de cada página: la vista previa en WhatsApp, X, Discord…

Usa Pillow si está instalado (GitHub Actions lo instala); si no, las páginas usan la imagen
general web/og.png. Mismo estilo que assets/og.html: fondo negro, marca y una cifra grande.
"""
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # sin Pillow no hay imágenes por página
    Image = None

W, H = 1200, 630
BG, CARD, INK, INK2, LINE = "#000000", "#1c1c1e", "#f5f5f7", "#a1a1a6", "#38383a"
BRAND = {"steam": "#4ba3dd", "playstation": "#3889f2", "nintendo": "#ff5a63", "xbox": "#1f9a3a", "epic": "#e5e5e5"}
MARK = [(255, 90, 99), (56, 137, 242), (31, 154, 58)]

FONTS_BOLD = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf"]
FONTS_REG = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
             "/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf"]
_cache = {}


def available():
    return Image is not None


def font(size, bold=True):
    k = (size, bold)
    if k not in _cache:
        for p in (FONTS_BOLD if bold else FONTS_REG):
            if Path(p).exists():
                _cache[k] = ImageFont.truetype(p, size)
                break
        else:
            _cache[k] = ImageFont.load_default(size=size)
    return _cache[k]


def fit(draw, text, size, max_w, bold=True, min_size=40):
    """Reduce la letra hasta que el texto quepa en max_w (máx. 2 líneas)."""
    while True:
        f = font(size, bold)
        lines = wrap(draw, text, f, max_w)
        if (len(lines) <= 2 and all(draw.textlength(ln, font=f) <= max_w for ln in lines)) or size <= min_size:
            return f, lines[:2]
        size -= 4


def wrap(draw, text, f, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = f"{cur} {w}".strip()
        if draw.textlength(t, font=f) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def mark(img, x, y, s=52):
    """El logotipo: cuadro con degradado y la línea de pulso."""
    grad = _cache.get(("mark", s))
    if grad is None:
        grad = _cache[("mark", s)] = Image.new("RGB", (s, s))
        px = grad.load()
        for i in range(s):
            for j in range(s):
                t = (i + j) / (2 * s - 2)
                a, b, u = (MARK[0], MARK[1], t / 0.55) if t < 0.55 else (MARK[1], MARK[2], (t - 0.55) / 0.45)
                px[i, j] = tuple(int(a[k] + (b[k] - a[k]) * u) for k in range(3))
    m = Image.new("L", (s, s), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, s - 1, s - 1), radius=int(s * 0.27), fill=255)
    img.paste(grad, (x, y), m)
    d = ImageDraw.Draw(img)
    pts = [(2, 14), (6, 9), (9, 12), (13, 5), (18, 10)]
    k, o = s * 0.58 / 20, s * 0.21
    d.line([(x + o + px_ * k, y + o + py * k) for px_, py in pts], fill="#ffffff", width=max(3, s // 16), joint="curve")


def render(path, title, value, metric, rows=(), kicker="", foot=""):
    """title: nombre grande; value/metric: la cifra principal; rows: [(brand, etiqueta, texto)] para la tarjeta."""
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    mark(img, 80, 64)
    d.text((148, 72), "GamePulse", font=font(34), fill=INK)
    left_w = 600 if rows else 1040
    y = 170
    if kicker:
        d.text((80, y), kicker, font=font(26, False), fill=INK2)
        y += 46
    f, lines = fit(d, title, 64, left_w)
    for ln in lines:
        d.text((80, y), ln, font=f, fill=INK)
        y += int(f.size * 1.12)
    y += 22
    if value:
        fv, _ = fit(d, value, 76, left_w, min_size=44)
        d.text((80, y), value, font=fv, fill=INK)
        y += int(fv.size * 1.15)
    if metric:
        fm, ml = fit(d, metric, 28, left_w, bold=False, min_size=22)
        for ln in ml:
            d.text((80, y), ln, font=fm, fill=INK2)
            y += int(fm.size * 1.3)
    if foot:
        d.text((80, H - 70), foot, font=font(22, False), fill=INK2)
    if rows:
        x0, x1, y0 = 730, W - 70, 150
        h = 44 + 74 * len(rows[:5])
        d.rounded_rectangle((x0, y0, x1, y0 + h), radius=30, fill=CARD)
        yy = y0 + 40
        for i, (brand, label, text) in enumerate(rows[:5]):
            d.ellipse((x0 + 34, yy + 9, x0 + 46, yy + 21), fill=BRAND.get(brand, INK2))
            d.text((x0 + 58, yy), label, font=font(22), fill=INK)
            ft = font(22, False)
            tw = d.textlength(text, font=ft)
            d.text((x1 - 34 - tw, yy), text, font=ft, fill=INK2)
            if i < len(rows) - 1:
                d.line((x0 + 34, yy + 52, x1 - 34, yy + 52), fill=LINE, width=1)
            yy += 74
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "PNG", optimize=True)
    return True

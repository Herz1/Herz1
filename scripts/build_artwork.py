"""Build the HZ-0283 "doujin CD" profile artwork (header + colophon templates).

Run locally when the artwork changes; CI does not need it. All visible CJK and
display type is outlined into <path> so the SVGs render identically everywhere
(GitHub shows README images through <img>, which cannot load web fonts).

    python scripts/build_artwork.py --jp <ShipporiMinchoB1-ExtraBold.ttf> --sc <SourceHanSerifSC-SemiBold.otf>

Fonts (both SIL OFL 1.1): Shippori Mincho B1 (FONTDASU), Source Han Serif SC (Adobe).
"""

import argparse
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"

THEMES = {
    "light": dict(table="#EDE7DB", sleeve="#F8F4EB", ink="#1C1B19", muted="#6A645A", line="#D9D0BF",
                  obi="#B83B32", obi_dark="#97302A", obi_text="#FBF5EA",
                  disc="#D9D6CF", disc_edge="#A9A498", sheen=".75", hole="#EDE7DB", shadow="#5A4A35", grain=".05"),
    "dark": dict(table="#0E0D0C", sleeve="#191815", ink="#ECE6DA", muted="#B0A99D", line="#3A362F",
                 obi="#C84B3C", obi_dark="#A33D31", obi_text="#FBF3E6",
                 disc="#5A5750", disc_edge="#8C877D", sheen=".38", hole="#0E0D0C", shadow="#000000", grain=".07"),
}

# EAN-13 with a 20–29 "restricted circulation" prefix: scannable, never a real product.
EAN_BODY = "200283039018"
EAN_L = ["0001101", "0011001", "0010011", "0111101", "0100011", "0110001", "0101111", "0111011", "0110111", "0001011"]
EAN_R = ["".join("1" if b == "0" else "0" for b in code) for code in EAN_L]
EAN_G = [code[::-1] for code in EAN_R]
EAN_PARITY = ["LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG", "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL"]


def ean13(body):
    total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(body))
    digits = body + str((10 - total % 10) % 10)
    left = "".join((EAN_L if p == "L" else EAN_G)[int(d)] for p, d in zip(EAN_PARITY[int(digits[0])], digits[1:7]))
    right = "".join(EAN_R[int(d)] for d in digits[7:])
    modules = "101" + left + "01010" + right + "101"
    guards = set(range(3)) | set(range(45, 50)) | set(range(92, 95))
    return digits, modules, guards


class Font:
    def __init__(self, path):
        self.font = TTFont(path)
        self.cmap = self.font.getBestCmap()
        self.glyphs = self.font.getGlyphSet()
        self.upm = self.font["head"].unitsPerEm
        self.vert = {}
        if "GSUB" in self.font:
            gsub = self.font["GSUB"].table
            for record in gsub.FeatureList.FeatureRecord:
                if record.FeatureTag not in ("vert", "vrt2"):
                    continue
                for index in record.Feature.LookupListIndex:
                    for sub in gsub.LookupList.Lookup[index].SubTable:
                        sub = getattr(sub, "ExtSubTable", sub)
                        self.vert.update(getattr(sub, "mapping", {}) or {})

    def glyph(self, char, vertical=False):
        name = self.cmap[ord(char)]
        return self.vert.get(name, name) if vertical else name

    def outline(self, name, x, y, size):
        s = size / self.upm
        pen = SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        self.glyphs[name].draw(TransformPen(pen, (s, 0, 0, -s, x, y)))
        return pen.getCommands()

    def advance(self, char, size):
        return self.glyphs[self.glyph(char)].width * size / self.upm

    def width(self, text, size, tracking=0):
        return sum(self.advance(c, size) + tracking for c in text) - tracking

    def line(self, text, x, y, size, tracking=0, anchor="start"):
        if anchor == "end":
            x -= self.width(text, size, tracking)
        elif anchor == "middle":
            x -= self.width(text, size, tracking) / 2
        parts = []
        for char in text:
            if char != " ":
                parts.append(self.outline(self.glyph(char), x, y, size))
            x += self.advance(char, size) + tracking
        return "".join(parts)

    def column(self, text, cx, top, size, leading=0):
        """Vertical (tategaki) column: full-width cells, vert alternates for punctuation."""
        parts, y = [], top
        for char in text:
            name = self.glyph(char, vertical=True)
            adv = self.glyphs[name].width * size / self.upm
            parts.append(self.outline(name, cx - adv / 2, y + size * 0.88, size))
            y += size + leading
        return "".join(parts)


def barcode(x, y, w, h, t):
    digits, modules, guards = ean13(EAN_BODY)
    unit = w / len(modules)
    bars = []
    for i, bit in enumerate(modules):
        if bit == "1":
            bars.append(f'<rect x="{x + i * unit:.2f}" y="{y}" width="{unit:.2f}" height="{h + (6 if i in guards else 0)}"/>')
    text_y = y + h + 12
    label = (f'<text x="{x - 4:.1f}" y="{text_y}" text-anchor="end">{digits[0]}</text>'
             f'<text x="{x + unit * 24:.1f}" y="{text_y}" text-anchor="middle" letter-spacing="1.4">{digits[1:7]}</text>'
             f'<text x="{x + unit * 71:.1f}" y="{text_y}" text-anchor="middle" letter-spacing="1.4">{digits[7:]}</text>')
    return (f'<g fill="{t["ink"]}">{"".join(bars)}</g>'
            f'<g fill="{t["ink"]}" font-family="{MONO}" font-size="9.5">{label}</g>')


def header(jp, sc, t):
    W, H = 960, 300
    edge = 784                        # right edge of the sleeve
    cx, cy, r = 818, 150, 118         # disc peeking out of the sleeve
    obi_w = 80
    tx = 124                          # left margin of the sleeve typography
    title = jp.line("Herz1", tx - 3, 186, 118, tracking=-1)
    reading = jp.column("ヘルツ", tx - 3 + jp.width("Herz1", 118, -1) + 18, 82, 14, leading=3)
    subtitle = sc.line("把喜欢的事，写成能打开的页面。", tx, 228, 19, tracking=0.6)
    obi_r = jp.column("深夜の演算と、", obi_w - 24, 48, 17, leading=1)
    obi_l = jp.column("推しへの遠征", obi_w - 56, 66, 17, leading=1)
    obi_ed = jp.line("自主制作盤", obi_w / 2, 228, 12.5, tracking=0.5, anchor="middle")
    label = jp.line("HZ", cx, cy - 22, 15, tracking=1, anchor="middle")
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="HERZ1 — HZ-0283 · 深夜の演算と、推しへの遠征。把喜欢的事，写成能打开的页面。">
  <title>HERZ1 · HZ-0283</title>
  <defs>
    <filter id="grain" x="0" y="0" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="283" stitchTiles="stitch"/>
      <feColorMatrix values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 {t['grain']} 0"/>
      <feComposite in2="SourceGraphic" operator="in"/>
    </filter>
    <linearGradient id="sleeveShadow" x2="1"><stop stop-color="{t['shadow']}" stop-opacity=".22"/><stop offset="1" stop-color="{t['shadow']}" stop-opacity="0"/></linearGradient>
    <linearGradient id="obiShadow" x2="1"><stop stop-color="{t['shadow']}" stop-opacity=".16"/><stop offset="1" stop-color="{t['shadow']}" stop-opacity="0"/></linearGradient>
    <linearGradient id="gloss" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".2"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="silver" x1="0" y1="0" x2="1" y2="1">
      <stop offset=".18" stop-color="#fff" stop-opacity="0"/><stop offset=".36" stop-color="#fff" stop-opacity="{t['sheen']}"/>
      <stop offset=".46" stop-color="#fff" stop-opacity="0"/><stop offset=".7" stop-color="#fff" stop-opacity="0"/>
      <stop offset=".8" stop-color="#fff" stop-opacity="{float(t['sheen']) * .5:.2f}"/><stop offset=".9" stop-color="#fff" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="frame"><rect width="{W}" height="{H}" rx="6"/></clipPath>
  </defs>
  <style>
    .slide {{animation:slide 1s cubic-bezier(.16,1,.3,1) both}}
    .spin {{transform-origin:{cx}px {cy}px;animation:spin 9s linear infinite}}
    .gloss {{animation:gloss 11s cubic-bezier(.45,0,.2,1) infinite}}
    @keyframes slide {{from {{transform:translateX(-60px)}} to {{transform:none}}}}
    @keyframes spin {{to {{transform:rotate(360deg)}}}}
    @keyframes gloss {{0%,62% {{transform:translateY(-140px)}} 100% {{transform:translateY({H + 40}px)}}}}
    @media (prefers-reduced-motion:reduce) {{.slide,.spin,.gloss {{animation:none}}}}
  </style>
  <g clip-path="url(#frame)">
    <rect width="{W}" height="{H}" fill="{t['table']}"/>

    <!-- disc, label side up: silver lacquer with a fixed highlight; the printed label turns -->
    <g class="slide">
      <circle cx="{cx}" cy="{cy}" r="{r}" fill="{t['disc']}"/>
      <circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#silver)"/>
      <circle cx="{cx}" cy="{cy}" r="{r - .5}" fill="none" stroke="{t['disc_edge']}"/>
      <g class="spin">
        <circle cx="{cx}" cy="{cy}" r="58" fill="none" stroke="{t['obi']}" stroke-width="1.6"/>
        <circle cx="{cx}" cy="{cy}" r="51" fill="{t['obi']}"/>
        <path d="{label}" fill="{t['obi_text']}"/>
        <text x="{cx}" y="{cy + 36}" text-anchor="middle" fill="{t['obi_text']}" font-family="{MONO}" font-size="9" letter-spacing="1.2">HZ-0283</text>
        <path d="M{cx + 30} {cy - 2}h12" stroke="{t['obi_text']}" stroke-width="1.4"/>
      </g>
      <circle cx="{cx}" cy="{cy}" r="21" fill="{t['table']}" fill-opacity=".35"/>
      <circle cx="{cx}" cy="{cy}" r="21" fill="none" stroke="{t['disc_edge']}" stroke-opacity=".7"/>
      <circle cx="{cx}" cy="{cy}" r="15.5" fill="none" stroke="{t['disc_edge']}" stroke-opacity=".5" stroke-dasharray="1.5 1.5"/>
      <circle cx="{cx}" cy="{cy}" r="7.5" fill="{t['hole']}"/>
    </g>

    <!-- sleeve -->
    <rect width="{edge}" height="{H}" fill="{t['sleeve']}"/>
    <rect width="{edge}" height="{H}" filter="url(#grain)"/>
    <rect x="{edge}" width="14" height="{H}" fill="url(#sleeveShadow)"/>
    <path d="M{edge - .5} 0V{H}" stroke="{t['line']}"/>
    <g stroke="{t['muted']}" stroke-opacity=".55" stroke-width=".8">
      <path d="M{edge - 26} 14h12M{edge - 20} 8v12M{edge - 26} {H - 14}h12M{edge - 20} {H - 20}v12"/>
    </g>

    <!-- obi (帯), wrapped over the left edge like a real Japanese CD -->
    <rect x="{obi_w}" width="6" height="{H}" fill="url(#obiShadow)"/>
    <rect width="{obi_w}" height="{H}" fill="{t['obi']}"/>
    <rect width="{obi_w}" height="5" fill="{t['obi_dark']}"/>
    <rect y="{H - 5}" width="{obi_w}" height="5" fill="{t['obi_dark']}"/>
    <g fill="{t['obi_text']}">
      <text x="{obi_w / 2}" y="28" text-anchor="middle" font-family="{MONO}" font-size="10" letter-spacing="2.4" font-weight="700">HERZ1</text>
      <path d="M12 37.5h{obi_w - 24}" stroke="{t['obi_text']}" stroke-opacity=".6" stroke-width=".8"/>
      <path d="{obi_r}"/>
      <path d="{obi_l}"/>
      <path d="M12 206.5h{obi_w - 24}" stroke="{t['obi_text']}" stroke-opacity=".6" stroke-width=".8"/>
      <path d="{obi_ed}"/>
      <text x="{obi_w / 2}" y="250" text-anchor="middle" font-family="{MONO}" font-size="9.5" letter-spacing="1">HZ-0283</text>
      <text x="{obi_w / 2}" y="267" text-anchor="middle" font-family="{MONO}" font-size="9">¥0 · MIT</text>
    </g>
    <rect class="gloss" width="{obi_w}" height="90" fill="url(#gloss)"/>

    <!-- sleeve typography -->
    <g fill="{t['muted']}" font-family="{MONO}" font-size="10" letter-spacing="2.2">
      <text x="{tx}" y="48">HZ-0283 · STEREO · LOCAL-FIRST EDITION</text>
      <text x="{edge - 40}" y="48" text-anchor="end">℗ 2026 HERZ1 WORKS</text>
      <text x="{tx}" y="262">CODE · 3D WORLDS · FAN SITES · PIPELINES</text>
    </g>
    <path d="M{tx} 66.5h22" stroke="{t['obi']}" stroke-width="2"/>
    <path d="{title}" fill="{t['ink']}"/>
    <path d="{reading}" fill="{t['muted']}"/>
    <path d="{subtitle}" fill="{t['ink']}"/>
    {barcode(edge - 164, 210, 112, 34, t)}
  </g>
  <rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="6" fill="none" stroke="{t['line']}"/>
</svg>
'''


COLOPHON_ROWS = [
    ("題名", "Herz1 ／ 深夜の演算と、推しへの遠征"),
    ("発行", "Herz1"),
    ("組版", "Claude · Gemini · Codex"),
    ("印刷", "GitHub Actions"),
    ("刷次", None),
    ("収録", None),
]


def colophon(jp, sc, t):
    W, H = 960, 196
    rows, y0, step = [], 52, 23
    rule_x = 220
    for i, (label, value) in enumerate(COLOPHON_ROWS):
        y = y0 + i * step
        rows.append(f'<path d="{jp.line(label, rule_x, y, 13, tracking=3)}" fill="{t["muted"]}"/>')
        if value:
            rows.append(f'<path d="{jp.line(value, rule_x + 62, y, 13.5, tracking=0.4)}" fill="{t["ink"]}"/>')
    print_y, tracks_y = y0 + 4 * step, y0 + 5 * step
    title = jp.column("奥付", 96, 46, 30, leading=6)
    hanko = jp.line("HZ", 166, 154, 15, anchor="middle")
    welcome = jp.line("本盤の無断複製は、大歓迎です。", W - 48, H - 30, 11.5, tracking=0.6, anchor="end")
    box_x, box_w = W - 248, 200
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="奥付 / Colophon — HZ-0283, printed by GitHub Actions, edition {{{{PRINT}}}}, {{{{DATE}}}}, {{{{TRACKS}}}} public tracks">
  <title>奥付 · HZ-0283</title>
  <rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="6" fill="{t['sleeve']}" stroke="{t['line']}"/>
  <path d="M60 22V{H - 22}" stroke="{t['line']}"/>
  <path d="{title}" fill="{t['ink']}"/>
  <g transform="rotate(-6 166 148)">
    <rect x="147" y="129" width="38" height="38" rx="5" fill="none" stroke="{t['obi']}" stroke-width="2.2"/>
    <path d="{hanko}" fill="{t['obi']}"/>
  </g>
  <path d="M{rule_x - 18} 34V{H - 30}" stroke="{t['obi']}" stroke-width="2"/>
  {''.join(rows)}
  <g font-family="{MONO}" font-size="12" fill="{t['ink']}" letter-spacing=".6">
    <text x="{rule_x + 62}" y="{print_y}">No.{{{{PRINT}}}} <tspan fill="{t['muted']}">· {{{{DATE}}}} · REPRINTED DAILY 20:17 UTC</tspan></text>
    <text x="{rule_x + 62}" y="{tracks_y}">{{{{TRACKS}}}} <tspan fill="{t['muted']}">PUBLIC TRACKS · + TRACK 00 (PRE-GAP)</tspan></text>
  </g>
  <rect x="{box_x + .5}" y="30.5" width="{box_w}" height="78" fill="none" stroke="{t['line']}"/>
  <path d="M{box_x + .5} 52.5h{box_w}" stroke="{t['line']}"/>
  <g font-family="{MONO}" fill="{t['muted']}" letter-spacing="2">
    <text x="{box_x + 14}" y="46" font-size="10" fill="{t['obi']}" font-weight="700">HZ-0283</text>
    <text x="{box_x + box_w - 12}" y="46" font-size="9.5" text-anchor="end">DISC 1/1</text>
    <text x="{box_x + 14}" y="74" font-size="9.5">PRESSED IN LOCALHOST</text>
    <text x="{box_x + 14}" y="94" font-size="9.5">NOT FOR SALE · MIT</text>
  </g>
  <path d="{welcome}" fill="{t['muted']}"/>
</svg>
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--jp", required=True)
    parser.add_argument("--sc", required=True)
    args = parser.parse_args()
    jp, sc = Font(args.jp), Font(args.sc)
    print("EAN-13:", ean13(EAN_BODY)[0])
    for theme, tokens in THEMES.items():
        (ROOT / "scripts" / f"header-flat.{theme}.svg").write_text(header(jp, sc, tokens), encoding="utf-8")
        (ROOT / "scripts" / f"colophon.{theme}.svg").write_text(colophon(jp, sc, tokens), encoding="utf-8")
    print("built flat header reference (scripts/header-flat.*.svg) and colophon templates")


if __name__ == "__main__":
    main()

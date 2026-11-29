"""Build the HZ-0283 "doujin CD" profile artwork (header + colophon templates).

Run locally when the artwork changes; CI does not need it. All visible type is
outlined into <path> so the SVGs render identically everywhere (GitHub serves
README images through <img>, which cannot load web fonts).

    python scripts/build_artwork.py --jp <ShipporiMinchoB1-ExtraBold.ttf> --sc <SourceHanSerifSC-SemiBold.otf>

Fonts (both SIL OFL 1.1): Shippori Mincho B1 (FONTDASU), Source Han Serif SC (Adobe).
"""

import argparse
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent

THEMES = {
    "light": dict(table="#EDE7DB", sleeve="#F8F4EB", ink="#1C1B19", muted="#6F695F", line="#D9D0BF",
                  obi="#B83B32", obi_dark="#97302A", obi_text="#FBF5EA", indigo="#2B5B6C",
                  disc="#E4E1DA", groove="#8C877C", hole="#EDE7DB", shadow="#5A4A35", grain=".05"),
    "dark": dict(table="#0E0D0C", sleeve="#191815", ink="#ECE6DA", muted="#9A9387", line="#34312B",
                 obi="#C84B3C", obi_dark="#A33D31", obi_text="#FBF3E6", indigo="#7FAABA",
                 disc="#2A2824", groove="#C9C2B4", hole="#0E0D0C", shadow="#000000", grain=".07"),
}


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


def barcode(x, y, w, h, seed="HZ0283039018"):
    bars, cursor, code = [], x, [int(c, 36) for c in seed]
    pattern = []
    for value in code:
        pattern += [1 + value % 3, 1 + (value // 3) % 2, 1 + (value // 2) % 3, 1]
    unit = w / (sum(pattern) + 6)
    pattern = [1, 1, 1] + pattern + [1, 1, 1]
    for i, width in enumerate(pattern):
        if i % 2 == 0:
            tall = 6 if i < 3 or i >= len(pattern) - 3 else 0
            bars.append(f'<rect x="{cursor:.2f}" y="{y}" width="{unit * width:.2f}" height="{h + tall}"/>')
        cursor += unit * width
    return "".join(bars)


def header(jp, sc, t, theme):
    W, H = 960, 300
    edge = 784                        # right edge of the sleeve
    cx, cy, r = 818, 150, 118         # disc peeking out of the sleeve
    obi_x, obi_w = 40, 78
    title = jp.line("Herz1", 140, 186, 118, tracking=-1)
    reading = jp.column("ヘルツ", 140 + jp.width("Herz1", 118, -1) + 16, 84, 13, leading=3)
    subtitle = sc.line("把喜欢的事，写成能打开的页面。", 143, 228, 19, tracking=0.6)
    obi_r = jp.column("深夜の演算と、", obi_x + obi_w - 24, 46, 17, leading=1)
    obi_l = jp.column("推しへの遠征。", obi_x + 24, 64, 17, leading=1)
    obi_ed = jp.line("初回限定盤", obi_x + obi_w / 2, 224, 11, tracking=1, anchor="middle")
    label = jp.line("HZ", cx, cy - 15, 13, tracking=1, anchor="middle")
    grooves = "".join(f'<circle r="{rr}"/>' for rr in range(52, 113, 5))
    mono = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="HERZ1 — HZ-0283 · 深夜の演算と、推しへの遠征。把喜欢的事，写成能打开的页面。">
  <title>HERZ1 · HZ-0283</title>
  <defs>
    <filter id="grain" x="0" y="0" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="283" stitchTiles="stitch"/>
      <feColorMatrix values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 {t['grain']} 0"/>
      <feComposite in2="SourceGraphic" operator="in"/>
    </filter>
    <linearGradient id="sleeveShadow" x2="1"><stop stop-color="{t['shadow']}" stop-opacity=".22"/><stop offset="1" stop-color="{t['shadow']}" stop-opacity="0"/></linearGradient>
    <linearGradient id="gloss" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".22"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="iris" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#6fd3e6" stop-opacity="0"/><stop offset=".35" stop-color="#6fd3e6" stop-opacity=".34"/>
      <stop offset=".5" stop-color="#f3c96b" stop-opacity=".30"/><stop offset=".65" stop-color="#e58fc4" stop-opacity=".32"/>
      <stop offset="1" stop-color="#e58fc4" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="obiClip"><rect x="{obi_x}" y="0" width="{obi_w}" height="{H}"/></clipPath>
    <clipPath id="frame"><rect width="{W}" height="{H}" rx="6"/></clipPath>
  </defs>
  <style>
    .slide {{animation:slide 1.6s cubic-bezier(.16,1,.3,1) both}}
    .spin {{transform-origin:{cx}px {cy}px;animation:spin 9s linear infinite}}
    .sheen {{animation:sheen 7s ease-in-out infinite}}
    .gloss {{animation:gloss 11s cubic-bezier(.45,0,.2,1) infinite}}
    @keyframes slide {{from {{transform:translateX(-120px)}} to {{transform:none}}}}
    @keyframes spin {{to {{transform:rotate(360deg)}}}}
    @keyframes sheen {{50% {{opacity:.45}}}}
    @keyframes gloss {{0%,62% {{transform:translateY(-140px)}} 100% {{transform:translateY({H + 40}px)}}}}
    @media (prefers-reduced-motion:reduce) {{.slide,.spin,.sheen,.gloss {{animation:none}}}}
  </style>
  <g clip-path="url(#frame)">
    <rect width="{W}" height="{H}" fill="{t['table']}"/>

    <!-- disc: the label turns, the rainbow sheen stays put like light on a real CD -->
    <g class="slide">
      <g transform="translate({cx} {cy})">
        <circle r="{r}" fill="{t['disc']}"/>
        <g fill="none" stroke="{t['groove']}" stroke-opacity=".16" stroke-width=".8">{grooves}</g>
        <circle r="{r}" fill="none" stroke="{t['groove']}" stroke-opacity=".35"/>
        <path class="sheen" d="M{-r * .72:.1f} {-r * .69:.1f}A{r} {r} 0 0 1 {r * .69:.1f} {-r * .72:.1f}L{r * .2:.1f} {-r * .21:.1f}A{r * .29:.1f} {r * .29:.1f} 0 0 0 {-r * .21:.1f} {-r * .2:.1f}Z" fill="url(#iris)"/>
        <path class="sheen" d="M{r * .72:.1f} {r * .69:.1f}A{r} {r} 0 0 1 {-r * .69:.1f} {r * .72:.1f}L{-r * .2:.1f} {r * .21:.1f}A{r * .29:.1f} {r * .29:.1f} 0 0 0 {r * .21:.1f} {r * .2:.1f}Z" fill="url(#iris)" opacity=".7"/>
      </g>
      <g class="spin">
        <circle cx="{cx}" cy="{cy}" r="44" fill="{t['obi']}"/>
        <circle cx="{cx}" cy="{cy}" r="44" fill="none" stroke="{t['obi_dark']}" stroke-width="1.5"/>
        <path d="{label}" fill="{t['obi_text']}"/>
        <text x="{cx}" y="{cy + 27}" text-anchor="middle" fill="{t['obi_text']}" fill-opacity=".8" font-family="{mono}" font-size="7" letter-spacing="1.6">44.1kHz · 16bit</text>
        <circle cx="{cx}" cy="{cy}" r="17" fill="{t['disc']}" fill-opacity=".9"/>
        <circle cx="{cx}" cy="{cy}" r="7.5" fill="{t['hole']}"/>
      </g>
    </g>

    <!-- sleeve -->
    <rect width="{edge}" height="{H}" fill="{t['sleeve']}"/>
    <rect width="{edge}" height="{H}" filter="url(#grain)"/>
    <rect x="{edge}" width="14" height="{H}" fill="url(#sleeveShadow)"/>
    <path d="M{edge - .5} 0V{H}" stroke="{t['line']}"/>

    <!-- crop marks -->
    <g stroke="{t['muted']}" stroke-opacity=".55" stroke-width=".8">
      <path d="M{edge - 26} 14h12M{edge - 20} 8v12M{edge - 26} {H - 14}h12M{edge - 20} {H - 20}v12"/>
    </g>

    <!-- obi (帯) -->
    <rect x="{obi_x}" width="{obi_w}" height="{H}" fill="{t['obi']}"/>
    <rect x="{obi_x}" width="{obi_w}" height="5" fill="{t['obi_dark']}"/>
    <rect x="{obi_x}" y="{H - 5}" width="{obi_w}" height="5" fill="{t['obi_dark']}"/>
    <g fill="{t['obi_text']}">
      <text x="{obi_x + obi_w / 2}" y="27" text-anchor="middle" font-family="{mono}" font-size="9" letter-spacing="2.4" font-weight="700">HERZ1</text>
      <path d="M{obi_x + 12} 35.5h{obi_w - 24}" stroke="{t['obi_text']}" stroke-opacity=".55" stroke-width=".8"/>
      <path d="{obi_r}"/>
      <path d="{obi_l}" fill-opacity=".92"/>
      <path d="M{obi_x + 12} 204.5h{obi_w - 24}" stroke="{t['obi_text']}" stroke-opacity=".55" stroke-width=".8"/>
      <path d="{obi_ed}"/>
      <text x="{obi_x + obi_w / 2}" y="246" text-anchor="middle" font-family="{mono}" font-size="8.5" letter-spacing="1">HZ-0283</text>
      <text x="{obi_x + obi_w / 2}" y="262" text-anchor="middle" font-family="{mono}" font-size="7.5" fill-opacity=".8">¥0 (MIT)</text>
    </g>
    <rect class="gloss" x="{obi_x}" y="0" width="{obi_w}" height="90" fill="url(#gloss)" clip-path="url(#obiClip)"/>

    <!-- sleeve typography -->
    <g fill="{t['muted']}" font-family="{mono}" font-size="10" letter-spacing="2.2">
      <text x="143" y="48">HZ-0283 · STEREO · LOCAL-FIRST EDITION</text>
      <text x="{edge - 40}" y="48" text-anchor="end">℗ 2026 HERZ1 WORKS</text>
      <text x="143" y="258">CODE · 3D WORLDS · FAN SITES · PIPELINES</text>
    </g>
    <path d="M143 66.5h22" stroke="{t['obi']}" stroke-width="2"/>
    <path d="{title}" fill="{t['ink']}"/>
    <path d="{reading}" fill="{t['muted']}"/>
    <path d="{subtitle}" fill="{t['ink']}"/>

    <!-- barcode -->
    <g fill="{t['ink']}" fill-opacity=".86">{barcode(edge - 152, 214, 110, 30)}</g>
    <text x="{edge - 97}" y="262" text-anchor="middle" fill="{t['muted']}" font-family="{mono}" font-size="8" letter-spacing="1.6">4 573283 039018</text>
  </g>
  <rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="6" fill="none" stroke="{t['line']}"/>
</svg>
'''


COLOPHON_ROWS = [
    ("書名", "Herz1 ／ 深夜の演算と、推しへの遠征"),
    ("発行", "Herz1"),
    ("組版", "Claude · Gemini · Codex"),
    ("印刷", "GitHub Actions"),
    ("刷次", None),
    ("収録", None),
]


def colophon(jp, sc, t, theme):
    W, H = 960, 196
    mono = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
    rows, y0, step = [], 52, 23
    rule_x = 220
    for i, (label, value) in enumerate(COLOPHON_ROWS):
        y = y0 + i * step
        rows.append(f'<path d="{jp.line(label, rule_x, y, 13, tracking=3)}" fill="{t["muted"]}"/>')
        if value:
            rows.append(f'<path d="{jp.line(value, rule_x + 62, y, 13.5, tracking=0.4)}" fill="{t["ink"]}"/>')
    print_y, tracks_y = y0 + 4 * step, y0 + 5 * step
    title = jp.column("奥付", 96, 46, 30, leading=6)
    welcome = jp.line("本盤の無断複製は、歓迎します。", W - 40, H - 32, 11, tracking=0.6, anchor="end")
    hanko = jp.line("HZ", 166, 154, 15, tracking=0, anchor="middle")
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="奥付 / Colophon — HZ-0283, printed by GitHub Actions, edition {{{{PRINT}}}}, {{{{DATE}}}} UTC, {{{{TRACKS}}}} public tracks">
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
  <g font-family="{mono}" font-size="12" fill="{t['ink']}" letter-spacing=".6">
    <text x="{rule_x + 62}" y="{print_y}">No.{{{{PRINT}}}} <tspan fill="{t['muted']}">· {{{{DATE}}}} UTC · REPRINTED DAILY 04:17 SGT</tspan></text>
    <text x="{rule_x + 62}" y="{tracks_y}">{{{{TRACKS}}}} <tspan fill="{t['muted']}">PUBLIC TRACKS · + TRACK 00 (PRE-GAP)</tspan></text>
  </g>
  <g font-family="{mono}" font-size="9.5" fill="{t['muted']}" letter-spacing="2" text-anchor="end">
    <text x="{W - 40}" y="52">HZ-0283</text>
    <text x="{W - 40}" y="70">PRESSED IN LOCALHOST</text>
    <text x="{W - 40}" y="88">NOT FOR SALE · MIT</text>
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
    for theme, tokens in THEMES.items():
        (ROOT / "assets" / f"header-{theme}.svg").write_text(header(jp, sc, tokens, theme), encoding="utf-8")
        (ROOT / "scripts" / f"colophon.{theme}.svg").write_text(colophon(jp, sc, tokens, theme), encoding="utf-8")
    print("built header-{light,dark}.svg and colophon templates")


if __name__ == "__main__":
    main()

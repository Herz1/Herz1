"""Build the HZ-0283 header with 3D material (paper, letterpress / gold foil, obi folds, metal CD).

Based on build_artwork.py; the 3D layer was developed by Astra Pro and finished by Claude.
Writes assets/header-{light,dark}.svg (self-contained; the CD metal texture is computed and embedded).
build_artwork.py still builds the flat header and the colophon templates.

Run locally when the artwork changes; CI does not need it. All visible CJK and
display type is outlined into <path> so the SVGs render identically everywhere
(GitHub shows README images through <img>, which cannot load web fonts).

    python scripts/build_header_3d.py --jp <ShipporiMinchoB1-ExtraBold.ttf> --sc <SourceHanSerifSC-SemiBold.otf>

Fonts (both SIL OFL 1.1): Shippori Mincho B1 (FONTDASU), Source Han Serif SC (Adobe).
"""

import argparse
import base64
import tempfile
import math
import colorsys
import struct
import zlib
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent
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



def build_disc_material(path, dark=False):
    """Analytic brushed-metal disc, deterministic RGBA PNG with no external assets."""
    size = 640
    rows = []
    for yy in range(size):
        row = bytearray([0])
        for xx in range(size):
            x = (xx + .5 - size / 2) / (size / 2 - 2)
            y = (yy + .5 - size / 2) / (size / 2 - 2)
            radius = math.hypot(x, y)
            theta = math.atan2(y, x)
            alpha = max(0, min(1, (1 - radius) * size / 2))
            if not alpha:
                row.extend((0, 0, 0, 0))
                continue
            # Continuous angular reflections prevent the previous coarse wavy banding.
            broad = .15 * max(0, math.cos(2 * (theta + .30))) ** 2
            strip = .27 * max(0, math.cos(2 * (theta - .72))) ** 14
            shade = .14 * max(0, math.cos(2 * (theta + .92))) ** 5
            rings = .006 * math.sin(radius * 1800) + .003 * math.sin(radius * 3110)
            value = (.365 + broad*.55 + strip*.62 - shade*.70 if dark else .65 + broad + strip - shade) + rings + .025 * (1 - radius)
            # Muted diffraction, restricted to the data area; maximum mixture is 12%.
            spectral = colorsys.hsv_to_rgb((theta / (2 * math.pi) + radius * .38) % 1, .25, .92)
            rainbow = (.055 if dark else .12) * max(0, math.cos(2 * (theta - .5))) ** 12
            if radius < .24:
                rainbow = 0
            rgb = [(value * (1 - rainbow) + channel * rainbow) * tint for channel,tint in zip(spectral, (.995,.975,.94) if dark else (1,1,1))]
            # Rounded outer lip: top highlight and a narrow lower bevel.
            if radius > .976:
                bevel = max(0, min(1, (radius - .976) / .024))
                lip = (.42 if dark else .73) - (.09 if dark else .18) * y + (.08 if dark else .13) * math.sin(bevel * math.pi)
                rgb = [v * (1 - bevel * .7) + lip * bevel * .7 for v in rgb]
            row.extend([round(max(0, min(1, c)) * 255) for c in rgb] + [round(alpha * 255)])
        rows.append(bytes(row))
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b"")
    path.write_bytes(png)
    print("Analytic brushed CD material:", size, "px,", len(png), "bytes")


def header(jp, sc, t, disc_data):
    W, H = 960, 300
    SH = H - 24
    edge = 770
    cx, cy, r = 838, 150, 108
    obi_w = 80
    tx = 124
    title = jp.line("Herz1", tx - 3, 186, 118, tracking=-1)
    reading = jp.column("ヘルツ", tx - 3 + jp.width("Herz1", 118, -1) + 18, 82, 14, leading=3)
    subtitle = sc.line("把喜欢的事，写成能打开的页面。", tx, 228, 19, tracking=0.6)
    obi_r = jp.column("深夜の演算と、", obi_w - 24, 48, 17, leading=1)
    obi_l = jp.column("推しへの遠征", obi_w - 56, 66, 17, leading=1)
    obi_ed = jp.line("自主制作盤", obi_w / 2, 228, 12.5, tracking=0.5, anchor="middle")
    label = jp.line("HZ", cx, cy - 22, 15, tracking=1, anchor="middle")
    dark = t["shadow"] == "#000000"
    sleeve_dy = 8 if dark else 6
    sleeve_blur = 7 if dark else 5
    sleeve_opacity = ".60" if dark else ".22"
    disc_opacity = ".42" if dark else ".22"
    top_light = ".055" if dark else ".22"
    title_fill = "url(#champagne)" if dark else t["ink"]
    diffraction = []
    for sector in range(120):
        a = sector * math.tau / 120
        b = (sector + 1.02) * math.tau / 120
        color = colorsys.hsv_to_rgb((sector / 120 + .11) % 1, .22, .88)
        shade = "#%02x%02x%02x" % tuple(round(v * 255) for v in color)
        opacity = .18 * max(0, math.cos(2 * (a - .65))) ** 10
        diffraction.append(f'<path d="M{cx} {cy}L{cx+(r-3)*math.cos(a):.2f} {cy+(r-3)*math.sin(a):.2f}A{r-3} {r-3} 0 0 1 {cx+(r-3)*math.cos(b):.2f} {cy+(r-3)*math.sin(b):.2f}Z" fill="{shade}" opacity="{opacity:.4f}"/>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="HERZ1 — HZ-0283 · 深夜の演算と、推しへの遠征。把喜欢的事，写成能打开的页面。">
  <title>HERZ1 · HZ-0283</title>
  <defs>
    <clipPath id="frame"><rect width="{W}" height="{H}" rx="6"/></clipPath>
    <clipPath id="discClip"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath>
    <clipPath id="titleClip"><path d="{title}"/></clipPath>
    <clipPath id="subtitleClip"><path d="{subtitle}"/></clipPath>
    <clipPath id="obiClip"><rect width="{obi_w}" height="{SH}"/></clipPath>
    <filter id="letterpress" x="-3%" y="-4%" width="106%" height="108%" color-interpolation-filters="sRGB">
      <feOffset in="SourceAlpha" dx=".7" dy=".9" result="down"/>
      <feComposite in="down" in2="SourceAlpha" operator="out" result="lowerLip"/>
      <feGaussianBlur in="lowerLip" stdDeviation=".35" result="lowerLipSoft"/>
      <feFlood flood-color="#fff" flood-opacity=".85"/>
      <feComposite in2="lowerLipSoft" operator="in" result="paperLight"/>
      <feOffset in="SourceAlpha" dx="-.6" dy="-.7" result="up"/>
      <feComposite in="up" in2="SourceAlpha" operator="out" result="upperLip"/>
      <feGaussianBlur in="upperLip" stdDeviation=".45" result="upperLipSoft"/>
      <feFlood flood-color="{t['shadow']}" flood-opacity=".28"/>
      <feComposite in2="upperLipSoft" operator="in" result="paperShade"/>
      <feMerge><feMergeNode in="paperShade"/><feMergeNode in="paperLight"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="letterpressSmall" x="-3%" y="-4%" width="106%" height="108%" color-interpolation-filters="sRGB">
      <feOffset in="SourceAlpha" dx=".35" dy=".45" result="down"/>
      <feComposite in="down" in2="SourceAlpha" operator="out" result="lowerLip"/>
      <feGaussianBlur in="lowerLip" stdDeviation=".2" result="lowerLipSoft"/>
      <feFlood flood-color="#fff" flood-opacity=".85"/>
      <feComposite in2="lowerLipSoft" operator="in" result="paperLight"/>
      <feOffset in="SourceAlpha" dx="-.3" dy="-.35" result="up"/>
      <feComposite in="up" in2="SourceAlpha" operator="out" result="upperLip"/>
      <feGaussianBlur in="upperLip" stdDeviation=".25" result="upperLipSoft"/>
      <feFlood flood-color="{t['shadow']}" flood-opacity=".28"/>
      <feComposite in2="upperLipSoft" operator="in" result="paperShade"/>
      <feMerge><feMergeNode in="paperShade"/><feMergeNode in="paperLight"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="sleeveDrop" x="-20%" y="-30%" width="150%" height="175%">
      <feGaussianBlur in="SourceAlpha" stdDeviation="{sleeve_blur}" result="blur"/>
      <feOffset in="blur" dx="0" dy="{sleeve_dy}" result="offset"/>
      <feFlood flood-color="{t['shadow']}" flood-opacity="{sleeve_opacity}" result="shade"/>
      <feComposite in="shade" in2="offset" operator="in" result="shadow"/>
      <feMerge><feMergeNode in="shadow"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="discDrop" x="-15%" y="-20%" width="130%" height="145%">
      <feGaussianBlur in="SourceAlpha" stdDeviation="2.2" result="blur"/>
      <feOffset in="blur" dx="2" dy="3" result="offset"/>
      <feFlood flood-color="{t['shadow']}" flood-opacity="{disc_opacity}" result="shade"/>
      <feComposite in="shade" in2="offset" operator="in" result="shadow"/>
      <feMerge><feMergeNode in="shadow"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="contact" x="-15%" y="-20%" width="130%" height="150%">
      <feGaussianBlur stdDeviation="1.5"/>
    </filter>
    <filter id="paperEmboss" x="0" y="0" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency=".72 .9" numOctaves="3" seed="283" stitchTiles="stitch" result="fiber"/>
      <feDiffuseLighting in="fiber" surfaceScale=".8" diffuseConstant=".55" lighting-color="#fff" result="relief">
        <feDistantLight azimuth="225" elevation="52"/>
      </feDiffuseLighting>
      <feBlend in="SourceGraphic" in2="relief" mode="soft-light"/>
    </filter>
    <filter id="grain" x="0" y="0" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="283" stitchTiles="stitch"/>
      <feColorMatrix values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 {t['grain']} 0"/>
      <feComposite in2="SourceGraphic" operator="in"/>
    </filter>
    <linearGradient id="sleeveShadow" x1="0" y1="0" x2="1" y2="0">
      <stop stop-color="{t['shadow']}" stop-opacity=".25"/><stop offset="1" stop-color="{t['shadow']}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="paperFace" x1="0" y1="0" x2="1" y2="1">
      <stop stop-color="#fff" stop-opacity=".015"/><stop offset="1" stop-color="{t['shadow']}" stop-opacity=".015"/>
    </linearGradient>
    <linearGradient id="paperEdge" x1="0" y1="0" x2="0" y2="1">
      <stop stop-color="{t['line']}" stop-opacity=".5"/><stop offset=".97" stop-color="{t['line']}" stop-opacity=".6"/>
      <stop offset="1" stop-color="{t['shadow']}" stop-opacity=".35"/>
    </linearGradient>
    <linearGradient id="discContact" x1="0" y1="0" x2="1" y2="0">
      <stop stop-color="#000" stop-opacity="{.48 if dark else .30}"/><stop offset="1" stop-color="#000" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="labelCoat" x1="0" y1="0" x2="1" y2="1">
      <stop stop-color="#fff" stop-opacity=".055"/><stop offset=".45" stop-color="#fff" stop-opacity="0"/>
      <stop offset="1" stop-color="#000" stop-opacity=".12"/>
    </linearGradient>
    <filter id="foilEdge" x="-3%" y="-4%" width="106%" height="108%">
      <feOffset in="SourceAlpha" dx=".45" dy=".45" result="low"/>
      <feComposite in="SourceAlpha" in2="low" operator="out" result="edge"/>
      <feFlood flood-color="#231b0f" flood-opacity=".32" result="shade"/>
      <feComposite in="shade" in2="edge" operator="in" result="ink"/>
      <feMerge><feMergeNode in="SourceGraphic"/><feMergeNode in="ink"/></feMerge>
    </filter>
    <linearGradient id="obiFold" x1="0" y1="0" x2="0" y2="1">
      <stop stop-color="{t['obi_dark']}" stop-opacity=".72"/><stop offset="1" stop-color="{t['obi_dark']}" stop-opacity=".18"/>
    </linearGradient>
    <linearGradient id="obiFace" x1="0" y1="0" x2="1" y2="0">
      <stop stop-color="{t['obi_dark']}" stop-opacity=".30"/><stop offset=".15" stop-color="{t['obi']}" stop-opacity="0"/>
      <stop offset=".78" stop-color="#fff" stop-opacity=".035"/><stop offset="1" stop-color="#fff" stop-opacity=".16"/>
    </linearGradient>
    <linearGradient id="champagne" x1="0" y1="0" x2="0" y2="1">
      <stop stop-color="#D9C7A0"/><stop offset=".48" stop-color="#F3E7C8"/><stop offset="1" stop-color="#B89B6A"/>
    </linearGradient>
    <linearGradient id="foilSheen" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".48" stop-color="#fff" stop-opacity=".0"/>
      <stop offset=".52" stop-color="#fff" stop-opacity=".36"/><stop offset=".58" stop-color="#fff" stop-opacity=".08"/>
      <stop offset="1" stop-color="#fff" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="diffraction" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#c98e98" stop-opacity=".16"/><stop offset=".24" stop-color="#d4c08f" stop-opacity=".13"/>
      <stop offset=".48" stop-color="#9ab9a7" stop-opacity=".16"/><stop offset=".72" stop-color="#8eaac8" stop-opacity=".14"/>
      <stop offset="1" stop-color="#b49ac2" stop-opacity=".16"/>
    </linearGradient>
    <linearGradient id="discRim" x1="0" y1="0" x2="0" y2="1">
      <stop stop-color="#fff" stop-opacity=".55"/><stop offset=".45" stop-color="{t['disc_edge']}" stop-opacity=".08"/>
      <stop offset="1" stop-color="{t['shadow']}" stop-opacity=".40"/>
    </linearGradient>
    <linearGradient id="openingShade" x1="0" y1="0" x2="1" y2="0">
      <stop stop-color="{t['shadow']}" stop-opacity=".0"/><stop offset=".35" stop-color="{t['shadow']}" stop-opacity=".42"/>
      <stop offset=".72" stop-color="{t['shadow']}" stop-opacity=".18"/><stop offset="1" stop-color="#fff" stop-opacity=".22"/>
    </linearGradient>
    <linearGradient id="gloss" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".13"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <style>
    .slide {{animation:slide 1s cubic-bezier(.16,1,.3,1) both}}
    .spin {{transform-origin:{cx}px {cy}px;animation:spin 9s linear infinite}}
    .discSweep {{transform-origin:{cx}px {cy}px;animation:discSweep 9s linear infinite}}
    .foilSweep {{animation:foilSweep 9s linear infinite}}
    .gloss {{animation:gloss 11s cubic-bezier(.45,0,.2,1) infinite}}
    @keyframes slide {{from {{transform:translateX(-60px)}} to {{transform:none}}}}
    @keyframes spin {{to {{transform:rotate(360deg)}}}}
    @keyframes discSweep {{to {{transform:rotate(360deg)}}}}
    @keyframes foilSweep {{0%,86% {{transform:translateX(-500px) skewX(-18deg)}} 96%,100% {{transform:translateX(850px) skewX(-18deg)}}}}
    @keyframes gloss {{0%,62% {{transform:translateY(-140px)}} 100% {{transform:translateY({H + 40}px)}}}}
    @media (prefers-reduced-motion:reduce) {{
      .slide,.spin,.discSweep,.foilSweep,.gloss {{animation:none!important}}
      .spin,.discSweep {{transform:rotate(0deg)!important}}
      .foilSweep {{opacity:0}}
    }}
  </style>
  <g clip-path="url(#frame)">
    <rect width="{W}" height="{H}" fill="{t['table']}"/>
    <!-- Deterministic brushed-metal CD with continuous strip reflections and muted angular diffraction. -->
    <g class="slide">
      <ellipse cx="{cx+2}" cy="{cy+3}" rx="{r-2}" ry="{r-4}" fill="{t['shadow']}" opacity="{disc_opacity}" filter="url(#discDrop)"/>
      <image href="data:image/png;base64,{disc_data}" x="{cx-r}" y="{cy-r}" width="{r*2}" height="{r*2}" clip-path="url(#discClip)"/>
      <circle cx="{cx}" cy="{cy}" r="{r-1}" fill="none" stroke="url(#discRim)" stroke-width="2"/>
      <g class="discSweep" clip-path="url(#discClip)">{chr(10).join(diffraction)}</g>
      <circle cx="{cx}" cy="{cy}" r="{r-2}" fill="none" stroke="#fff" stroke-opacity="{.25 if dark else .36}" stroke-width=".8"/>
      <g class="spin">
        <circle cx="{cx}" cy="{cy}" r="58" fill="none" stroke="{t['obi']}" stroke-width="1.6"/>
        <circle cx="{cx}" cy="{cy}" r="51" fill="{t['obi']}"/>
        <circle cx="{cx}" cy="{cy}" r="51" fill="url(#labelCoat)"/>
        <path d="{label}" fill="{t['obi_text']}"/>
        <text x="{cx}" y="{cy+36}" text-anchor="middle" fill="{t['obi_text']}" font-family="{MONO}" font-size="9" letter-spacing="1.2">HZ-0283</text>
        <path d="M{cx+30} {cy-2}h12" stroke="{t['obi_text']}" stroke-width="1.4"/>
      </g>
      <circle cx="{cx}" cy="{cy}" r="21" fill="{t['table']}" fill-opacity=".88"/>
      <circle cx="{cx}" cy="{cy}" r="19.5" fill="none" stroke="#fff" stroke-opacity=".26" stroke-width=".7"/>
      <circle cx="{cx}" cy="{cy}" r="21" fill="none" stroke="{t['disc_edge']}" stroke-opacity=".7"/>
      <circle cx="{cx}" cy="{cy}" r="15.5" fill="none" stroke="{t['disc_edge']}" stroke-opacity=".5" stroke-dasharray="1.5 1.5"/>
      <circle cx="{cx}" cy="{cy}" r="7.5" fill="{t['hole']}"/>
    </g>

    <g clip-path="url(#discClip)"><rect x="{edge+10}" y="0" width="14" height="{H}" fill="url(#discContact)"/></g>
    <!-- Jacket and obi sit on the tabletop; the board edge and shadows make the package read as an object. -->
    <g transform="translate(10 12)" filter="url(#sleeveDrop)">
      <rect x="0" y="0" width="{edge-1}" height="{SH-2}" fill="url(#paperEdge)"/>
      <rect x="0" y="0" width="{edge-3}" height="{SH-4}" fill="{t['sleeve']}"/>
      <rect x="0" y="0" width="{edge-3}" height="{SH-4}" fill="url(#paperFace)"/>
      <rect x="0" y="0" width="{edge-3}" height="{SH-4}" fill="{t['sleeve']}" filter="url(#paperEmboss)" opacity="{.012 if dark else .12}"/>
      <rect x="0" y="0" width="{edge-3}" height="{SH-4}" filter="url(#grain)" opacity="{.12 if dark else .50}"/>
      <path d="M0 1H{edge-3}" stroke="#fff" stroke-opacity="{top_light}" stroke-width="1"/>
      <path d="M0 {SH-4}H{edge-3}" stroke="{t['shadow']}" stroke-opacity=".26" stroke-width="1"/>
      <!-- Double-layer open sleeve mouth, with a narrow contact seam over the disc. -->
      <rect x="{edge-5}" y="0" width="5" height="{SH-4}" fill="url(#openingShade)"/>
      <path d="M{edge-4} 0V{SH-4}" stroke="{t['shadow']}" stroke-opacity=".52" stroke-width="1.2"/>
      <path d="M{edge-1} 1V{SH-5}" stroke="#fff" stroke-opacity=".24" stroke-width="1"/>
      <g stroke="{t['muted']}" stroke-opacity=".48" stroke-width=".8">
        <path d="M{edge-26} 14h12M{edge-20} 8v12M{edge-26} {SH-14}h12M{edge-20} {SH-20}v12"/>
      </g>

      <!-- Obi: four-pixel folded returns at both ends, a soft left wrap and a deeper right-edge contact shadow. -->
      <rect x="0" y="0" width="6" height="{SH}" fill="url(#sleeveShadow)"/>
      <rect x="{obi_w}" y="0" width="4" height="{SH}" fill="{t['shadow']}" opacity=".25" filter="url(#contact)"/>
      <rect x="0" y="0" width="{obi_w}" height="{SH}" fill="{t['obi']}"/>
      <rect x="0" y="0" width="5" height="{SH}" fill="{t['obi_dark']}" opacity=".50"/>
      <rect x="0" y="0" width="{obi_w}" height="4" fill="url(#obiFold)"/>
      <rect x="0" y="{SH-4}" width="{obi_w}" height="4" fill="url(#obiFold)"/>
      <path d="M0 4H{obi_w}" stroke="#fff" stroke-opacity=".34" stroke-width="1"/>
      <path d="M0 {SH-4}H{obi_w}" stroke="#fff" stroke-opacity=".18" stroke-width="1"/>
      <rect x="0" y="0" width="{obi_w}" height="{SH}" fill="url(#obiFace)"/>
      <path d="M2 6V{SH-6}" stroke="#fff" stroke-opacity=".24" stroke-width="1.1"/>
      <path d="M{obi_w-2} 6V{SH-6}" stroke="{t['obi_dark']}" stroke-opacity=".38" stroke-width="1"/>
      <g transform="translate(0 -12)" fill="{t['obi_text']}">
        <text x="{obi_w/2}" y="28" text-anchor="middle" font-family="{MONO}" font-size="10" letter-spacing="2.4" font-weight="700">HERZ1</text>
        <path d="M12 37.5h{obi_w-24}" stroke="{t['obi_text']}" stroke-opacity=".6" stroke-width=".8"/>
        <path d="{obi_r}"/>
        <path d="{obi_l}"/>
        <path d="M12 206.5h{obi_w-24}" stroke="{t['obi_text']}" stroke-opacity=".6" stroke-width=".8"/>
        <path d="{obi_ed}"/>
        <text x="{obi_w/2}" y="250" text-anchor="middle" font-family="{MONO}" font-size="9.5" letter-spacing="1">HZ-0283</text>
        <text x="{obi_w/2}" y="267" text-anchor="middle" font-family="{MONO}" font-size="9">¥0 · MIT</text>
      </g>
      <g clip-path="url(#obiClip)"><rect class="gloss" x="-30" width="{obi_w+60}" height="90" fill="url(#gloss)" transform="rotate(-18 40 150)"/></g>

      <g transform="translate(0 -12)">
      <!-- Original typography and barcode remain in their original layout; the display face is truly inset/foiled. -->
      <g fill="{t['muted']}" font-family="{MONO}" font-size="10" letter-spacing="2.2">
        <text x="{tx}" y="48">HZ-0283 · STEREO · LOCAL-FIRST EDITION</text>
        <text x="{edge-40}" y="48" text-anchor="end">℗ 2026 HERZ1 WORKS</text>
        <text x="{tx}" y="262">CODE · 3D WORLDS · FAN SITES · PIPELINES</text>
      </g>
      <path d="M{tx} 66.5h22" stroke="{t['obi']}" stroke-width="2"/>
      <path d="{title}" fill="{title_fill}" filter="{'url(#foilEdge)' if dark else 'url(#letterpress)'}"/>
      {f'<g clip-path="url(#titleClip)"><rect class="foilSweep" x="-120" y="70" width="250" height="130" fill="url(#foilSheen)"/></g>' if dark else ''}
      <path d="{reading}" fill="{t['muted']}"/>
      <path d="{subtitle}" fill="{t['ink']}" filter="{'' if dark else 'url(#letterpressSmall)'}"/>
      {barcode(edge-164, 210, 112, 34, t)}
      </g>
    </g>
  </g>
  <rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="6" fill="none" stroke="{t['line']}"/>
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
    parser_out = ROOT.parent / "assets"
    tmp = Path(tempfile.mkdtemp(prefix="hz0283-disc-"))
    for theme, tokens in THEMES.items():
        texture = tmp / f"disc-metal-{theme}.png"
        build_disc_material(texture, dark=theme=="dark")
        disc_data = base64.b64encode(texture.read_bytes()).decode("ascii")
        path = parser_out / f"header-{theme}.svg"
        path.write_text(header(jp, sc, tokens, disc_data), encoding="utf-8", newline="\n")
        print(path, path.stat().st_size)
    print("built self-contained assets/header-{light,dark}.svg")


if __name__ == "__main__":
    main()

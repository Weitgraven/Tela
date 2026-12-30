"""Draws README pictures as self-contained SVG. Needs Pillow. See references/kit.md."""
import base64, html, io, os
from PIL import Image, ImageFont


class Kit:
    def __init__(self, out='docs/readme', paper='#ffffff', ink='#1f2328', edge='#d0d7de',
                 accent='#0969da', soft='#59636e', font='Arial,Helvetica,sans-serif',
                 font_files=('arial.ttf', 'DejaVuSans.ttf')):
        self.out, self.paper, self.ink, self.edge = out, paper, ink, edge
        self.accent, self.soft, self.font = accent, soft, font
        self.alts = {}
        for name in font_files:
            try:
                self.face = ImageFont.truetype(name, 200)
                break
            except OSError:
                pass
        else:
            raise SystemExit(f'none of these fonts found: {font_files}')
        os.makedirs(out, exist_ok=True)

    def width(self, s, size):
        return self.face.getlength(s) * size / 200

    def wrap(self, s, size, w):
        lines, line = [], ''
        for word in s.split():
            test = f'{line} {word}'.strip()
            if line and self.width(test, size) > w:
                lines.append(line)
                line = word
            else:
                line = test
        return lines + [line]

    def rect(self, x, y, w, h, fill, r=0):
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>'

    def text(self, x, y, s, size=20, fill=None, bold=False, mid=False, max_w=None):
        # bold text runs about 8% wider than the measured regular face
        w = self.width(s, size) * (1.08 if bold else 1)
        if max_w:
            w = min(w, max_w)
        x = x - w / 2 if mid else x
        weight = ' font-weight="700"' if bold else ''
        return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}"{weight} fill="{fill or self.ink}" '
                f'textLength="{w:.1f}" lengthAdjust="spacingAndGlyphs">{html.escape(s)}</text>')

    def para(self, x, y, s, w, size=20, fill=None):
        return ''.join(self.text(x, y + i * size * 1.35, line, size, fill or self.soft)
                       for i, line in enumerate(self.wrap(s, size, w)))

    def photo(self, path, x, y, w, h, scale=1.5, quality=82):
        im = Image.open(path).convert('RGB')
        W, H = im.size
        if W / H > w / h:
            n = H * w / h
            im = im.crop((int((W - n) / 2), 0, int((W + n) / 2), H))
        else:
            n = W * h / w
            im = im.crop((0, int((H - n) / 2), W, int((H + n) / 2)))
        k = min(scale, im.width / w)
        im = im.resize((round(w * k), round(h * k)), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, 'JPEG', quality=quality, optimize=True)
        data = base64.b64encode(buf.getvalue()).decode()
        return (f'<image x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="none" '
                f'href="data:image/jpeg;base64,{data}"/>')

    def save(self, name, w, h, body, alt, r=14):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
               f'font-family="{html.escape(self.font)}" role="img"><title>{html.escape(alt)}</title>'
               f'<defs><clipPath id="c">{self.rect(0, 0, w, h, "#fff", r)}</clipPath></defs>'
               f'<g clip-path="url(#c)">{self.rect(0, 0, w, h, self.paper)}{body}</g>'
               f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="{r - 1}" fill="none" '
               f'stroke="{self.edge}" stroke-width="2"/></svg>')
        with open(f'{self.out}/{name}.svg', 'w', encoding='utf8', newline='\n') as f:
            f.write(svg)
        self.alts[name] = alt

    def hero(self, name, picture, title, alt, h=500):
        w = self.width(title, 54) * 1.08 + 80
        body = (self.photo(picture, 0, 0, 1200, h) + self.rect(44, 40, w, 100, self.paper, 12)
                + self.text(84, 108, title, 54, bold=True))
        self.save(name, 1200, h, body, alt)

    def button(self, name, label, deco=''):
        size = min(27, 27 * 340 / (self.width(label, 27) * 1.08))
        body = deco or self.rect(0, 0, 12, 76, self.accent)
        self.save(name, 400, 76, body + self.text(200 if not deco else 236, 47, label, size, bold=True, mid=True), label, 12)

    def head(self, name, label, deco=''):
        body = deco or self.rect(0, 0, 18, 92, self.accent)
        self.save(name, 1200, 92, body + self.text(60, 61, label, 42, bold=True), label, 10)

    def columns(self, name, items):
        col = 1112 / len(items)
        tall = max(len(self.wrap(d, 20, col - 34)) for _, d in items)
        body = ''.join(self.text(44 + i * col, 54, t, 28, self.accent, True, max_w=col - 34)
                       + self.para(44 + i * col, 90, d, col - 34) for i, (t, d) in enumerate(items))
        self.save(name, 1200, int(90 + tall * 27 + 16), body, ' '.join(f'{t}: {d}' for t, d in items))

    def card(self, name, picture, title, desc, h=None):
        """Give cards in one row the same h; default fits this card's text."""
        need = 300 + len(self.wrap(desc, 21, 352)) * 29
        body = (self.photo(picture, 0, 0, 400, 228) + self.text(24, 267, title, 29, bold=True, max_w=352)
                + self.para(24, 299, desc, 352, 21))
        self.save(name, 400, max(h or 0, int(need)), body, f'{title}. {desc}')

    def img(self, name, width='100%'):
        return f'<img src="{self.out}/{name}.svg" width="{width}" alt="{html.escape(self.alts[name])}">'

    def grid(self, names, per=3, links=None):
        def cell(n):
            tag = self.img(n, '32%')
            return f'  <a href="{links[n]}">{tag}</a>' if links and n in links else f'  {tag}'
        return '\n\n'.join('<p align="center">\n' + '\n'.join(cell(n) for n in names[i:i + per]) + '\n</p>'
                           for i in range(0, len(names), per))

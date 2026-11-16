"""Mini biblioteca SVG para os diagramas SysML/UML do M1 (só biblioteca padrão)."""
from __future__ import annotations

from xml.sax.saxutils import escape

FONT = "DejaVu Sans, Arial, Helvetica, sans-serif"
INK = "#1f2933"
LINE = "#334155"
MUTED = "#52606d"

FILL = {
    "req": "#fdf6e3",
    "block": "#eef4fb",
    "hw": "#eef7ee",
    "sw": "#eef4fb",
    "pc": "#f7f0fa",
    "test": "#fff1f0",
    "state": "#eef4fb",
    "fail": "#fdecea",
    "note": "#fffbe6",
    "isr": "#fdecea",
    "obj": "#f3f4f6",
    "frame": "#ffffff",
}


class Svg:
    def __init__(self, w: int, h: int, title: str = ""):
        self.w, self.h = w, h
        self.parts: list[str] = []
        self.title = title

    # ------------------------------------------------------------------ util
    def add(self, s: str) -> None:
        self.parts.append(s)

    def text(self, x, y, s, anchor="start", size=11, weight="normal",
             italic=False, color=INK, lh=1.25):
        lines = str(s).split("\n")
        style = "italic" if italic else "normal"
        for i, line in enumerate(lines):
            self.add(
                f'<text x="{x:.1f}" y="{y + i * size * lh:.1f}" font-size="{size}" '
                f'font-weight="{weight}" font-style="{style}" fill="{color}" '
                f'text-anchor="{anchor}" font-family="{FONT}">{escape(line)}</text>')

    def rect(self, x, y, w, h, fill="#fff", stroke=LINE, rx=0, sw=1.2, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
                 f'rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def line(self, x1, y1, x2, y2, stroke=LINE, sw=1.2, dash=None, end=None,
             start=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        me = f' marker-end="url(#{end})"' if end else ""
        ms = f' marker-start="url(#{start})"' if start else ""
        self.add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                 f'stroke="{stroke}" stroke-width="{sw}"{d}{me}{ms}/>')

    def path(self, pts, stroke=LINE, sw=1.2, dash=None, end=None, start=None,
             fill="none"):
        d = " ".join(("M" if i == 0 else "L") + f"{x:.1f},{y:.1f}"
                     for i, (x, y) in enumerate(pts))
        da = f' stroke-dasharray="{dash}"' if dash else ""
        me = f' marker-end="url(#{end})"' if end else ""
        ms = f' marker-start="url(#{start})"' if start else ""
        self.add(f'<path d="{d}" fill="{fill}" stroke="{stroke}" '
                 f'stroke-width="{sw}"{da}{me}{ms}/>')

    def label(self, x, y, s, anchor="middle", size=10, bg=True, color=INK,
              italic=False, weight="normal"):
        """Texto com fundo branco para ficar legível sobre linhas."""
        lines = str(s).split("\n")
        if bg:
            wmax = max(len(l) for l in lines) * size * 0.58 + 6
            hh = len(lines) * size * 1.25 + 2
            x0 = {"middle": x - wmax / 2, "start": x - 3, "end": x - wmax + 3}[anchor]
            self.add(f'<rect x="{x0:.1f}" y="{y - size:.1f}" width="{wmax:.1f}" '
                     f'height="{hh:.1f}" fill="#ffffff" fill-opacity="0.92"/>')
        self.text(x, y, s, anchor=anchor, size=size, color=color, italic=italic,
                  weight=weight)

    # ---------------------------------------------------------- SysML/UML
    def frame(self, kind: str, name: str, x=4, y=4, w=None, h=None):
        w = w or self.w - 8
        h = h or self.h - 8
        self.rect(x, y, w, h, fill="none", stroke=LINE, sw=1.4)
        tag = f"{kind} {name}"
        tw = len(tag) * 6.6 + 16
        self.path([(x, y + 20), (x + tw, y + 20), (x + tw + 10, y + 10),
                   (x + tw + 10, y)], sw=1.2)
        self.text(x + 6, y + 14, tag, size=11, weight="bold")

    def block(self, x, y, w, h, name, stereo="block", comps=(), fill=None,
              name_size=12):
        self.rect(x, y, w, h, fill=fill or FILL["block"], rx=2)
        cy = y + 14
        if stereo:
            self.text(x + w / 2, cy, f"«{stereo}»", anchor="middle", size=10,
                      italic=True, color=MUTED)
            cy += 14
        self.text(x + w / 2, cy, name, anchor="middle", size=name_size,
                  weight="bold")
        cy += 8 + (name.count("\n") * name_size * 1.25)
        for title, lines in comps:
            self.line(x, cy, x + w, cy, sw=0.8)
            cy += 12
            if title:
                self.text(x + w / 2, cy, title, anchor="middle", size=9,
                          italic=True, color=MUTED)
                cy += 12
            for ln in lines:
                self.text(x + 6, cy, ln, size=10)
                cy += 12.5
            cy -= 4
        return (x, y, w, h)

    def req(self, x, y, w, h, rid, name, text, fill=None):
        self.rect(x, y, w, h, fill=fill or FILL["req"], rx=2)
        self.text(x + w / 2, y + 13, "«requirement»", anchor="middle", size=9.5,
                  italic=True, color=MUTED)
        self.text(x + w / 2, y + 27, name, anchor="middle", size=11, weight="bold")
        cy = y + 27 + name.count("\n") * 13.75 + 7
        self.line(x, cy, x + w, cy, sw=0.8)
        self.text(x + 6, cy + 13, f"id = \"{rid}\"", size=9.5)
        self.text(x + 6, cy + 26, text, size=9.5)

    def state(self, x, y, w, h, name, acts=(), fill=None, rx=10, bold=True):
        self.rect(x, y, w, h, fill=fill or FILL["state"], rx=rx)
        self.text(x + w / 2, y + 15, name, anchor="middle", size=11,
                  weight="bold" if bold else "normal")
        if acts:
            self.line(x, y + 22, x + w, y + 22, sw=0.8)
            self.text(x + 6, y + 35, "\n".join(acts), size=9.5)

    def initial(self, x, y, r=6):
        self.add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{INK}"/>')

    def final(self, x, y):
        self.add(f'<circle cx="{x}" cy="{y}" r="8" fill="none" stroke="{INK}" '
                 f'stroke-width="1.3"/><circle cx="{x}" cy="{y}" r="4.5" fill="{INK}"/>')

    def note(self, x, y, w, h, s, size=9.5):
        f = 10
        self.path([(x, y), (x + w - f, y), (x + w, y + f), (x + w, y + h),
                   (x, y + h), (x, y)], fill=FILL["note"], sw=1)
        self.path([(x + w - f, y), (x + w - f, y + f), (x + w, y + f)], sw=1)
        self.text(x + 6, y + 14, s, size=size)

    def cplus(self, x, y, r=6):
        """Símbolo de contenção SysML (círculo com cruz) na ponta do pai."""
        self.add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#fff" stroke="{LINE}" '
                 f'stroke-width="1.2"/>')
        self.line(x - r, y, x + r, y, sw=1)
        self.line(x, y - r, x, y + r, sw=1)

    def port(self, x, y, s=8, fill="#ffffff"):
        self.rect(x - s / 2, y - s / 2, s, s, fill=fill, sw=1.1)

    # ---------------------------------------------------------------- output
    def svg(self) -> str:
        defs = f"""<defs>
<marker id="arr" viewBox="0 0 10 10" refX="9.5" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{LINE}"/></marker>
<marker id="open" viewBox="0 0 10 10" refX="9.5" refY="5" markerWidth="9" markerHeight="9" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10" fill="none" stroke="{LINE}" stroke-width="1.3"/></marker>
<marker id="tri" viewBox="0 0 12 12" refX="11.5" refY="6" markerWidth="11" markerHeight="11" orient="auto-start-reverse"><path d="M0,0 L12,6 L0,12 z" fill="#fff" stroke="{LINE}" stroke-width="1.1"/></marker>
<marker id="dia" viewBox="0 0 16 10" refX="1" refY="5" markerWidth="14" markerHeight="9" orient="auto-start-reverse"><path d="M1,5 L8,1 L15,5 L8,9 z" fill="{LINE}"/></marker>
</defs>"""
        body = "\n".join(self.parts)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" '
                f'width="{self.w}" height="{self.h}" font-family="{FONT}">'
                f'<title>{escape(self.title)}</title>{defs}'
                f'<rect width="100%" height="100%" fill="#ffffff"/>{body}</svg>')


class Seq:
    """Diagrama de sequência simples sobre um Svg."""

    def __init__(self, svg: Svg, lifelines: list[tuple[str, str, str]], x0=70,
                 dx=110, top=34, head_h=38):
        self.s = svg
        self.x = {}
        self.top = top
        self.head_h = head_h
        self.names = []
        for i, (key, name, kind) in enumerate(lifelines):
            self.x[key] = x0 + i * dx
            self.names.append((key, name, kind))
        self.y = top + head_h + 22

    def heads(self, bottom):
        for key, name, kind in self.names:
            x = self.x[key]
            fill = {"isr": FILL["isr"], "obj": FILL["obj"], "hw": FILL["hw"],
                    "pc": FILL["pc"], "task": FILL["sw"]}[kind]
            w = 100
            self.s.line(x, self.top + self.head_h, x, bottom, dash="5,4", sw=1,
                        stroke=MUTED)
            self.s.rect(x - w / 2, self.top, w, self.head_h, fill=fill, rx=3)
            lines = name.split("\n")
            y0 = self.top + self.head_h / 2 + 4 - (len(lines) - 1) * 6
            self.s.text(x, y0, name, anchor="middle", size=10, weight="bold",
                        lh=1.2)
        self.ins = len(self.s.parts)

    def act(self, key, y1, y2, fill="#ffffff", off=0):
        x = self.x[key] + off
        self.s.rect(x - 5, y1, 10, y2 - y1, fill=fill, sw=1)
        # barras de ativação ficam por baixo dos rótulos das mensagens
        self.s.parts.insert(self.ins, self.s.parts.pop())
        self.ins += 1

    def msg(self, a, b, text, y=None, dy=26, async_=False, reply=False,
            off_a=0, off_b=0, size=9.5):
        y = self.y if y is None else y
        xa, xb = self.x[a] + off_a, self.x[b] + off_b
        if a == b:
            self.s.path([(xa + 5, y), (xa + 30, y), (xa + 30, y + 12), (xa + 6, y + 12)],
                        end="arr", sw=1.1)
            self.s.label(xa + 34, y + 4, text, anchor="start", size=size)
            self.y = y + dy + 6
            return y
        sgn = 1 if xb > xa else -1
        x1 = xa + 5 * sgn
        x2 = xb - 5 * sgn
        self.s.line(x1, y, x2, y, end="open" if async_ else "arr",
                    dash="5,3" if reply else None, sw=1.1)
        self.s.label((x1 + x2) / 2, y - 4, text, size=size)
        self.y = y + dy
        return y

    def bracket(self, x, y1, y2, text, side="right"):
        k = 6 if side == "right" else -6
        self.s.path([(x - k, y1), (x, y1), (x, y2), (x - k, y2)], sw=1.1,
                    stroke="#b42318")
        self.s.text(x + (5 if side == "right" else -5), (y1 + y2) / 2 + 3, text,
                    anchor="start" if side == "right" else "end", size=9.5,
                    color="#b42318", weight="bold")

    def fragment(self, x, y, w, h, op, guard):
        self.s.rect(x, y, w, h, fill="none", sw=1)
        tw = len(op) * 7 + 12
        self.s.path([(x, y + 16), (x + tw, y + 16), (x + tw + 6, y + 10),
                     (x + tw + 6, y)], sw=1)
        self.s.text(x + 5, y + 12, op, size=10, weight="bold")
        self.s.text(x + tw + 12, y + 13, guard, size=9.5, italic=True)

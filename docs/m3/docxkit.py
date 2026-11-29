"""Helpers para preencher o modelo .docx do relatório final (python-docx).

Mantém os estilos do modelo do professor (docs/Projeto_SE2_Modelo_Relatorio_Final.docx):
Heading 2 nas seções, Heading 1 nos apêndices, corpo justificado, tabelas com
cabeçalho azul-escuro (1B2A4A) e bordas B8C4D6, legendas centralizadas em 8 pt.
"""
from __future__ import annotations

import copy
import re
from pathlib import Path

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

NAVY = "1B2A4A"
BORDER = "B8C4D6"
BAND = "F4F6FA"
MONO = "DejaVu Sans Mono"
TOKEN = re.compile(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)")


class Writer:
    """Insere parágrafos, tabelas e figuras antes de um elemento-âncora."""

    def __init__(self, doc, anchor):
        self.doc = doc
        self.anchor = anchor
        self.table_no = 0
        self.fig_no = 0

    # ------------------------------------------------------------ básicos
    def _place(self, el):
        self.anchor.addprevious(el)
        return el

    def _para(self, style: str | None = None):
        p = self.doc.add_paragraph(style=style)
        self._place(p._p)
        return p

    @staticmethod
    def runs(p, text: str, size: float | None = None, color: str | None = None,
             italic: bool = False) -> None:
        """**negrito**, *itálico* e `código` dentro do texto."""
        for part in TOKEN.split(text):
            if not part:
                continue
            if part.startswith("**"):
                r = p.add_run(part[2:-2])
                r.bold = True
            elif part.startswith("`"):
                r = p.add_run(part[1:-1])
                r.font.name = MONO
                r.font.size = Pt((size or 10.5) - 1.5)
            elif part.startswith("*"):
                r = p.add_run(part[1:-1])
                r.italic = True
            else:
                r = p.add_run(part)
            if size and not part.startswith("`"):
                r.font.size = Pt(size)
            if italic:
                r.italic = True
            if color:
                r.font.color.rgb = RGBColor.from_string(color)

    def heading(self, text: str, level: int = 2):
        p = self._para(f"Heading {level}")
        p.paragraph_format.keep_with_next = True
        p.add_run(text)
        return p

    def sub(self, text: str):
        """Subtítulo de corpo (negrito, sem numeração)."""
        p = self._para()
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(text)
        r.bold = True
        r.font.color.rgb = RGBColor.from_string(NAVY)
        return p

    def para(self, text: str, size: float | None = None, align: str = "both",
             after: float = 5.0):
        p = self._para()
        pf = p.paragraph_format
        pf.space_after = Pt(after)
        pf.line_spacing = 1.08
        pf.alignment = {"both": WD_ALIGN_PARAGRAPH.JUSTIFY, "left": WD_ALIGN_PARAGRAPH.LEFT,
                        "center": WD_ALIGN_PARAGRAPH.CENTER}[align]
        self.runs(p, text, size)
        return p

    def bullets(self, items: list[str], size: float | None = None):
        for item in items:
            p = self.para("• " + item, size=size, after=2.0, align="left")
            p.paragraph_format.left_indent = Cm(0.35)
            p.paragraph_format.first_line_indent = Cm(-0.3)

    def code(self, text: str, size: float = 7.5):
        p = self._para()
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.0
        for i, line in enumerate(text.splitlines()):
            r = p.add_run(line)
            r.font.name = MONO
            r.font.size = Pt(size)
            if i < len(text.splitlines()) - 1:
                r.add_break()
        return p

    def caption(self, text: str):
        p = self._para()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(6)
        self.runs(p, text, size=8, italic=True)
        return p

    # ------------------------------------------------------------- tabelas
    def table(self, header: list[str], rows: list[list[str]], widths_cm: list[float],
              caption: str | None = None, size: float = 7.5, numeric: set[int] | None = None,
              caption_above: bool = False):
        numeric = numeric or set()
        if caption and caption_above:
            self.table_no += 1
            self.caption(f"Tabela {roman(self.table_no)} — {caption}")
        t = self.doc.add_table(rows=1 + len(rows), cols=len(header))
        tbl = t._tbl
        self._place(tbl)
        tblPr = tbl.tblPr
        for tag in ("w:tblStyle",):
            el = tblPr.find(qn(tag))
            if el is not None:
                tblPr.remove(el)
        borders = OxmlElement("w:tblBorders")
        for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
            b = OxmlElement(f"w:{side}")
            b.set(qn("w:val"), "single")
            b.set(qn("w:sz"), "4")
            b.set(qn("w:space"), "0")
            b.set(qn("w:color"), BORDER)
            borders.append(b)
        tblPr.append(borders)
        layout = OxmlElement("w:tblLayout")
        layout.set(qn("w:type"), "fixed")
        tblPr.append(layout)
        mar = OxmlElement("w:tblCellMar")
        for side, w in (("top", 25), ("left", 60), ("bottom", 25), ("right", 60)):
            m = OxmlElement(f"w:{side}")
            m.set(qn("w:w"), str(w))
            m.set(qn("w:type"), "dxa")
            mar.append(m)
        tblPr.append(mar)
        total = sum(widths_cm)
        tblW = tblPr.find(qn("w:tblW"))
        if tblW is None:
            tblW = OxmlElement("w:tblW")
            tblPr.append(tblW)
        tblW.set(qn("w:w"), str(int(total / 2.54 * 1440)))
        tblW.set(qn("w:type"), "dxa")
        grid = tbl.tblGrid
        for gc, w in zip(grid.findall(qn("w:gridCol")), widths_cm):
            gc.set(qn("w:w"), str(int(w / 2.54 * 1440)))
        for ri, row in enumerate(t.rows):
            if ri == 0:
                trPr = row._tr.get_or_add_trPr()
                h = OxmlElement("w:tblHeader")
                trPr.append(h)
            cant = OxmlElement("w:cantSplit")
            row._tr.get_or_add_trPr().append(cant)
            values = header if ri == 0 else rows[ri - 1]
            for ci, cell in enumerate(row.cells):
                cell.width = Cm(widths_cm[ci])
                tcPr = cell._tc.get_or_add_tcPr()
                if ri == 0 or ri % 2 == 0:
                    shd = OxmlElement("w:shd")
                    shd.set(qn("w:val"), "clear")
                    shd.set(qn("w:color"), "auto")
                    shd.set(qn("w:fill"), NAVY if ri == 0 else BAND)
                    tcPr.append(shd)
                p = cell.paragraphs[0]
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.0
                if ci in numeric and ri > 0:
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                text = str(values[ci]) if ci < len(values) else ""
                if ri == 0:
                    r = p.add_run(text)
                    r.bold = True
                    r.font.size = Pt(size)
                    r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                else:
                    self.runs(p, text, size)
        if caption and not caption_above:
            self.table_no += 1
            self.caption(f"Tabela {roman(self.table_no)} — {caption}")
        return t

    # -------------------------------------------------------------- figuras
    def figure(self, png: Path, width_cm: float, caption: str):
        p = self._para()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_after = Pt(0)
        p.add_run().add_picture(str(png), width=Cm(width_cm))
        self.fig_no += 1
        self.caption(f"Fig. {self.fig_no} — {caption}")

    def columns(self, template_sectPr, num: int):
        """Fecha a seção corrente (contínua) com `num` colunas."""
        p = self._para()
        p.paragraph_format.space_after = Pt(0)
        sect = copy.deepcopy(template_sectPr)
        for el in sect.findall(qn("w:type")):
            sect.remove(el)
        typ = OxmlElement("w:type")
        typ.set(qn("w:val"), "continuous")
        sect.insert(0, typ)
        cols = sect.find(qn("w:cols"))
        if num == 1:
            for k in list(cols.attrib):
                if k.endswith("}num"):
                    del cols.attrib[k]
        else:
            cols.set(qn("w:num"), str(num))
        p._p.get_or_add_pPr().append(sect)
        return p


def roman(n: int) -> str:
    vals = ((10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"))
    out = ""
    for v, s in vals:
        while n >= v:
            out += s
            n -= v
    return out


def set_text(paragraph, text: str, keep_first: int = 0) -> None:
    """Troca o texto mantendo a formatação dos primeiros `keep_first` runs
    e a do run seguinte (sem cor cinza de instrução)."""
    runs = paragraph.runs
    for r in runs[keep_first + 1:]:
        r._r.getparent().remove(r._r)
    r = runs[keep_first]
    r.text = text
    r.italic = False if keep_first == 0 and r.italic is None else r.italic
    r.font.color.rgb = None

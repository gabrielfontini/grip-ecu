"""Equivalência da RTA: script × livro × planilha.

A Planilha RTA oficial da disciplina não está disponível no ambiente do
projeto (feedback do M1). Este teste mostra que:

1. `analise/rta.py` reproduz os tempos de resposta de exemplos clássicos
   (Burns & Wellings, *Real-Time Systems and Programming Languages*, 4ª ed.,
   §11.5: conjunto a/b/c → R = 3, 6, 20) e o efeito do bloqueio B;
2. a planilha `.fods` gerada pelo script, recalculada pelo LibreOffice com as
   próprias fórmulas, dá os mesmos R que o script, tanto nos exemplos quanto
   no conjunto real de ISRs e tarefas do projeto.

Para comparar com a planilha oficial, basta lançar nela os mesmos C, T, D, B
e J da aba "RTA" e conferir a coluna "R final".

    python3 -m unittest tests/test_rta.py -v
"""
from __future__ import annotations

import copy
import csv
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analise"))
import rta  # noqa: E402


def textbook() -> list[rta.Item]:
    """Burns & Wellings: (T, C) = (7, 3), (12, 3), (20, 5) → R = 3, 6, 20."""
    return [rta.Item("a", "tarefa", "3", 7, 7, 3),
            rta.Item("b", "tarefa", "2", 12, 12, 3),
            rta.Item("c", "tarefa", "1", 20, 20, 5)]


def with_blocking() -> list[rta.Item]:
    """Mesmo conjunto com B = 1 em a e b (recurso compartilhado com c).

    Ra = 3 + 1 = 4; Rb = 3 + 1 + ⌈7/7⌉·3 = 7; Rc = 20 (c não bloqueia).
    """
    items = textbook()
    items[0].B = items[1].B = 1
    return items


def with_jitter() -> list[rta.Item]:
    """ISR com C = 1, T = 5 e uma tarefa com J = 2 acima da última.

    t1 (T=10, C=2, S=J=2) sobre a ISR: R = 2 + 2 + ⌈R/5⌉·1 → 5.
    t2 (T=40, C=10): R = 10 + ⌈R/5⌉·1 + ⌈(R+2)/10⌉·2 → 10→16→18→18.
    """
    return [rta.Item("isr", "ISR", "15", 5, None, 1),
            rta.Item("t1", "tarefa", "2", 10, 10, 2, S=2),
            rta.Item("t2", "tarefa", "1", 40, 40, 10)]


def spreadsheet_r(items: list[rta.Item]) -> dict[str, float]:
    """Gera a .fods, recalcula no LibreOffice e lê a coluna "R final"."""
    with tempfile.TemporaryDirectory() as tmp:
        fods = Path(tmp) / "rta.fods"
        rta.build_fods(fods, items)
        subprocess.run(["soffice", "--headless", "--convert-to", "csv",
                        "--outdir", tmp, str(fods)],
                       check=True, capture_output=True, timeout=180)
        with (Path(tmp) / "rta.csv").open(encoding="utf-8") as fh:
            rows = list(csv.reader(fh))
    header = next(r for r in rows if "R final [µs]" in r)
    name_col, r_col = header.index("Item"), header.index("R final [µs]")
    out = {}
    for r in rows[rows.index(header) + 1:]:
        if len(r) > r_col and r[name_col] and r[r_col] not in ("", "—"):
            out[r[name_col]] = float(r[r_col])
    return out


class ScriptMatchesTextbook(unittest.TestCase):
    def check(self, items, expected):
        rta.rta(items)
        got = {i.name: i.R for i in items if i.kind != "ISR"}
        self.assertEqual(got, expected)

    def test_burns_wellings(self):
        self.check(textbook(), {"a": 3, "b": 6, "c": 20})

    def test_blocking(self):
        self.check(with_blocking(), {"a": 4, "b": 7, "c": 20})

    def test_isr_and_jitter(self):
        self.check(with_jitter(), {"t1": 5, "t2": 18})


@unittest.skipUnless(shutil.which("soffice"), "LibreOffice (soffice) não instalado")
class SpreadsheetMatchesScript(unittest.TestCase):
    def check(self, items):
        items = copy.deepcopy(items)
        rta.rta(items)
        expected = {i.name: i.R for i in items if i.kind != "ISR"}
        got = spreadsheet_r(items)
        self.assertEqual(set(got), set(expected))
        for name, r in expected.items():
            self.assertAlmostEqual(got[name], r, places=3, msg=name)

    def test_examples(self):
        for items in (textbook(), with_blocking(), with_jitter()):
            self.check(items)

    def test_project_task_set(self):
        self.check(rta.ITEMS)


if __name__ == "__main__":
    unittest.main()

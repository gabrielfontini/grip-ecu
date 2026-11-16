#!/usr/bin/env python3
"""Gera docs/M1_Modelagem_e_Analise.pdf a partir do modelo e da RTA.

    python3 docs/m1/build.py        (ou: make m1)

Passos: diagramas SVG (modelo/diagramas.py) → RTA e planilha (analise/rta.py)
→ HTML (docs/m1/template.html) → PDF pelo Chrome/Chromium headless.
A planilha .xlsx é exportada da .fods pelo LibreOffice, se estiver instalado.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "modelo"))
sys.path.insert(0, str(ROOT / "analise"))

import diagramas  # noqa: E402
import rta  # noqa: E402

TASK_INFO = {
    # nome: (tipo, pilha [palavras], classe)
    "tCanRx": ("esporádica (fila)", 192, "firm"),
    "tSafety": ("esporádica (notificação) + timeout 20 ms", 192, "hard"),
    "tEstimator": ("periódica", 192, "firm"),
    "tTractionCtrl": ("periódica", 256, "hard"),
    "tCanTx": ("periódica, gatekeeper CAN", 192, "hard"),
    "tHilRx": ("esporádica (stream)", 256, "soft"),
    "tHilCtrl": ("periódica", 192, "soft"),
    "tHilTx": ("esporádica (fila), gatekeeper UART", 192, "soft"),
    "Tmr Svc": ("timer do FreeRTOS", 256, "soft"),
    "tDiagnostics": ("periódica", 256, "soft"),
}


def us(v: float) -> str:
    v = round(v)
    return f"{v:,}".replace(",", " ")


def ms(v_us: float) -> str:
    v = v_us / 1000
    return (f"{v:g}".replace(".", ",")) + " ms"


def pct(v: float) -> str:
    return f"{v * 100:.1f}".replace(".", ",") + " %"


def task_rows() -> str:
    out = []
    for t in rta.TASKS:
        kind, stack, cls = TASK_INFO[t.name]
        out.append(
            f"<tr><td class='n'>{t.prio}</td><td><code>{t.name}</code></td><td>{kind}</td>"
            f"<td class='n'>{ms(t.T)}</td><td class='n'>{ms(t.D)}</td>"
            f"<td class='n'>{us(t.C)} µs</td><td class='n'>{stack}</td>"
            f"<td>{t.resources}</td><td>{cls}</td></tr>")
    return "\n".join(out)


def rta_rows() -> str:
    out = []
    for it in rta.ITEMS:
        u = pct(it.C / it.T)
        if it.kind == "ISR":
            out.append(f"<tr><td>ISR {it.name}</td><td class='n'>NVIC {it.prio}</td>"
                       f"<td class='n'>{us(it.T) if it.T >= 100 else str(it.T).replace('.', ',')}</td>"
                       f"<td class='n'>—</td><td class='n'>{us(it.C)}</td><td class='n'>—</td>"
                       f"<td class='n'>—</td><td class='n'>{u}</td><td class='n'>—</td><td>—</td>"
                       f"<td class='n'>—</td></tr>")
            continue
        ok = it.R <= it.D
        verdict = "<span class='ok'>OK</span>" if ok else "<span class='bad'>VIOLA</span>"
        out.append(f"<tr><td><code>{it.name}</code></td><td class='n'>{it.prio}</td>"
                   f"<td class='n'>{us(it.T)}</td><td class='n'>{us(it.D)}</td>"
                   f"<td class='n'>{us(it.C)}</td><td class='n'>{us(it.B)}</td>"
                   f"<td class='n'>{us(it.S)}</td><td class='n'>{u}</td>"
                   f"<td class='n'><b>{us(it.R)}</b></td><td>{verdict}</td>"
                   f"<td class='n'>{us(it.D - it.R)}</td></tr>")
    return "\n".join(out)


def chain_rows(ch: dict) -> str:
    rows = [f"<tr><td>{name}</td><td class='n'>{us(v)}</td></tr>" for name, v in ch["parts"]]
    rows.append(f"<tr><th>Total</th><th class='n'>{us(ch['total_us'])} µs ≈ "
                f"{ch['total_us'] / 1000:.1f} ms</th></tr>".replace(".", ","))
    return "\n".join(rows)


def hiltx_variant() -> float:
    """R de tHilTx com as mensagens de diagnóstico espalhadas (ação do M2)."""
    saved = {t.name: t.S for t in rta.TASKS}
    for t in rta.TASKS:
        if t.name == "tHilTx":
            t.S = round(rta.S_HILTX_M2)
    rta.rta()
    r = next(t.R for t in rta.TASKS if t.name == "tHilTx")
    for t in rta.TASKS:
        t.S = saved[t.name]
    rta.rta()
    return r


def find_chrome() -> str:
    for name in ("google-chrome", "chromium", "chromium-browser", "google-chrome-stable"):
        path = shutil.which(name)
        if path:
            return path
    sys.exit("Chrome/Chromium não encontrado: abra docs/m1/M1.html e imprima em PDF.")


def main() -> None:
    diagramas.main()
    rta.main()
    r_m2 = hiltx_variant()
    ch = rta.chain()
    hiltx = next(t for t in rta.TASKS if t.name == "tHilTx")

    html = (Path(__file__).parent / "template.html").read_text(encoding="utf-8")
    for name in diagramas.DIAGRAMS:
        svg = (ROOT / "modelo" / "svg" / f"{name}.svg").read_text(encoding="utf-8")
        html = html.replace(f"{{{{SVG:{name}}}}}", svg)
    u_isr = sum(i.C / i.T for i in rta.ISRS)
    u_tasks = sum(t.C / t.T for t in rta.TASKS)
    subs = {
        "TASK_ROWS": task_rows(), "RTA_ROWS": rta_rows(), "CHAIN_ROWS": chain_rows(ch),
        "U_ISR": pct(u_isr), "U_TASKS": pct(u_tasks), "U_TOTAL": pct(u_isr + u_tasks),
        "HILTX_S": f"{us(hiltx.S)} µs", "HILTX_R": f"{us(hiltx.R)} µs",
        "HILTX_S_M2": f"{us(rta.S_HILTX_M2)} µs", "HILTX_R_M2": f"{us(r_m2)} µs",
        "E2E": f"{us(ch['isr_to_control_us'])} µs",
    }
    for key, val in subs.items():
        html = html.replace(f"{{{{{key}}}}}", val)
    assert "{{" not in html, "placeholder sem valor no template"

    out_html = Path(__file__).parent / "M1.html"
    out_html.write_text(html, encoding="utf-8")
    pdf = ROOT / "docs" / "M1_Modelagem_e_Analise.pdf"
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run([find_chrome(), "--headless=new", "--disable-gpu",
                        f"--user-data-dir={profile}", "--no-pdf-header-footer",
                        f"--print-to-pdf={pdf}", out_html.as_uri()],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(pdf.relative_to(ROOT))

    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice:
        with tempfile.TemporaryDirectory() as profile:
            subprocess.run([soffice, f"-env:UserInstallation=file://{profile}", "--headless",
                            "--convert-to", "xlsx", "--outdir", str(ROOT / "analise"),
                            str(ROOT / "analise" / "planilha_rta_m1.fods")],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("analise/planilha_rta_m1.xlsx")
    else:
        print("LibreOffice ausente: abra analise/planilha_rta_m1.fods e salve como .xlsx",
              file=sys.stderr)


if __name__ == "__main__":
    os.chdir(ROOT)
    main()

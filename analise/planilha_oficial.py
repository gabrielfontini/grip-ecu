#!/usr/bin/env python3
"""Lança a RTA medida de um ensaio na Planilha RTA oficial da disciplina.

    python3 analise/planilha_oficial.py ensaios/<data>_e8_carga

Lê docs/Projeto_SE2_Planilha_RTA.xlsx (modelo do professor, sem alterar as
fórmulas), preenche a aba "RTA" com os mesmos C, T, D e B da RTA de
analise/medicoes.py (tempos em ms) e grava, na pasta do ensaio:
    planilha_rta_oficial.xlsx   a planilha preenchida
    planilha_rta_oficial.pdf    a aba RTA recalculada pelo LibreOffice (captura)
    planilha_rta_oficial.json   R final e "Escalonável?" lidos de volta

A planilha oficial tem 15 linhas, não tem coluna de autossuspensão (S) e não
modela jitter de liberação. Por isso:
  * as ISRs são agrupadas em 5 linhas (mesmo T ou T mais curto, C somado),
    acima de todas as tarefas;
  * o S da tCanTx e da tHilTx entra na coluna B da própria tarefa (só pesa no
    R dela, como no rta.py);
  * o jitter J = S que essas duas tarefas impõem às de baixo fica de fora;
    o rta.py o inclui, então o R do rta.py é ≥ o da planilha e é o que vale.
Requer openpyxl e o LibreOffice (soffice) para recalcular.
"""
from __future__ import annotations

import csv
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analise"))
import medicoes  # noqa: E402

TEMPLATE = ROOT / "docs/Projeto_SE2_Planilha_RTA.xlsx"
FIRST_ROW, LAST_ROW = 7, 21

# Grupos de ISR: (linha da planilha, itens do rta.py somados, T adotado [µs])
ISR_GROUPS = (
    ("ISR SysTick + TIM6 (tick 1 kHz)", ("SysTick (tick do FreeRTOS)", "TIM6 (timebase da HAL)"), None),
    ("ISR FDCAN1_IT0 RX + TX completo", ("FDCAN1_IT0 RX FIFO0", "FDCAN1 TX completo"), None),
    ("ISR FDCAN1_IT1 erro/bus-off + EXTI15_10 (B1, rajada de bounce)",
     ("FDCAN1_IT1 erro/bus-off", "EXTI15_10 (B1/PC13)"), None),
    ("ISR LPUART1 RX (por byte, linha saturada)", ("LPUART1 RX (1 byte)",), None),
    ("ISR LPUART1 TX (0x81 a cada 10 ms + diagnóstico a cada 200 ms)",
     ("LPUART1 TX 0x81", "LPUART1 TX diagnóstico"), None),
)


def rows_for(run_dir: Path, margin: float) -> list[dict]:
    run = medicoes.load_run(run_dir)
    tasks = medicoes.task_table(run["records"])
    system = medicoes.system_table(run)
    rr = medicoes.rta_measured(tasks, system, margin)
    by_name = {it.name: it for it in rr["items"]}
    measured = {r["task"]: r["R_measured_us"] for r in rr["rows"]}
    out = []
    for label, names, _ in ISR_GROUPS:
        items = [by_name[n] for n in names]
        out.append({"name": label, "kind": "E" if "B1" in label or "erro" in label else "P",
                    "C": sum(i.C for i in items), "T": min(i.T for i in items), "D": None,
                    "B": 0.0, "R_med": None,
                    "obs": "; ".join(f"{i.name}: C={i.C} µs, T={i.T} µs ({i.basis})" for i in items)})
    for it in rr["items"]:
        if it.kind == "ISR":
            continue
        kind = "P" if it.name not in ("tCanRx", "tSafety", "tHilTx") else "E"
        obs = it.basis + (f"; B = {it.B} µs + S = {it.S} µs (autossuspensão)" if it.S else "")
        out.append({"name": it.name, "kind": kind, "C": it.C, "T": it.T, "D": it.D,
                    "B": it.B + it.S, "R_med": measured.get(it.name), "obs": obs})
    if len(out) > LAST_ROW - FIRST_ROW + 1:
        raise SystemExit("mais de 15 linhas: agrupe mais ISRs")
    return out


def fill(rows: list[dict], dest: Path, title: str) -> None:
    wb = openpyxl.load_workbook(TEMPLATE)
    ws = wb["RTA"]
    for k, r in enumerate(rows):
        n = FIRST_ROW + k
        ws[f"A{n}"] = r["name"]
        ws[f"B{n}"] = r["kind"]
        ws[f"C{n}"] = round(r["C"] / 1000.0, 6)
        ws[f"D{n}"] = round(r["T"] / 1000.0, 6)
        ws[f"E{n}"] = None if r["D"] is None else round(r["D"] / 1000.0, 6)
        ws[f"F{n}"] = k + 1
        ws[f"G{n}"] = round(r["B"] / 1000.0, 6)
        ws[f"AC{n}"] = None if r["R_med"] is None else round(r["R_med"] / 1000.0, 6)
        ws[f"AG{n}"] = r["obs"][:250]
    ws["A4"] = title
    wb.save(dest)


def recalc(xlsx: Path) -> list[list[str]]:
    """Recalcula no LibreOffice (exporta a aba RTA para CSV e PDF)."""
    soffice = shutil.which("soffice")
    if soffice is None:
        return []
    with tempfile.TemporaryDirectory() as tmp:
        profile = f"-env:UserInstallation=file://{tmp}/lo"
        subprocess.run([soffice, profile, "--headless", "--convert-to",
                        'csv:Text - txt - csv (StarCalc):44,34,76,1,,0,false,true,false,false,false,2',
                        "--outdir", tmp, str(xlsx)], check=True, capture_output=True, timeout=120)
        sheet = next(Path(tmp).glob(f"{xlsx.stem}-RTA.csv"))
        rows = list(csv.reader(sheet.open(encoding="utf-8")))
        # Cópia só para a captura: aba RTA numa página paisagem, sem as
        # colunas de iteração R0–R15 e as auxiliares (a .xlsx entregue fica
        # igual ao modelo do professor).
        printable = Path(tmp) / f"{xlsx.stem}.xlsx"
        wb = openpyxl.load_workbook(xlsx)
        wb["Instruções"].sheet_state = "hidden"
        ws = wb["RTA"]
        for col in [openpyxl.utils.get_column_letter(i) for i in range(9, 25)] + ["AE", "AF", "AH", "AI", "AJ", "AK"]:
            ws.column_dimensions[col].hidden = True
        ws.column_dimensions["AG"].width = 60
        ws.print_area = "A1:AG30"
        ws.page_setup.orientation = "landscape"
        ws.page_setup.paperSize = ws.PAPERSIZE_A4
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 1
        wb.save(printable)
        subprocess.run([soffice, profile, "--headless", "--convert-to", "pdf",
                        "--outdir", str(Path(tmp) / "pdf"), str(printable)],
                       check=True, capture_output=True, timeout=120)
        shutil.copy(Path(tmp) / "pdf" / f"{xlsx.stem}.pdf", xlsx.with_suffix(".pdf"))
    return rows


def main() -> None:
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit(__doc__)
    margin = float(sys.argv[2]) if len(sys.argv) > 2 else 1.2
    rows = rows_for(run_dir, margin)
    dest = run_dir / "planilha_rta_oficial.xlsx"
    fill(rows, dest, f"Ensaio {run_dir.name}: C medido (DWT) × {margin:g}, B medido; "
                     "gerado por analise/planilha_oficial.py")
    sheet = recalc(dest)
    result = []
    for k, r in enumerate(rows):
        line = sheet[FIRST_ROW - 1 + k] if len(sheet) >= FIRST_ROW + k else []
        def col(letter: str) -> str:
            idx = openpyxl.utils.column_index_from_string(letter) - 1
            return line[idx] if idx < len(line) else ""
        result.append({"name": r["name"], "R_final_ms": col("Y"), "escalonavel": col("AA"),
                       "folga_ms": col("AB"), "R_medido_ms": col("AC"), "confere": col("AD")})
    summary = {r[0]: r[1] for r in sheet[22:30] if len(r) > 1} if sheet else {}
    out = {"rows": result, "resumo": summary}
    (run_dir / "planilha_rta_oficial.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    for r in result:
        print(f"{r['name']:<40} R={r['R_final_ms']:>10} {r['escalonavel']:>4} "
              f"medido={r['R_medido_ms']:>8} {r['confere']}")
    for k, v in summary.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()

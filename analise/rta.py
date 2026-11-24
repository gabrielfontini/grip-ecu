#!/usr/bin/env python3
"""RTA preliminar (M1) da ECU de controle de tração.

Gera, só com a biblioteca padrão:
  analise/planilha_rta_m1.fods  planilha com as fórmulas da RTA (abre no
                                LibreOffice/Excel; `make rta` também exporta .xlsx)
  analise/rta_m1.json           resultados para o relatório

Modelo: prioridade fixa preemptiva, com bloqueio B, auto-suspensão S e
jitter J que uma tarefa de prioridade mais alta impõe às de baixo (J = S):

    R(n+1) = C + B + S + sum_{h in hp(i)} ceil((R(n) + J_h) / T_h) * C_h

As ISRs entram como itens de prioridade máxima (só C e T; todas preemptam
qualquer tarefa). Os valores de C são ORÇAMENTOS (estimativa), não medições.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, asdict, field
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent

# Bytes por ms na VCP a 115200 8N1 (10 bits por byte).
UART_BYTES_PER_MS = 115200 / 10 / 1000
HIL_OVERHEAD = 8                      # SOF(2) + cabeçalho(4) + CRC(2)
MSG_0x81 = 16 + HIL_OVERHEAD          # comando do atuador, 10 ms
MSG_0x82 = 64 + HIL_OVERHEAD          # diagnóstico, 1 s
MSG_0x83 = 64 + HIL_OVERHEAD          # temporização, 1 s
MSG_0x84 = 30 + HIL_OVERHEAD          # run-time stats, 1 s


def uart_us(nbytes: int, baud: int = 115200) -> float:
    """Tempo de linha [µs] de `nbytes` na VCP em 8N1 (10 bits por byte)."""
    return nbytes * 10 / baud * 1e6


@dataclass
class Item:
    name: str
    kind: str            # "ISR" ou "tarefa"
    prio: str            # NVIC (ISR) ou prioridade FreeRTOS (tarefa)
    T: float             # período ou intervalo mínimo entre chegadas [µs]
    D: float | None      # prazo relativo [µs] (None para ISR)
    C: float             # WCET orçado [µs]
    B: float = 0.0       # bloqueio [µs]
    S: float = 0.0       # auto-suspensão [µs]
    basis: str = ""      # base da estimativa de C / T
    resources: str = ""
    R: float | None = None
    iterations: list[float] = field(default_factory=list)

    @property
    def J(self) -> float:
        return self.S


# --- ISRs (todas acima de qualquer tarefa) ---------------------------------
ISRS = [
    Item("SysTick (tick do FreeRTOS)", "ISR", "15", 1000, None, 4,
         basis="tick 1 kHz; xTaskIncrementTick + troca de contexto"),
    Item("TIM6 (timebase da HAL)", "ISR", "15", 1000, None, 1,
         basis="HAL_IncTick a 1 kHz"),
    Item("EXTI15_10 (B1/PC13)", "ISR", "5", 100000, None, 20,
         basis="2 µs por borda × rajada de até 10 bordas de bounce; "
               "acionamentos ≥ 100 ms"),
    Item("FDCAN1_IT0 RX FIFO0", "ISR", "6", 2500, None, 12,
         basis="esvazia até 3 quadros (≈4 µs cada): timestamp, PA8, "
               "xQueueSendFromISR"),
    Item("FDCAN1 TX completo", "ISR", "6", 5000, None, 2,
         basis="2 quadros a cada 10 ms (TSC1 + status); vTaskNotifyGiveFromISR"),
    Item("FDCAN1_IT1 erro/bus-off", "ISR", "7", 10000, None, 3,
         basis="mudança de estado de erro; Tmin adotado 10 ms"),
    Item("LPUART1 RX (1 byte)", "ISR", "7", round(1000 / UART_BYTES_PER_MS, 1),
         None, 3, basis="11 520 B/s com a linha saturada; "
                        "xStreamBufferSendFromISR"),
    Item("LPUART1 TX (1 byte)", "ISR", "7", round(1000 / UART_BYTES_PER_MS, 1),
         None, 3, basis="11 520 B/s com a linha saturada (pessimista)"),
]

# --- Tarefas em ordem de prioridade (Deadline Monotonic) --------------------
B_MUTEX = 50.0   # maior seção sob state_mutex / scheduler suspenso (orçado)

# tHilTx: tempo de linha que a mensagem 0x81 pode esperar + o seu próprio.
# Projeto atual: 0x82, 0x83 e 0x84 saem juntos no mesmo segundo.
S_HILTX_ATUAL = uart_us(MSG_0x82 + MSG_0x83 + MSG_0x84 + MSG_0x81)
# Ação do M2: espalhar 0x82/0x83/0x84 em janelas de 10 ms diferentes.
S_HILTX_M2 = uart_us(max(MSG_0x82, MSG_0x83, MSG_0x84) + MSG_0x81)

TASKS = [
    Item("tCanRx", "tarefa", "10", 2500, 2500, 150, B_MUTEX,
         basis="decodificação J1939 (3 PGNs) + cópia sob mutex",
         resources="can_rx_queue, state_mutex, ecu.events"),
    Item("tSafety", "tarefa", "9", 20000, 5000, 80, B_MUTEX,
         basis="debounce, idades dos dados, CanDriver_ServiceBusOff",
         resources="notificação, state_mutex, ecu.events, FDCAN (PSR/CCCR)"),
    Item("tEstimator", "tarefa", "8", 5000, 5000, 120, B_MUTEX,
         basis="filtro de 1ª ordem em float (FPU) sob mutex",
         resources="state_mutex"),
    Item("tTractionCtrl", "tarefa", "7", 5000, 5000, 180, B_MUTEX,
         basis="slip + PI em float, 2× xQueueOverwrite, xTimerReset",
         resources="state_mutex, ecu.events, control_mailbox, "
                   "hil_control_mailbox, tmSlipHold"),
    Item("tCanTx", "tarefa", "6", 10000, 10000, 180, B_MUTEX, S=2 * 2000,
         basis="codifica TSC1 (+status a cada 100 ms); S = 2 envios × "
               "timeout de 2 ms se a FIFO TX lotar (sem ACK)",
         resources="control_mailbox (peek), FDCAN TX (gatekeeper), notificação"),
    Item("tHilRx", "tarefa", "5", 10000, 10000, 120, B_MUTEX,
         basis="parser de 36 B/quadro de planta + CRC-16",
         resources="hil_rx_stream, hil_plant_queue, ecu.events"),
    Item("tHilCtrl", "tarefa", "4", 10000, 10000, 120, B_MUTEX,
         basis="consome hil_plant_queue, monta 0x81",
         resources="hil_plant_queue, state_mutex, hil_control_mailbox, "
                   "hil_tx_queue"),
    Item("tHilTx", "tarefa", "3", 10000, 10000, 100, B_MUTEX,
         S=round(S_HILTX_ATUAL),
         basis="enquadra + CRC; S = tempo de linha (0x82+0x83+0x84 à frente "
               "+ a própria 0x81)",
         resources="hil_tx_queue, LPUART1 TX (gatekeeper), notificação"),
    Item("Tmr Svc", "tarefa", "2", 5000, 5000, 20, B_MUTEX,
         basis="comando xTimerReset a cada 5 ms durante a intervenção; "
               "callback limpa SLIP_HOLD",
         resources="fila de comandos do timer, ecu.events"),
    Item("tDiagnostics", "tarefa", "1", 1000000, 1000000, 600, 0.0,
         basis="uxTaskGetSystemState (15 tarefas) + 3 mensagens HIL",
         resources="hil_tx_queue, state_mutex, scheduler suspenso"),
]

ITEMS = ISRS + TASKS
N_ITER = 10


def rta(items: list[Item] | None = None) -> None:
    items = ITEMS if items is None else items
    for i, it in enumerate(items):
        if it.kind == "ISR":
            continue
        hp = items[:i]
        r = it.C + it.B + it.S
        it.iterations = [r]
        for _ in range(N_ITER):
            nxt = it.C + it.B + it.S + sum(
                math.ceil((r + h.J) / h.T) * h.C for h in hp)
            it.iterations.append(nxt)
            if nxt == r:
                break
            r = nxt
        it.R = r


def chain(items: list[Item] | None = None) -> dict:
    """Pior latência fim a fim HRW chega ao FDCAN → TSC1 no barramento."""
    items = ITEMS if items is None else items
    by = {t.name: t for t in items if t.kind != "ISR"}
    isr_rx = next(i for i in items if i.name.startswith("FDCAN1_IT0"))
    frame_us = 160 * 2.0          # quadro estendido de 8 B com stuffing ≈ 160 bits a 500 kbit/s
    parts = [
        ("ISR FDCAN1_IT0 (C)", isr_rx.C),
        ("R tCanRx", by["tCanRx"].R),
        ("espera da próxima liberação do tEstimator (≤ T)", by["tEstimator"].T),
        ("R tTractionCtrl (inclui tEstimator, mesmo tick)", by["tTractionCtrl"].R),
        ("espera da próxima liberação do tCanTx (≤ T)", by["tCanTx"].T),
        ("R tCanTx sem timeout de FIFO", by["tCanTx"].R - by["tCanTx"].S),
        ("transmissão do TSC1 (≈160 bits a 500 kbit/s)", frame_us),
    ]
    isr_to_ctrl = isr_rx.C + by["tCanRx"].R + by["tEstimator"].T + by["tTractionCtrl"].R
    return {"parts": parts, "total_us": sum(p[1] for p in parts),
            "isr_to_control_us": isr_to_ctrl}


# --------------------------------------------------------------------------- #
# Planilha (OpenDocument plano, .fods)
# --------------------------------------------------------------------------- #
COLS = ["#", "Item", "Tipo", "Prio", "T [µs]", "D [µs]", "C orçado [µs]",
        "B [µs]", "S [µs]", "J = S [µs]", "U = C/T"] + \
       [f"R{k} [µs]" for k in range(N_ITER + 1)] + \
       ["R final [µs]", "Convergiu", "R ≤ D", "Folga D−R [µs]", "Base da estimativa",
        "Recursos do núcleo"]


def col_letter(idx: int) -> str:
    s = ""
    idx += 1
    while idx:
        idx, rem = divmod(idx - 1, 26)
        s = chr(65 + rem) + s
    return s


def cell(value=None, formula: str | None = None, style: str | None = None,
         kind: str | None = None) -> str:
    attrs = []
    if style:
        attrs.append(f'table:style-name="{style}"')
    if formula is not None:
        attrs.append(f'table:formula="of:={escape(formula, {chr(34): "&quot;"})}"')
        return f"<table:table-cell {' '.join(attrs)}/>"
    if value is None:
        return f"<table:table-cell {' '.join(attrs)}/>"
    if isinstance(value, (int, float)) and kind != "string":
        attrs.append(f'office:value-type="float" office:value="{value}"')
        return f"<table:table-cell {' '.join(attrs)}><text:p>{value}</text:p></table:table-cell>"
    return (f"<table:table-cell {' '.join(attrs)} office:value-type=\"string\">"
            f"<text:p>{escape(str(value))}</text:p></table:table-cell>")


def row(cells: list[str]) -> str:
    return "<table:table-row>" + "".join(cells) + "</table:table-row>"


M1_TITLE = ("RTA preliminar — ECU de controle de tração (M1). "
            "Valores de C são orçamentos; substituir pelos medidos no M2/M3.")


def build_fods(path: Path, items: list[Item] | None = None, title: str = M1_TITLE,
               c_header: str = "C orçado [µs]") -> None:
    items = ITEMS if items is None else items
    c = {name: col_letter(i) for i, name in enumerate(COLS)}
    first = 4                                    # linha da primeira ISR
    last = first + len(items) - 1
    T, Ccol, Jcol = c["T [µs]"], c["C orçado [µs]"], c["J = S [µs]"]
    rows = [
        row([cell(title, style="title")]),
        row([cell("R(n+1) = C + B + S + Σ_hp ⌈(R(n) + J_h)/T_h⌉·C_h  ·  "
                  "edite C, T, B ou S nas colunas amarelas; o resto recalcula.")]),
        row([cell(c_header if h == "C orçado [µs]" else h, style="head") for h in COLS]),
    ]
    for i, it in enumerate(items):
        r = first + i
        hp_rng = lambda col: f"[.${col}${first}:.${col}${r - 1}]"  # noqa: E731
        cells = [
            cell(i + 1), cell(it.name, kind="string"), cell(it.kind),
            cell(it.prio, kind="string"),
            cell(it.T, style="input"),
            cell(it.D if it.D is not None else "—", style="input"),
            cell(it.C, style="input"), cell(it.B, style="input"),
            cell(it.S, style="input"),
            cell(formula=f"[.{c['S [µs]']}{r}]"),
            cell(formula=f"[.{Ccol}{r}]/[.{T}{r}]", style="pct"),
        ]
        if it.kind == "ISR":
            cells += [cell("—") for _ in range(N_ITER + 1)]
            cells += [cell("—"), cell("—"), cell("—"), cell("—")]
        else:
            base = f"[.{Ccol}{r}]+[.{c['B [µs]']}{r}]+[.{c['S [µs]']}{r}]"
            cells.append(cell(formula=base))
            for k in range(1, N_ITER + 1):
                prev = f"[.{c[f'R{k - 1} [µs]']}{r}]"
                if i == 0:                       # sem ninguém de prioridade maior
                    cells.append(cell(formula=base))
                    continue
                cells.append(cell(formula=(
                    f"{base}+SUMPRODUCT(ROUNDUP(({prev}+{hp_rng(Jcol)})/"
                    f"{hp_rng(T)};0)*{hp_rng(Ccol)})")))
            rl = f"[.{c[f'R{N_ITER} [µs]']}{r}]"
            rp = f"[.{c[f'R{N_ITER - 1} [µs]']}{r}]"
            dd = f"[.{c['D [µs]']}{r}]"
            cells += [
                cell(formula=rl, style="result"),
                cell(formula=f'IF({rl}={rp};"sim";"NÃO")'),
                cell(formula=f'IF({rl}<={dd};"OK";"VIOLA")'),
                cell(formula=f"{dd}-{rl}"),
            ]
        cells += [cell(it.basis, kind="string"), cell(it.resources, kind="string")]
        rows.append(row(cells))

    u = c["U = C/T"]
    n_isr = sum(1 for it in items if it.kind == "ISR")
    rows += [
        row([]),
        row([cell(""), cell("Utilização das ISRs"), cell(""), cell(""), cell(""),
             cell(""), cell(""), cell(""), cell(""), cell(""),
             (cell(formula=f"SUM([.{u}{first}:.{u}{first + n_isr - 1}])", style="pct")
              if n_isr else cell(0, style="pct"))]),
        row([cell(""), cell("Utilização das tarefas"), cell(""), cell(""), cell(""),
             cell(""), cell(""), cell(""), cell(""), cell(""),
             cell(formula=f"SUM([.{u}{first + n_isr}:.{u}{last}])", style="pct")]),
        row([cell(""), cell("Utilização total"), cell(""), cell(""), cell(""),
             cell(""), cell(""), cell(""), cell(""), cell(""),
             cell(formula=f"SUM([.{u}{first}:.{u}{last}])", style="pct")]),
    ]

    has_chain = any(i.name.startswith("FDCAN1_IT0") for i in items)
    ch = chain(items) if has_chain else {"parts": []}
    chain_rows = [row([cell("Cadeia fim a fim: HRW no FDCAN → TSC1 no barramento",
                            style="title")]),
                  row([cell("Parcela", style="head"), cell("µs", style="head")])]
    for name, val in ch["parts"]:
        chain_rows.append(row([cell(name, kind="string"), cell(round(val, 1))]))
    n = len(ch["parts"])
    chain_rows.append(row([cell("Total (pior caso)", style="head"),
                           cell(formula=f"SUM([.B3:.B{2 + n}])", style="result")]))

    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
 xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
 xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
 xmlns:number="urn:oasis:names:tc:opendocument:xmlns:datastyle:1.0"
 xmlns:of="urn:oasis:names:tc:opendocument:xmlns:of:1.2"
 office:version="1.2" office:mimetype="application/vnd.oasis.opendocument.spreadsheet">
<office:automatic-styles>
 <number:percentage-style style:name="N_pct"><number:number number:decimal-places="2" number:min-integer-digits="1"/><number:text>%</number:text></number:percentage-style>
 <style:style style:name="title" style:family="table-cell"><style:text-properties fo:font-weight="bold" fo:font-size="12pt"/></style:style>
 <style:style style:name="head" style:family="table-cell"><style:table-cell-properties fo:background-color="#d9e2f3"/><style:text-properties fo:font-weight="bold"/></style:style>
 <style:style style:name="input" style:family="table-cell"><style:table-cell-properties fo:background-color="#fff2cc"/></style:style>
 <style:style style:name="result" style:family="table-cell"><style:table-cell-properties fo:background-color="#e2efda"/><style:text-properties fo:font-weight="bold"/></style:style>
 <style:style style:name="pct" style:family="table-cell" style:data-style-name="N_pct"/>
</office:automatic-styles>
<office:body><office:spreadsheet>
<table:table table:name="RTA">{''.join(rows)}</table:table>
{f'<table:table table:name="Cadeia">{"".join(chain_rows)}</table:table>' if has_chain else ""}
</office:spreadsheet></office:body></office:document>
"""
    path.write_text(xml, encoding="utf-8")


def main() -> None:
    rta()
    ch = chain()
    u_isr = sum(i.C / i.T for i in ISRS)
    u_tasks = sum(t.C / t.T for t in TASKS)
    result = {
        "items": [asdict(i) | {"J": i.J} for i in ITEMS],
        "u_isr": u_isr, "u_tasks": u_tasks, "u_total": u_isr + u_tasks,
        "chain": ch,
        "hiltx": {"S_atual_us": S_HILTX_ATUAL, "S_m2_us": S_HILTX_M2,
                  "bytes": {"0x81": MSG_0x81, "0x82": MSG_0x82,
                            "0x83": MSG_0x83, "0x84": MSG_0x84}},
    }
    (HERE / "rta_m1.json").write_text(json.dumps(result, indent=1, ensure_ascii=False),
                                      encoding="utf-8")
    build_fods(HERE / "planilha_rta_m1.fods")

    print(f"{'item':28s} {'T':>9s} {'D':>9s} {'C':>6s} {'B':>5s} {'S':>7s} {'R':>9s}  ok")
    for it in ITEMS:
        if it.kind == "ISR":
            print(f"{it.name:28s} {it.T:9.1f} {'-':>9s} {it.C:6.0f}")
            continue
        ok = "OK" if it.R <= it.D else "VIOLA"
        print(f"{it.name:28s} {it.T:9.0f} {it.D:9.0f} {it.C:6.0f} {it.B:5.0f} "
              f"{it.S:7.0f} {it.R:9.0f}  {ok}  iter={len(it.iterations) - 1}")
    print(f"U isr={u_isr:.2%} tarefas={u_tasks:.2%} total={u_isr + u_tasks:.2%}")
    print(f"tHilTx S atual={S_HILTX_ATUAL:.0f} µs, com escalonamento do diag={S_HILTX_M2:.0f} µs")
    print(f"cadeia HRW→TSC1 pior caso={ch['total_us']:.0f} µs; "
          f"ISR→fim do controle={ch['isr_to_control_us']:.0f} µs")


if __name__ == "__main__":
    main()

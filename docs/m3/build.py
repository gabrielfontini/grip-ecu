#!/usr/bin/env python3
"""Relatório final (M3) no modelo de artigo do professor.

    python3 docs/m3/build.py          (ou: make m3)

Lê os ensaios de docs/m3/config.json, refaz analise/medicoes.py em cada um,
preenche docs/Projeto_SE2_Modelo_Relatorio_Final.docx e gera
    docs/M3_Relatorio_Final.docx
    docs/M3_Relatorio_Final.pdf      (LibreOffice headless)
Requer python-docx e cairosvg (pip install -r docs/m3/requirements.txt) e o
LibreOffice (soffice). Todos os números do texto vêm dos ensaios; ensaio
ausente aparece como "—".
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import cairosvg
from docx import Document
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "analise"))
sys.path.insert(0, str(HERE))
import medicoes  # noqa: E402
from docxkit import Writer, roman, set_text  # noqa: E402

TEMPLATE = ROOT / "docs/Projeto_SE2_Modelo_Relatorio_Final.docx"
OUT_DOCX = ROOT / "docs/M3_Relatorio_Final.docx"
OUT_PDF = ROOT / "docs/M3_Relatorio_Final.pdf"
COL_W = 7.9      # largura útil de uma coluna [cm]
PAGE_W = 16.9    # largura útil da página [cm]


# --------------------------------------------------------------------------- #
# números
# --------------------------------------------------------------------------- #
def n(v, nd: int = 1, unit: str = "") -> str:
    if v is None or v == "":
        return "—"
    if isinstance(v, bool):
        return "sim" if v else "não"
    if isinstance(v, float):
        s = f"{v:,.{nd}f}".replace(",", " ").replace(".", ",")
    elif isinstance(v, int):
        s = f"{v:,}".replace(",", " ")
    else:
        s = str(v)
    return s + (f" {unit}" if unit else "")


def ms(us, nd: int = 2) -> str:
    return "—" if us is None else n(us / 1000.0, nd)


def git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                               check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def load() -> tuple[dict, dict[str, dict]]:
    cfg = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
    res = {}
    for key, rel in cfg["ensaios"].items():
        path = ROOT / rel
        if (path / "ecu.jsonl").exists():
            res[key] = medicoes.analyse(path, cfg.get("margem", 1.2))
            res[key]["path"] = path
    return cfg, res


def svg_png(svg: Path, tmp: Path, width_px: int = 2200) -> Path:
    out = tmp / (svg.stem + ".png")
    cairosvg.svg2png(url=str(svg), write_to=str(out), output_width=width_px,
                     background_color="white")
    return out


def task(res: dict | None, name: str) -> dict:
    if not res:
        return {}
    return next((t for t in res["tasks"] if t["task"] == name), {})


def rta_row(res: dict | None, name: str) -> dict:
    if not res:
        return {}
    return next((r for r in res["rta"]["rows"] if r["task"] == name), {})


def isr(res: dict | None, name: str) -> dict:
    if not res or not res["system"].get("isr"):
        return {}
    return next((i for i in res["system"]["isr"]["isrs"] if i["name"] == name), {})


def fault(res: dict | None, test: str) -> list[dict]:
    if not res:
        return []
    return [f for f in res["system"]["plant"].get("faults", []) if f.get("test") == test]


# --------------------------------------------------------------------------- #
# documento
# --------------------------------------------------------------------------- #
def build(cfg: dict, R: dict[str, dict], tmp: Path) -> None:
    doc = Document(TEMPLATE)
    body = doc.element.body
    kids = list(body.iterchildren())
    paras = doc.paragraphs
    e8, e8o2, e8m2 = R.get("E8"), R.get("E8_O2"), R.get("E8_M2")
    s8 = e8["system"] if e8 else {}
    commit = git("rev-parse", "--short", "HEAD")
    fw_commit = (e8 or {}).get("meta", {}).get("git", {}).get("commit", "")[:7] or commit
    video = cfg.get("video") or "(link do vídeo no README)"

    # ---------------- cabeçalho --------------------------------------------
    set_text(paras[0], "ECU de controle de tração com FreeRTOS na NUCLEO-G431RB: "
                       "planta veicular virtual em malha fechada por CAN")
    set_text(paras[1], "Gabriel Fontini Ferreira")
    set_text(paras[2], "Sistemas Embarcados 2 — Engenharia Eletrônica — Repositório: "
                       f"github.com/gabrielfontini/grip-ecu (tag final; firmware ensaiado no commit "
                       f"{fw_commit}) — Vídeo: {video}")
    ctrl = rta_row(e8, "tTractionCtrl")
    worst = min((r for r in (e8 or {}).get("rta", {}).get("rows", []) if r["D_us"]),
                key=lambda r: r["D_us"] - r["R_analytic_us"], default={})
    resumo = (
        "Este trabalho implementa uma ECU de controle de tração (TCS) numa NUCLEO-G431RB com "
        "FreeRTOS. Um modelo veicular próprio, em Python, publica as velocidades das rodas por "
        "CAN/J1939 a 500 kbit/s; a ECU calcula o escorregamento a cada 5 ms e devolve o limite de "
        "torque (TSC1) a cada 10 ms. São seis tarefas de aplicação e três de supervisão HIL, com "
        "prioridades por Deadline Monotonic, fila de recepção alimentada pela ISR do FDCAN, mutex com "
        "herança de prioridade, gatekeepers de CAN e UART, notificações de tarefa, event group e um "
        "temporizador one-shot. O C de cada tarefa e de cada ISR é medido na placa pelo contador DWT, "
        "e a RTA com bloqueio usa esses valores com 20 % de margem. Num ensaio de 300 s com carga "
        "máxima (split-μ, eventos de baixo μ, 500 quadros/s extras e acionamentos do botão B1), "
        f"nenhum prazo foi perdido: o R máximo medido da malha de controle foi "
        f"{ms(ctrl.get('R_measured_us'))} ms, abaixo do limite analítico de "
        f"{ms(ctrl.get('R_analytic_us'))} ms e do prazo de 5 ms, e a menor folga analítica, da "
        f"{worst.get('task', '—')}, é {ms((worst.get('D_us') or 0) - (worst.get('R_analytic_us') or 0))} ms. "
        "Ensaios de falha (dado vencido, bus-off, rajada, CRC e perda proposital de prazo) "
        "confirmam o fail-safe e a degradação da planta.")
    set_text(paras[3], resumo, keep_first=1)
    set_text(paras[4], "sistemas de tempo real; FreeRTOS; análise de tempo de resposta; "
                       "controle de tração; CAN/J1939; hardware-in-the-loop.", keep_first=1)

    # remove o conteúdo de exemplo das duas seções do corpo
    sect2 = next(k for k in kids[6:] if k.tag == qn("w:p") and
                 k.find(qn("w:pPr")) is not None and k.find(qn("w:pPr")).find(qn("w:sectPr")) is not None)
    i2 = kids.index(sect2)
    for el in kids[6:i2]:
        body.remove(el)
    final_sect = kids[-1]
    for el in kids[i2 + 2:-1]:          # mantém o parágrafo com a quebra de página
        body.remove(el)
    two_col = sect2.find(qn("w:pPr")).find(qn("w:sectPr"))

    w = Writer(doc, sect2)
    figs: dict[str, Path] = {}
    for name in ("03_ibd", "07_sd_cadeia_principal", "01_req", "02_bdd", "04_stm_tTractionCtrl",
                 "05_stm_tSafety", "06_stm_tHilRx", "08_sd_evento_B1"):
        figs[name] = svg_png(ROOT / "modelo/svg" / f"{name}.svg", tmp)

    # ---------------- I ------------------------------------------------------
    w.heading("I. Introdução")
    w.para("O controle de tração reduz o torque do motor quando uma roda motriz patina, mantendo o "
           "escorregamento perto do pico de aderência, em torno de 10–20 % [5]. Em veículos, essa função "
           "fica numa ECU que lê as rodas pela rede CAN e pede ao motor um limite de torque pela mensagem "
           "TSC1 do SAE J1939 [4]. A dinâmica é rápida: com torque alto em piso de baixo μ a roda sai do pico "
           "de aderência em poucas dezenas de milissegundos, por isso o controle roda a 5 ms e precisa de "
           "garantias temporais, não só de desempenho médio.")
    w.para("O objetivo foi projetar, implementar e verificar essa ECU como sistema de tempo real com "
           "FreeRTOS [3] numa NUCLEO-G431RB [2], [10], em malha fechada com uma planta virtual própria pelo "
           "barramento CAN real, e mostrar com medições que todos os prazos são cumpridos. A Seção II traz "
           "os requisitos e a justificativa do RTOS; a III, o modelo; a IV, a arquitetura; a V, a análise de "
           "escalonabilidade; a VI, os ensaios; a VII discute o contrato e as limitações. Os apêndices trazem "
           "a matriz de rastreabilidade, a configuração do FreeRTOS, os diagramas e a planilha RTA oficial.")

    # ---------------- II -----------------------------------------------------
    w.heading("II. Requisitos e justificativa do RTOS")
    w.table(["ID", "Requisito", "T", "D", "Classe"],
            [["RT1", "tratar quadro CAN de roda (HRW)", "2,5", "2,5", "firm"],
             ["RT2", "calcular slip e limite de torque", "5", "5", "hard"],
             ["RT3", "enviar TSC1 ao motor", "10", "10", "hard"],
             ["RT4", "B1 ou bus-off → torque seguro", "20*", "5", "hard"],
             ["RT5", "roda sem dados > 50 ms → 0 %", "20", "20", "hard"]],
            [0.9, 4.2, 0.9, 0.9, 1.0], "Requisitos temporais (ms). *intervalo mínimo entre chegadas.",
            numeric={2, 3})
    w.para("Perder RT2 deixa o slip crescer sem correção: a roda patina e o pneu aquece até perder 30 % "
           "do atrito (falha física da planta). Sem TSC1 por mais de 100 ms (RT3) a planta aplica a "
           "demanda do motorista sem limite. RT4 e RT5 levam o torque a 0 % em falhas; RT1 é firm porque "
           "um quadro velho só piora o controle, mas a fila não pode encher.")
    w.para("**Por que não um laço principal.** São quatro taxas (2,5/5/10/20 ms), ~110 quadros CAN/s "
           "assíncronos com rajadas e um diagnóstico longo pela VCP. Num laço, o pior caso de uma volta soma "
           "tudo: só a transmissão de diagnóstico leva milissegundos, e um envio CAN sem ACK espera o "
           "timeout. Isso estoura os 5 ms de RT2 e RT4. Com prioridades fixas, o diagnóstico é preemptado, "
           "a ISR só enfileira, uma falha de rede bloqueia apenas a tarefa que transmite, e a RTA prova "
           "R ≤ D por tarefa.")
    w.para("**Contrato MoSCoW.** Must: R1–R11, RT1–RT5 e F1–F5 (ler HRW/EEC1, limitar torque por slip "
           "com histerese 12 %/8 %, enviar TSC1, fail-safe, planta própria). Should: F6 diagnóstico pela "
           "VCP e F7 painel/CSV. Could: F8 cenários e perfis; F9 SystemView. Não houve mudança de escopo "
           "depois do M1. As mudanças de hardware (transceivers SN65HVD251, adaptador C3CAN, osciloscópio "
           "no lugar do analisador lógico) estão em `docs/mudancas.md`.")

    # ---------------- III ----------------------------------------------------
    w.heading("III. Modelagem")
    w.para("O modelo SysML/UML é gerado por código (`modelo/diagramas.py`) e foi atualizado com o "
           "firmware final. O diagrama de requisitos liga RT1–RT5 às tarefas; o BDD e o IBD (Fig. 1) mostram "
           "a planta no PC, o adaptador C3CAN, o barramento e a NUCLEO com os itemFlows (PGNs e mensagens "
           "HIL). As máquinas de estado da tTractionCtrl, da tSafety e da tHilRx e os diagramas de sequência "
           "da cadeia principal (da ISR do FDCAN ao TSC1) e do evento B1 estão no Apêndice C.")
    w.columns(two_col, 2)
    w.figure(figs["03_ibd"], PAGE_W * 0.86, "IBD do sistema: cadeia CAN (HRW/EEC1/EBC2 → ECU, TSC1 → planta) "
             "e canal de supervisão HIL pela VCP.")
    w.columns(two_col, 1)
    w.para("A alocação de funções a tarefas seguiu o roteiro da Complementar B: cada taxa ou evento "
           "do requisito virou uma tarefa (RT1 → tCanRx, RT2 → tEstimator + tTractionCtrl, RT3 → tCanTx, "
           "RT4/RT5 → tSafety); o que não tem prazo próprio (diagnóstico) foi para a menor prioridade; "
           "recursos com um único dono (FDCAN TX, UART TX) ganharam um gatekeeper.")

    # ---------------- IV -----------------------------------------------------
    w.heading("IV. Arquitetura de software")
    w.para("O firmware tem nove tarefas mais o serviço de timers (Tabela II). As prioridades seguem o "
           "Deadline Monotonic; nos empates de D, a tSafety fica acima do controle porque a consequência "
           "de atrasar um fail-safe é a mais grave e a reação dela é curta (C ≈ "
           f"{n(task(e8, 'tSafety').get('C_max_us'), 0)} µs), e o tEstimator fica acima da tTractionCtrl para "
           "respeitar a precedência no mesmo tick. As três tarefas HIL entram na RTA, mas não contam para R1.")
    rows = []
    kinds = {"tCanRx": "esporádica (fila)", "tSafety": "esporádica + timeout",
             "tEstimator": "periódica", "tTractionCtrl": "periódica", "tCanTx": "periódica, gatekeeper",
             "tHilRx": "periódica (M3)", "tHilCtrl": "periódica", "tHilTx": "esporádica, gatekeeper",
             "Tmr Svc": "timer do kernel", "tDiagnostics": "periódica"}
    for r in (e8 or {}).get("rta", {}).get("rows", []):
        rows.append([r["prio"], r["task"], kinds.get(r["task"], ""), ms(r["T_us"], 1), ms(r["D_us"], 1)])
    w.table(["Prio", "Tarefa", "Tipo", "T", "D"], rows, [0.8, 2.0, 3.0, 0.9, 0.9],
            "Tarefas (T e D em ms), prioridade FreeRTOS (maior = mais urgente).", numeric={0, 3, 4})
    w.sub("Objetos do núcleo")
    hold = max((t.get("mutex_hold_max_us") or 0.0) for t in (e8 or {}).get("tasks", [{}])) if e8 else None
    w.bullets([
        "**Fila** `can_rx_queue` (32 quadros): desacopla a ISR do FDCAN da decodificação J1939; 32 cobre "
        "quatro rajadas de 8 quadros em 20 ms. Perdas contadas: "
        f"{n(s8.get('can_rx_losses'))} no ensaio de carga.",
        "**Mutex** `state_mutex`, com herança de prioridade: protege o estado do veículo lido e escrito "
        "por cinco tarefas; as seções só copiam estruturas (maior seção medida "
        f"{n(hold)} µs). Mutex e não semáforo binário porque há dono e inversão de prioridade possível.",
        "**Gatekeepers** tCanTx e tHilTx: são as únicas que transmitem; a espera pelo fim da transmissão "
        "é por notificação com timeout, sem espera ocupada e nunca com o mutex tomado.",
        "**Mailboxes** (fila de 1 com `xQueueOverwrite`): controle → tCanTx/tHilCtrl, porque o consumidor só "
        "quer o comando mais recente e o produtor nunca deve bloquear.",
        "**Anel de RX do HIL** (512 B, sem trava): bytes da UART sem fronteira de mensagem. Era um stream "
        "buffer; como a tHilRx agora é periódica e ninguém precisa ser acordado por byte, a ISR só grava o "
        "byte e avança o índice (um produtor, um consumidor). 512 B cobrem T + R ≤ 20 ms a 230 400 bit/s.",
        "**Notificações de tarefa**: B1 e erro do FDCAN → tSafety; TX completo → gatekeepers. Há um "
        "receptor conhecido, então é mais leve que um semáforo.",
        "**Event group** `ecu.events`: estado (TC ativo, retenção, inibição, dado vencido, bus-off) lido "
        "por várias tarefas sem consumir.",
        "**Timer one-shot** `tmSlipHold` (150 ms): retenção mínima da intervenção sem uma tarefa extra.",
    ], size=9.5)
    w.sub("Interrupções")
    w.para("Toda ISR só carimba o instante (TIM2), move dados e notifica (API FromISR); o trabalho vai "
           "para tarefas. A ISR do FDCAN esvazia a FIFO de hardware para a fila; a do B1 notifica a "
           "tSafety; a da LPUART é tratada direto nos registradores (byte para o anel, próximo byte no TDR, "
           "notificação no fim), sem a HAL, que custava até ~27 µs por byte em -O0. Cada handler é medido "
           "pelo DWT em tempo exclusivo, descontando as ISRs medidas que o interrompem (Tabela III). As "
           "prioridades NVIC ficam em 5–7, todas ≥ "
           "`configLIBRARY_MAX_SYSCALL_INTERRUPT_PRIORITY`.")
    isr_rows = []
    for name, label in (("FDCAN1_IT0", "FDCAN1_IT0 (RX/TX)"), ("FDCAN1_IT1", "FDCAN1_IT1 (erro)"),
                        ("EXTI15_10 (B1)", "EXTI15_10 (B1)"), ("LPUART1", "LPUART1 (1 byte)"),
                        ("TIM6", "TIM6 (HAL)")):
        a, b = isr(e8, name), isr(e8o2, name)
        isr_rows.append([label, n(a.get("count")), n(a.get("max_us")), n(b.get("max_us"))])
    w.table(["ISR", "n", "C máx -O0", "C máx -O2"], isr_rows, [3.0, 1.9, 1.5, 1.5],
            "C das ISRs medido pelo DWT no ensaio de carga [µs].", numeric={1, 2, 3})
    w.sub("Driver próprio (R9) e memória (R8)")
    w.para("O driver do FDCAN (`can_driver.h/.c`) tem interface própria: filtros por PGN no hardware, "
           "ISR de RX para a fila, `CanDriver_Send` com timeout por notificação, erros por IRQ e "
           "recuperação de bus-off (fora do barramento por 100 ms, depois religa). É testado pelo firmware "
           "de fumaça e pelos ensaios E4 e E5. A alocação é dinâmica só na inicialização, com `heap_4` de "
           f"16 KiB (heap livre mínimo {n(s8.get('heap_free_min_bytes'))} B); nada é alocado depois que o "
           "escalonador começa. Os hooks de estouro de pilha (método 2) e de falha de malloc levam a um "
           "estado seguro. A maior ocupação de pilha medida foi "
           f"{n(max((t.get('stack_used_pct') or 0.0) for t in (e8 or {}).get('tasks', [{}])) if e8 else None)} %"
           " (tabela completa no Apêndice B).")

    # ---------------- V ------------------------------------------------------
    w.heading("V. Análise de escalonabilidade")
    w.para("**C medido.** O firmware mede o C de cada job pelo DWT (170 MHz). Os hooks "
           "`traceTASK_SWITCHED_IN/OUT` param o relógio enquanto a tarefa está preemptada por outra; as "
           "ISRs que caem dentro do job continuam contando, o que é pessimista. O R é medido desde a "
           "liberação: o tick que liberou a tarefa (hook de tick) ou o timestamp da ISR que a acordou. "
           f"Ensaio de carga de {n(e8['meta']['args']['duration'] if e8 else None, 0)} s, build -O0; os "
           "máximos somam dezenas de milhares de amostras por tarefa (Tabela IV, coluna n). Um WCET medido é "
           "uma estimativa por baixo, por isso a RTA usa C = 1,2 × máximo medido.")
    w.para("**Bloqueio.** Com herança de prioridade, cada job é bloqueado no máximo uma vez por seção "
           "crítica de prioridade menor [7]: B = maior seção do `state_mutex` mantida por uma tarefa de "
           "prioridade menor (DWT, mensagem 0x86). Até o M2 somava-se o trecho com o escalonador suspenso "
           "pelo `uxTaskGetSystemState` das run-time stats (0,6–0,9 ms): uma tarefa liberada nesse intervalo "
           "não roda até o resume, como num bloqueio por prioridade menor. No M3 as run-time stats usam "
           "`vTaskGetInfo` por tarefa, que não suspende o escalonador, e esse termo vale "
           f"{n(s8.get('scheduler_lock_max_us'))} µs.")
    w.para("**Autossuspensão.** A tCanTx e a tHilTx esperam o fim da transmissão: S entra no R delas e "
           "como jitter (J = S) para as tarefas de baixo, conforme o modelo de autossuspensão [13]:")
    w.para("R = C + B + S + Σₕ ⌈(R + Jₕ)/Tₕ⌉·Cₕ ,  h ∈ hp", align="center")
    rows = []
    for r in (e8 or {}).get("rta", {}).get("rows", []):
        t = task(e8, r["task"])
        slack = None if r["R_analytic_us"] is None else r["D_us"] - r["R_analytic_us"]
        rows.append([r["task"], n(t.get("n")), n(t.get("C_max_us")), ms(r["C_us"], 3), ms(r["T_us"], 1),
                     ms(r["D_us"], 1), ms(r["B_us"], 3), ms(r["S_us"], 2), ms(r["R_analytic_us"], 2),
                     ms(r["R_measured_us"], 2), ms(slack, 2)])
    w.columns(two_col, 2)
    w.table(["Tarefa", "n (amostras)", "C máx. DWT [µs]", "C [ms]", "T", "D", "B", "S", "R an.",
             "R med.", "D − R an."], rows,
            [2.4, 1.7, 1.7, 1.3, 1.1, 1.1, 1.3, 1.1, 1.4, 1.4, 1.4],
            "Tempos em ms, analíticos × medidos (ensaio de carga, -O0). C = 1,2 × C máx. DWT; "
            "B = maior seção crítica do mutex de prioridade menor; S = autossuspensão. O Tmr Svc é do kernel e "
            "não tem R medido.",
            size=7.5, numeric=set(range(1, 11)))
    w.columns(two_col, 1)
    u = (e8 or {}).get("rta", {})
    w.para(f"A utilização total com margem, ISRs incluídas, é {n((u.get('u_total') or 0) * 100)} %, dos quais "
           f"{n((u.get('u_isr') or 0) * 100)} % são das ISRs. O maior termo é o RX da LPUART1, modelado com a "
           "linha saturada (uma IRQ a cada 43,4 µs), porque o PC é externo; o TX segue o tráfego que a ECU gera "
           "(uma 0x81 a cada 10 ms e um diagnóstico a cada 200 ms). Como D ≠ T em "
           "parte das tarefas, Liu & Layland [8] não se aplica e a RTA [6] decide. Todas as tarefas têm "
           "R analítico ≤ D e R medido ≤ R analítico. Os mesmos C, T, D e B lançados na planilha RTA "
           "oficial dão os mesmos R (Apêndice D). A planilha não modela J; com ele o `rta.py` dá R iguais "
           "ou maiores, e é o que vale.")
    if e8m2:
        w.para("**tHilRx (feedback do M2).** No M2 ela bloqueava no stream buffer com nível de disparo de "
               f"1 byte e acordava a cada byte ({n(round(task(e8m2, 'tHilRx').get('n', 0) / max(1.0, e8m2['system']['uptime_s'])), 0)} "
               "ativações/s), enquanto a RTA usava T = 10 ms. Agora ela é periódica (10 ms) e esvazia o "
               f"buffer: {n(round(task(e8, 'tHilRx').get('n', 0) / max(1.0, s8.get('uptime_s') or 1)), 0)} "
               f"ativações/s, até {n((s8.get('isr') or {}).get('hil_rx_bytes_max'))} B por job, e a CPU dela "
               f"caiu de {n(task(e8m2, 'tHilRx').get('cpu_avg_pct'), 2)} % para "
               f"{n(task(e8, 'tHilRx').get('cpu_avg_pct'), 2)} %.")

    # ---------------- VI -----------------------------------------------------
    w.heading("VI. Verificação experimental")
    w.para("**Instrumentos.** (i) Na placa: DWT e TIM2 (1 µs) medem C, R, jitter, bloqueio, pilhas e CPU, "
           "enviados pela VCP nas mensagens 0x82–0x86 e 0x89; (ii) o executor da planta "
           "(`planta/run_ensaio.py`) grava o CSV a 100 Hz, conta TSC1 atrasados (> 15 ms) e ausentes "
           "(> 100 ms) e injeta as falhas; (iii) `candump` registra o barramento; (iv) um osciloscópio USB "
           "Hantek 6074BE mede os pinos de trace PB10 (ISR FDCAN), PB5 (tTractionCtrl) e PA8 (fim a fim) com "
           "estatística de milhares de quadros (`tools/osc_medir.py`). Cada ensaio grava o commit do "
           "firmware em `meta.json`.")
    phys = ROOT / cfg.get("camada_fisica", "")
    if (phys / "osc_can.svg").exists():
        o = json.loads((phys / "osciloscopio.json").read_text(encoding="utf-8"))
        w.para("**Camada física (E0).** Antes dos ensaios, o teste de fumaça (`can_smoke_test` + "
               "`tools/can_smoke_check.py`) passou 4/4. No osciloscópio, o barramento tem dominante com CANH "
               f"{n(o['dominante']['CANH_V'], 2)} V e CANL {n(o['dominante']['CANL_V'], 2)} V (diferencial "
               f"{n(o['dominante']['diferencial_V'], 2)} V), recessivo em {n(o['recessivo']['CANH_V'], 2)} V e bit "
               f"de 2 µs (Fig. {w.fig_no + 1}). Essa captura foi feita no diagnóstico de uma falha do adaptador: os GPIO4/GPIO6 "
               "do ESP32-C3 pararam de funcionar e o TWAI foi movido para os GPIO7/GPIO10.")
        w.figure(svg_png(phys / "osc_can.svg", tmp, 1800), COL_W,
                 "CANH e CANL no osciloscópio (Hantek 6074BE), 500 kbit/s.")
    w.table(["Ensaio", "Como", "Resultado"], ensaio_rows(R), [1.3, 2.9, 3.7],
            "Ensaios do M3 (pastas em `ensaios/`).", size=7)
    eo = R.get("E8_OSC")
    scope = (eo or {}).get("scope") or {}
    ch = scope.get("canais", {})
    if ch:
        isr_osc = ch.get("PB10 ISR FDCAN RX", {})
        ctl_osc = ch.get("PB5 tTractionCtrl", {})
        e2e_osc = ch.get("PA8 fim a fim (ISR→controle)", {})
        per = scope.get("PB5 período", {})
        tc = task(eo, "tTractionCtrl")
        so = eo["system"]
        w.para(f"**Osciloscópio × medição na placa.** Num E8 de {n(eo['meta']['args']['duration'], 0)} s com a mesma "
               f"carga ({eo['run']}), o osciloscópio capturou {n(scope.get('quadros'))} quadros de 13 ms a "
               f"{n(scope.get('taxa_amostragem_MSa_s'), 2)} MSa/s e {n(scope.get('quadros_isr'))} quadros disparados em "
               f"PB10 a {n(scope.get('taxa_isr_MSa_s'), 0)} MSa/s (Tabela {roman(w.table_no + 1)}, "
               f"Fig. {w.fig_no + 1}). O job da tTractionCtrl em PB5 "
               f"(início → fim, com preempções) chegou a {n(ctl_osc.get('max_us'))} µs, contra {n(tc.get('span_max_us'))} µs "
               f"do DWT; o jitter do período de 5 ms foi {n(per.get('jitter_max_us'))} µs nos dois. A ISR do FDCAN "
               f"em PB10 (só o callback) deu {n(isr_osc.get('max_us'))} µs, contra {n(isr(eo, 'FDCAN1_IT0').get('max_us'))} µs "
               "do DWT, que mede o handler inteiro com o despacho da HAL; a RTA usa o maior. PA8 sobe em qualquer "
               "quadro com o PGN do HRW/EBC2 (inclusive a carga do `cangen`) e desce no fim do controle: máximo de "
               f"{n((e2e_osc.get('max_us') or 0) / 1000.0, 2)} ms, limitado pela espera da próxima liberação de 5 ms, "
               f"como o fim a fim do TIM2 ({n((so.get('e2e_isr_to_control_max_us') or 0) / 1000.0, 2)} ms).")
        w.table(["Sinal", "n", "Osciloscópio máx.", "Placa (DWT/TIM2) máx."],
                [["PB10 ISR FDCAN (µs)", n(isr_osc.get("n")), n(isr_osc.get("max_us")), n(isr(eo, "FDCAN1_IT0").get("max_us"))],
                 ["PB5 job do controle (µs)", n(ctl_osc.get("n")), n(ctl_osc.get("max_us")), n(tc.get("span_max_us"))],
                 ["PB5 jitter do período (µs)", n(per.get("n")), n(per.get("jitter_max_us")), n(tc.get("jitter_us"))],
                 ["PA8 fim a fim (ms)", n(e2e_osc.get("n")), n((e2e_osc.get("max_us") or 0) / 1000.0, 2),
                  n((so.get("e2e_isr_to_control_max_us") or 0) / 1000.0, 2)]],
                [2.7, 1.2, 2.0, 2.0], "Conferência externa: osciloscópio × DWT/TIM2 no mesmo ensaio.",
                size=7.5, numeric={1, 2, 3})
        osc_svg = eo["path"] / "osc_periodo.svg"
        if osc_svg.exists():
            w.columns(two_col, 2)
            w.figure(svg_png(osc_svg, tmp, 2200), PAGE_W * 0.85,
                     "Pinos de trace no Hantek 6074BE durante o E8: PB10 sobe a cada quadro na ISR do FDCAN, "
                     "PB5 é o job da tTractionCtrl a cada 5 ms e PA8 vai da chegada de um quadro de roda ao fim "
                     "do controle.")
            w.columns(two_col, 1)
    malha = R.get("E2")
    if malha:
        w.columns(two_col, 2)
        w.figure(svg_png(malha["path"] / "grafico_malha.svg", tmp), PAGE_W * 0.8,
                 f"Malha fechada pelo CAN (ensaio {malha['run']}): velocidade, slip e limite de torque da ECU; "
                 "faixas amarelas = controle ativo.")
        w.columns(two_col, 1)
    w.para("**Discrepâncias.** (1) R medido ≪ R analítico: a RTA soma o pior caso de cada termo ao mesmo "
           "tempo (instante crítico com todas as tarefas e ISRs liberadas juntas, B inteiro, margem de 20 % e o "
           "RX da UART com a linha saturada), o que não acontece na bancada, onde a VCP leva ~36 B a cada 10 ms. "
           "(2) A tHilTx tem o R medido mais próximo do analítico, porque o S dela (tempo de linha) acontece de "
           "fato a cada mensagem de diagnóstico. (3) O C do DWT de uma tarefa inclui as ISRs que caem dentro "
           "do job, o que explica máximos isolados bem acima da média. (4) No M2 o B medido (0,9 ms) vinha do "
           "escalonador suspenso pelas run-time stats; com `vTaskGetInfo` ele virou a seção do mutex, e o R "
           "analítico de todas as tarefas caiu ~0,8 ms.")
    w.para(overheat_text(R))
    w.para(misc_text(R))

    # ---------------- VII ----------------------------------------------------
    w.heading("VII. Discussão")
    w.para("**Contrato.** Todos os Must foram demonstrados na placa: R1–R11 (Apêndice A), RT1–RT5 com R "
           "medido ≤ R analítico ≤ D, e F1–F5 nos ensaios E1–E9. Os dois Should (F6 diagnóstico pela VCP e "
           "F7 painel/CSV) e o Could F8 (cenários e perfis) também. F9 (SystemView) foi substituído pelos "
           "hooks de trace com DWT e pelo osciloscópio.")
    o2 = ""
    if e8o2:
        c0, c2 = task(e8, "tTractionCtrl").get("C_max_us"), task(e8o2, "tTractionCtrl").get("C_max_us")
        o2 = (f" Em -O2 (E8 com a mesma carga), o C máximo da tTractionCtrl caiu de {n(c0)} para {n(c2)} µs, "
              f"a ISR da FDCAN de {n(isr(e8, 'FDCAN1_IT0').get('max_us'))} para "
              f"{n(isr(e8o2, 'FDCAN1_IT0').get('max_us'))} µs, a CPU de {n(s8.get('cpu_load_max_pct'))} % para "
              f"{n(e8o2['system'].get('cpu_load_max_pct'))} % e a utilização da RTA de "
              f"{n((e8 or {}).get('rta', {}).get('u_total', 0) * 100)} % para {n(e8o2['rta']['u_total'] * 100)} %. "
              "A RTA de -O0 é conservadora para um build otimizado, mas o C tem de ser medido no build entregue.")
    w.para("**Limitações e ameaças à validade.** O WCET medido é uma estimativa por baixo: cobre os caminhos "
           "exercitados nos ensaios, por isso a margem de 20 %. Os números são de -O0, o build entregue." + o2 +
           " O RX da LPUART1 está modelado com a linha saturada, o que infla a interferência. O modelo da planta "
           "impõe o slip durante o evento de baixo μ, então ele mede a reação da ECU, mas não a física fina do "
           "pneu. A planta roda no PC sem garantias de tempo real; por isso os tempos de prazo são medidos na "
           "placa e a planta só conta atrasos.")
    w.para("**O que faria diferente.** Mediria as ISRs desde o M1: duas decisões só apareceram quando o C "
           "delas foi medido (a HAL por byte na UART e o escalonador suspenso pelas run-time stats). "
           "Conferiria o endereço de origem dos PGNs recebidos e usaria DMA na UART do HIL, que tiraria a "
           "IRQ por byte da RTA.")

    # ---------------- VIII ---------------------------------------------------
    w.heading("VIII. Conclusão")
    w.para("A ECU cumpre os cinco requisitos temporais na placa, em malha fechada pelo CAN real, com C e "
           "B medidos e RTA com bloqueio que fecha para todas as tarefas, inclusive as do HIL. O controle de "
           f"5 ms teve R máximo de {ms(ctrl.get('R_measured_us'))} ms contra {ms(ctrl.get('R_analytic_us'))} ms "
           "analíticos, nenhum prazo perdido em carga máxima, e os ensaios de falha levaram o torque a 0 % "
           "dentro dos prazos de RT4 e RT5. A perda proposital de prazo (E9) mostrou a planta degradando, o "
           "que confirma que os requisitos temporais justificam o RTOS.")

    # ---------------- IA e referências --------------------------------------
    w.heading("Declaração de uso de ferramentas de IA")
    w.para(cfg["declaracao_ia"], size=9.5)
    w.heading("Referências")
    for ref in REFS:
        w.para(ref, size=8.5, align="left", after=2.0)

    # ---------------- apêndices (página inteira) -----------------------------
    wa = Writer(doc, final_sect)
    wa.table_no, wa.fig_no = w.table_no, w.fig_no
    wa.heading("Apêndice A — Matriz de rastreabilidade", 1)
    wa.para("Uma linha por requisito. Código em `firmware/traction_ecu/Core/`; ensaios em `ensaios/`; "
            "versão detalhada, com a coluna de medição, em `docs/rastreabilidade.md`.", size=9)
    wa.table(["Requisito", "Elemento do modelo", "Código", "Verificação (ensaio / evidência)", "Status"],
             MATRIX, [2.6, 3.0, 4.6, 5.3, 1.4], size=7)
    wa.heading("Apêndice B — Configuração do FreeRTOS e memória", 1)
    wa.table(["Macro (FreeRTOSConfig.h)", "Valor", "Justificativa"], FREERTOS, [5.2, 2.6, 9.1],
             "Valores não padrão do FreeRTOSConfig.h.", size=7.5)
    stack_rows = [[t["task"], n(t.get("stack_words")), n((t.get("stack_words") or 0) - (t.get("hwm_words") or 0)),
                   n(t.get("hwm_words")), n(t.get("stack_used_pct"))]
                  for t in (e8 or {}).get("tasks", [])]
    wa.table(["Tarefa", "Pilha [palavras]", "Usado [palavras]", "Livre mín. (HWM)", "Uso [%]"], stack_rows,
             [3.5, 3.0, 3.0, 3.0, 2.0], "High-water mark de todas as pilhas no ensaio de carga.",
             size=7.5, numeric={1, 2, 3, 4})
    wa.heading("Apêndice C — Diagramas SysML/UML", 1)
    for name, cap, width in (
            ("01_req", "Diagrama de requisitos (RT1–RT5).", PAGE_W),
            ("02_bdd", "BDD da arquitetura (hardware, firmware e planta).", PAGE_W),
            ("07_sd_cadeia_principal", "Sequência da cadeia principal, da ISR do FDCAN ao TSC1.", PAGE_W),
            ("04_stm_tTractionCtrl", "Máquina de estados da tTractionCtrl.", PAGE_W),
            ("05_stm_tSafety", "Máquina de estados da tSafety.", PAGE_W),
            ("06_stm_tHilRx", "Máquina de estados da tHilRx periódica e do parser.", PAGE_W),
            ("08_sd_evento_B1", "Sequência do evento esporádico B1 (ISR → tSafety).", PAGE_W)):
        wa.figure(figs[name], width, cap)
    wa.heading("Apêndice D — Planilha RTA oficial e respostas ao feedback do M2", 1)
    sheet = (e8 or {}).get("path", Path()) / "planilha_rta_oficial.pdf"
    if sheet.exists():
        png = tmp / "planilha.png"
        subprocess.run(["pdftoppm", "-r", "170", "-png", "-singlefile", str(sheet), str(png.with_suffix(""))],
                       check=True)
        wa.figure(png, PAGE_W, "Planilha RTA oficial preenchida com os valores medidos e recalculada no "
                  "LibreOffice (`analise/planilha_oficial.py`; colunas de iteração ocultas na impressão).")
    wa.table(["Ponto do feedback (M2)", "O que foi feito", "Onde"], FEEDBACK, [4.2, 9.1, 3.6],
             "Respostas ao feedback do M2.", size=7.5)

    doc.save(OUT_DOCX)


def ensaio_rows(R: dict[str, dict]) -> list[list[str]]:
    rows = []

    def sys_(key):
        return R[key]["system"] if key in R else {}

    if "E1" in R or "E2" in R:
        e2 = R.get("E2", {})
        ev = e2.get("control", {})
        rows.append(["E1/E2", "sem slip; degrau de baixo μ (60 s)",
                     f"{n(ev.get('count'))} intervenções, menor {n(ev.get('min_dur_ms'))} ms (≥ 150 ms); "
                     f"reação slip ≥ 12 % → limite na planta p50 {n((ev.get('reaction_ms') or {}).get('p50'), 0)} ms"])
    if "E3" in R:
        f = fault(R["E3"], "E3 sensor loss")
        lat = [x.get("zero_limit_after_ms") for x in f if x.get("zero_limit_after_ms") is not None]
        rows.append(["E3", "planta para HRW/EEC1/EBC2 por 0,5 s a cada 5 s",
                     f"{len(lat)}/{len(f)} silêncios com TSC1 a 0 %; último HRW → 0 % máx "
                     f"{n(max(lat) if lat else None)} ms (critério ≤ 80 ms)"])
    if "E4" in R:
        s = sys_("E4")
        rows.append(["E4", "CANH–CANL em curto por ~1 s, várias vezes",
                     f"{n(s.get('can_bus_off_events'))} bus-off, {n(s.get('can_bus_off_recoveries'))} "
                     f"recuperações (religa após 100 ms); TEC/REC finais {n(s.get('can_tec'))}/{n(s.get('can_rec'))}; "
                     f"planta sem TSC1 por {n(s.get('plant', {}).get('ecu_command', {}).get('max_interval_ms'), 0)} ms"])
    if "E5" in R:
        s = sys_("E5")
        rows.append(["E5", "`cangen` a 1 000 quadros/s (EBC2, origem 0xFE); a ~3 000/s o próprio C3CAN saturava",
                     f"{n(s.get('can_rx_frames'))} quadros recebidos, {n(s.get('can_rx_losses'))} perdas; "
                     f"R tCanRx máx {n(task(R['E5'], 'tCanRx').get('R_max_us'))} µs"])
    if "E6" in R:
        i6 = (sys_("E6").get("isr") or {})
        rows.append(["E6", "lixo + CRC errado + cabeçalho inválido na VCP a cada 2 s",
                     f"parser: {n(i6.get('hil_rx_crc_errors'))} erros de CRC, {n(i6.get('hil_rx_header_errors'))} de "
                     f"cabeçalho, {n(i6.get('hil_rx_frames_ok'))} quadros válidos (ressincroniza)"])
    if "E8" in R:
        s = sys_("E8")
        cmd = s.get("plant", {}).get("ecu_command", {})
        rows.append(["E8", "300 s: split-μ, baixo μ a cada 5 s, +500 quadros/s, B1",
                     f"{n(s.get('can_rx_frames'))} quadros, {n(s.get('can_rx_losses'))} perdas; "
                     f"{n(s.get('control_deadline_misses'))} prazos perdidos; TSC1 atrasados "
                     f"{n(cmd.get('late'))}; B1 {n(s.get('button_accepted'))} aceitos, latência máx "
                     f"{n(s.get('button_latency_max_us'))} µs; CPU {n(s.get('cpu_load_max_pct'))} %"])
    if "E9" in R:
        s = sys_("E9")
        cmd = s.get("plant", {}).get("ecu_command", {})
        rows.append(["E9", "`TEST=overrun`: controle prende a CPU 120 ms a cada 2 s",
                     f"{n(s.get('control_deadline_misses'))} prazos de 5 ms perdidos; planta: "
                     f"{n(cmd.get('late'))} TSC1 atrasados, {n(cmd.get('timeouts'))} timeouts, "
                     f"{n(s.get('plant', {}).get('plant', {}).get('overheat_events'))} superaquecimentos"])
    if "E8_O2" in R:
        s = sys_("E8_O2")
        rows.append(["E8 -O2", "mesma carga, 120 s, `make firmware-O2`",
                     f"CPU {n(s.get('cpu_load_max_pct'))} %; C máx. tTractionCtrl {n(task(R['E8_O2'], 'tTractionCtrl').get('C_max_us'))} µs; "
                     f"U da RTA {n(R['E8_O2']['rta']['u_total'] * 100)} %; {n(s.get('control_deadline_misses'))} prazos perdidos"])
    return rows


def overheat_text(R: dict[str, dict]) -> str:
    e8 = R.get("E8")
    if not e8:
        return ""
    oh = e8.get("overheat", [])
    if not oh:
        return ("**Superaquecimento.** Nenhum superaquecimento do pneu no ensaio de carga.")
    timeouts = sum(1 for o in oh if o["ecu_timeout_before"])
    age = max((o["cmd_age_max_before_ms"] or 0.0) for o in oh)
    return (f"**Superaquecimento do pneu no E8 ({len(oh)} eventos).** Não vêm de prazo perdido: nos 2 s "
            f"anteriores a cada evento a planta não registrou timeout da ECU em {len(oh) - timeouts} de "
            f"{len(oh)} casos, a maior idade do comando foi {n(age)} ms e o controle estava ativo em quase todo "
            "o intervalo. A causa é o cenário: o evento de baixo μ impõe ≥ 32 % de slip às rodas motrizes por "
            "1,8 s, a cada 5 s, independentemente do torque, e o aquecimento da banda é proporcional ao atrito "
            "× velocidade de escorregamento. Acima de ~150 km/h isso supera o resfriamento. É a falha física da "
            "planta sendo exercitada de propósito, e no E9 ela aparece também por perda de prazo.")


def misc_text(R: dict[str, dict]) -> str:
    e8 = R.get("E8")
    if not e8:
        return ""
    s = e8["system"]
    plant = s.get("plant", {})
    hil = plant.get("hil", {})
    errs = s.get("pc_parse_errors", [])
    when = ", ".join(f"{e['t_s']:.2f} s".replace(".", ",") for e in errs[:3]) or "—"
    cmd = plant.get("ecu_command", {})
    return (f"**Erros de CRC e idade do comando.** Os {n(hil.get('crc_errors'))} erro(s) de CRC e "
            f"{n(hil.get('length_errors'))} de comprimento do E8 são do parser do PC, na direção ECU → PC, em "
            f"{when}: a planta abre a VCP com a ECU já transmitindo e o primeiro quadro chega cortado. Todo "
            "ensaio tem um erro desses no início e nenhum depois. A idade do comando no `summary.json` "
            f"(`age_at_end_ms` = {n(cmd.get('age_at_end_ms'))} ms) é instantânea, lida quando o resumo é "
            "gravado, até um passo de 10 ms depois da última leitura do CAN; não é um máximo. O máximo "
            f"amostrado logo após cada leitura é {n(cmd.get('age_max_ms'))} ms, e o maior intervalo entre "
            f"TSC1 foi {n(cmd.get('max_interval_ms'))} ms (< 15 ms).")


REFS = [
    "[1] G. W. Denardin e C. H. Barriquello, *Sistemas Operacionais de Tempo Real e sua Aplicação em "
    "Sistemas Embarcados*. São Paulo: Blucher, 2019.",
    "[2] STMicroelectronics, *RM0440 Reference manual: STM32G4 series advanced Arm®-based 32-bit MCUs*, rev. 8.",
    "[3] R. Barry, *Mastering the FreeRTOS Real Time Kernel — A Hands-On Tutorial Guide*. Real Time "
    "Engineers Ltd., 2016; e *FreeRTOS Reference Manual*, V10.0.0.",
    "[4] SAE International, *J1939-71: Vehicle Application Layer*, 2016.",
    "[5] Robert Bosch GmbH, *Bosch Automotive Handbook*, 10th ed. Wiley, 2018.",
    "[6] N. Audsley, A. Burns, M. Richardson, K. Tindell e A. Wellings, “Applying new scheduling theory "
    "to static priority pre-emptive scheduling,” *Software Engineering Journal*, vol. 8, no. 5, pp. 284–292, 1993.",
    "[7] L. Sha, R. Rajkumar e J. P. Lehoczky, “Priority inheritance protocols: an approach to real-time "
    "synchronization,” *IEEE Trans. Computers*, vol. 39, no. 9, pp. 1175–1185, 1990.",
    "[8] C. L. Liu e J. W. Layland, “Scheduling algorithms for multiprogramming in a hard-real-time "
    "environment,” *J. ACM*, vol. 20, no. 1, pp. 46–61, 1973.",
    "[9] Texas Instruments, *SN65HVD251 CAN Transceiver*, datasheet SLLS545.",
    "[10] STMicroelectronics, *UM2505: STM32G4 Nucleo-64 boards (MB1367)*.",
    "[11] J. Y. Wong, *Theory of Ground Vehicles*, 4th ed. Wiley, 2008.",
    "[12] T. D. Gillespie, *Fundamentals of Vehicle Dynamics*. SAE International, 1992.",
    "[13] J.-J. Chen et al., “Many suspensions, many problems: a review of self-suspending tasks in "
    "real-time systems,” *Real-Time Systems*, vol. 55, pp. 144–207, 2019.",
]

MATRIX = [
    ["RT1 quadro de roda", "req RT1; sd cadeia (ISR → fila)", "can_driver.c: HAL_FDCAN_RxFifo0Callback; traction_ecu.c: CanRxTask", "E8, E5: R tCanRx (0x85), perdas (0x82)", "Atendido"],
    ["RT2 slip e limite", "req RT2; stm tTractionCtrl", "ControlTask, EstimatorTask; traction_control.c: TractionControl_Step", "E2/E8: R (0x85), prazos perdidos (0x83), PB5", "Atendido"],
    ["RT3 TSC1", "req RT3; sd cadeia", "CanTxTask → CanDriver_Send", "E8: intervalo entre TSC1 na planta; E9", "Atendido"],
    ["RT4 B1/bus-off", "req RT4; stm tSafety; sd B1", "BSP_PB_Callback; SafetyTask; CanDriver_ServiceBusOff", "E8 (B1), E7, E4", "Atendido"],
    ["RT5 dado vencido", "req RT5; stm tSafety", "SafetyTask (SENSOR_STALE); ControlTask (data_valid)", "E3: último HRW → TSC1 0 %", "Atendido"],
    ["F1 HRW/EEC1/EBC2", "bdd CanDriver, J1939Codec", "j1939_codec.c: J1939_Decode*; filtros em CanDriver_Init", "tests/test_firmware.c; candump", "Atendido"],
    ["F2 limite por slip", "stm tTractionCtrl", "TractionControl_Step; tmSlipHold", "E2/E8: intervenções ≥ 150 ms", "Atendido"],
    ["F3 TSC1", "sd cadeia", "J1939_EncodeTsc1; CanTxTask", "E8", "Atendido"],
    ["F4 fail-safe", "stm tSafety", "SafetyTask; ControlTask; TractionEcu_Panic", "E3, E4, E8", "Atendido"],
    ["F5 planta própria", "bdd PlantaVeicular", "planta/backend/dynamics.py; PARAMETROS.md", "make plant-test; E8/E9", "Atendido"],
    ["F6 diagnóstico VCP", "ibd (0x82–0x86, 0x89)", "DiagnosticsTask; ecu_diag.c", "ecu.jsonl de todos os ensaios", "Atendido"],
    ["F7 painel e CSV", "—", "planta/web; run_ensaio.py", "plant.csv; vídeo", "Atendido"],
    ["F8 cenários (Could)", "—", "dynamics.py: SCENARIOS, PROFILES", "E8 split-μ", "Atendido"],
    ["F9 SystemView (Could)", "—", "—", "substituído por DWT + osciloscópio", "Não feito"],
    ["R1 tarefas", "bdd FirmwareECU", "traction_ecu.c: TractionEcu_Create (PRIO_*)", "analise/tarefas.md", "Atendido"],
    ["R2 periodicidade", "stm (laços periódicos)", "vTaskDelayUntil nas periódicas; ecu_diag.c: EcuDiag_RecordRelease", "E8: J (0x83); jitter de PB5", "Atendido"],
    ["R3 ISR esporádica", "sd B1; stm tSafety", "BSP_PB_Callback → xTaskNotifyFromISR; EXTI15_10_IRQHandler", "E8/E7: latência (0x82), C da ISR (0x89)", "Atendido"],
    ["R4 sincronização", "sd cadeia, sd B1", "notificações; ecu.events", "relatório §IV", "Atendido"],
    ["R5 filas", "bdd; sd cadeia", "can_rx_queue, anel de RX do HIL, hil_plant/tx_queue; contadores", "E5, E6, E8: perdas = 0", "Atendido"],
    ["R6 mutex/gatekeeper", "sd cadeia", "state_lock/state_unlock; CanTxTask, HilTxTask", "E8: B medido na RTA (0x85/0x86)", "Atendido"],
    ["R7 timer", "stm tTractionCtrl", "tmSlipHold; SlipHoldTimerCallback", "E2/E8: menor intervenção", "Atendido"],
    ["R8 memória", "bdd (heap_4)", "FreeRTOSConfig.h; DiagnosticsTask: uxTaskGetStackHighWaterMark", "E8: HWM e heap (0x82)", "Atendido"],
    ["R9 driver", "bdd CanDriver", "can_driver.h/.c", "can_smoke_test; E4; E5", "Atendido"],
    ["R10 diagnóstico", "ibd (trace)", "ecu_diag.c (DWT, hooks, EcuDiag_IsrExit); app_freertos.c (hooks)", "E8, E8 -O2, osciloscópio", "Atendido"],
    ["R11 RTA", "—", "analise/rta.py, medicoes.py, planilha_oficial.py", "E8: rta_m3.fods, planilha oficial", "Atendido"],
]

FREERTOS = [
    ["configUSE_PREEMPTION / TIME_SLICING", "1 / 0", "prioridades fixas preemptivas; sem fatias entre iguais (todas as prioridades são únicas)"],
    ["configTICK_RATE_HZ", "1000", "resolução de 1 ms para os períodos de 5/10/20 ms"],
    ["configTOTAL_HEAP_SIZE (heap_4)", "16384", "objetos e pilhas criados só na inicialização; heap_4 por coalescer blocos; folga medida no Apêndice B"],
    ["configCHECK_FOR_STACK_OVERFLOW", "2", "padrão de marca no fim da pilha, além do HWM; hook → TractionEcu_Panic"],
    ["configUSE_MALLOC_FAILED_HOOK", "1", "falha de alocação na inicialização vira estado seguro, não ponteiro nulo"],
    ["configUSE_MUTEXES", "1", "state_mutex com herança de prioridade (R6)"],
    ["configUSE_TRACE_FACILITY, GENERATE_RUN_TIME_STATS", "1, 1", "uxTaskGetSystemState e run-time stats com TIM2 a 1 MHz (R10)"],
    ["traceTASK_SWITCHED_IN/OUT", "EcuDiag_*", "C por job sem a preempção por outras tarefas (DWT)"],
    ["configUSE_TICK_HOOK", "1", "instante de cada tick (TIM2) para medir R desde a liberação"],
    ["configTIMER_TASK_PRIORITY / STACK", "2 / 256", "Tmr Svc soft, D = 20 ms (abaixo das tarefas de 10 ms, coerente com DM)"],
    ["configLIBRARY_MAX_SYSCALL_INTERRUPT_PRIORITY", "5", "ISRs que chamam FromISR ficam em 5–7; nada acima delas usa a API"],
]

FEEDBACK = [
    ["tHilRx com T = 10 ms, mas ~3 400 ativações/s", "tHilRx periódica (vTaskDelayUntil 10 ms) esvaziando o anel de RX; T exato na RTA; RTA e folga da tHilTx recalculadas", "traction_ecu.c: HilRxTask; §V"],
    ["escalonador suspenso no B", "run-time stats com vTaskGetInfo (sem suspender); B só com a seção do mutex", "build_runtime_payload; §V"],
    ["E8 sem cangen nem B1 efetivos", "cangen com PGN do EBC2 de origem 0xFE (passa no filtro e chega à tCanRx) e B1 durante o E8 refeito; E5 com rajada no máximo", "§VI; ensaios/README.md"],
    ["5 superaquecimentos, 1 erro de CRC, idade 17,3 × 10,7 ms", "explicados em §VI; executor grava o instante de cada erro de parser e separa age_at_end_ms de age_max_ms", "§VI; medicoes.md"],
    ["osciloscópio, C da ISR e -O2", "C exclusivo de 5 ISRs pelo DWT (0x89); UART do HIL pelos registradores (27 → ~5 µs); Hantek 6074BE em PB10/PB5/PA8 durante um E8 (tools/osc_medir.py), concordando com o DWT; E8 em -O2", "§IV, §VI, §VII"],
    ["rastreabilidade desatualizada", "matriz refeita (Apêndice A e docs/rastreabilidade.md), sem pendências", "Apêndice A"],
    ["commits concentrados", "trabalho do M3 em commits separados por assunto, de 29/11 a 01/12", "git log"],
    ["planilha RTA oficial", "mesmos C, T, D e B lançados e recalculados no LibreOffice", "Apêndice D"],
]


def to_pdf() -> None:
    soffice = shutil.which("soffice")
    if soffice is None:
        print("soffice não encontrado: só o .docx foi gerado")
        return
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([soffice, f"-env:UserInstallation=file://{tmp}/lo", "--headless",
                        "--convert-to", "pdf", "--outdir", tmp, str(OUT_DOCX)],
                       check=True, capture_output=True, timeout=240)
        shutil.copy(Path(tmp) / (OUT_DOCX.stem + ".pdf"), OUT_PDF)


def main() -> None:
    cfg, R = load()
    with tempfile.TemporaryDirectory() as tmp:
        build(cfg, R, Path(tmp))
    to_pdf()
    pages = subprocess.run(["pdfinfo", str(OUT_PDF)], capture_output=True, text=True).stdout
    print(OUT_DOCX.relative_to(ROOT), OUT_PDF.relative_to(ROOT),
          next((l for l in pages.splitlines() if l.startswith("Pages")), ""))


if __name__ == "__main__":
    main()

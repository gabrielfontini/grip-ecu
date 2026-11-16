# Modelo SysML/UML (M1)

Os diagramas são gerados por código (sem ferramenta externa) e ficam em `svg/`:

```bash
python3 modelo/diagramas.py      # só os SVG
make m1                          # SVG + RTA + docs/M1_Modelagem_e_Analise.pdf
```

| Arquivo | Diagrama |
|---|---|
| `svg/01_req.svg` | requisitos RT1–RT5 com «satisfy» (tarefas) e «verify» (ensaios) |
| `svg/02_bdd.svg` | BDD: PC, C3CAN, barramento, transceiver, NUCLEO e módulos do firmware |
| `svg/03_ibd.svg` | IBD: portas, conectores e itemFlows (PGNs J1939, mensagens HIL) |
| `svg/04_stm_tTractionCtrl.svg` | máquina de estados do controle + ciclo da tarefa |
| `svg/05_stm_tSafety.svg` | tSafety com regiões ortogonais (inibição, dados, bus-off) |
| `svg/06_stm_tHilRx.svg` | parser do protocolo HIL |
| `svg/07_sd_cadeia_principal.svg` | sequência HRW → ISR FDCAN1 → … → TSC1 |
| `svg/08_sd_evento_B1.svg` | sequência do evento esporádico B1 |

Fontes: `diagramas.py` (um função por diagrama) e `svglib.py` (primitivas).
Nomes, prioridades e tempos seguem `firmware/traction_ecu/Core/Src/traction_ecu.c`
e `analise/tarefas.md`.

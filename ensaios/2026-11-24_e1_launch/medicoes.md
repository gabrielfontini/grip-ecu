# Medições — 2026-11-24_e1_launch

Firmware `m1-7-g60a05ef` · ligação `can` · cenário `launch` · 60.0 s · otimização -O0 (Makefile)

| Tarefa | Prio | n | C máx [µs] | C médio [µs] | R máx [µs] | J [µs] | seção crítica máx [µs] | pilha usada | CPU média [%] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tCanRx | 10 | 6543 | 29,8 | 19,9 | 58 | 0 | 13,6 | 82/192 pal. (42,7 %) | 0,38 |
| tEstimator | 8 | 12200 | 20,4 | 9,4 | 61 | 51 | 10,0 | 80/192 pal. (41,7 %) | 0,40 |
| tTractionCtrl | 7 | 12200 | 56,3 | 26,5 | 130 | 77 | 0,9 | 95/256 pal. (37,1 %) | 0,72 |
| tCanTx | 6 | 6100 | 33,0 | 14,0 | 163 | 75 | 0,0 | 84/192 pal. (43,8 %) | 0,21 |
| tSafety | 9 | 3050 | 22,2 | 11,4 | 24 | 0 | 9,9 | 51/192 pal. (26,6 %) | 0,10 |
| tDiagnostics | 1 | 304 | 689,0 | 266,1 | 1070 | 157 | 0,0 | 124/256 pal. (48,4 %) | 0,10 |
| tHilRx | 5 | 207006 | 74,5 | 3,8 | 192 | 0 | 0,0 | 121/256 pal. (47,3 %) | 6,72 |
| tHilCtrl | 4 | 6100 | 88,2 | 32,4 | 404 | 183 | 3,3 | 98/192 pal. (51,0 %) | 0,40 |
| tHilTx | 3 | 6403 | 140,5 | 57,1 | 3249 | 0 | 0,0 | 90/192 pal. (46,9 %) | 0,80 |

## Sistema

- CPU total média [%]: **10,4**
- CPU total máx. [%]: **11,1**
- heap livre mínimo [B] (de 16 384): **4448**
- fim a fim ISR → fim do controle, máx [µs]: **3915**
- prazos de 5 ms perdidos (controle): **0**
- maior trecho com scheduler suspenso [µs]: **616,2**
- timeouts do state_mutex: **0**
- perdas na fila CAN RX: **0**
- mensagens HIL descartadas: **0**
- B1: ISR → tSafety, máx [µs]: **0**
- comandos da ECU vistos pela planta: 6011, atrasados > 15 ms: 0, maior intervalo 11,7 ms, timeouts > 100 ms: 0
- quadros ECU→PC descartados pelo parser do PC: CRC 0, comprimento 1

## Malha fechada

3 intervenções; menor duração 190,0 ms (retenção mínima 150 ms); maior idade do comando 7,9 ms (amostrada a 100 Hz logo após a planta ler o CAN).

## RTA com C medido × 1,20 e B medido

| Tarefa | T | D | C | B | S | R analítico | R medido | ok |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| tCanRx | 2500 | 2500 | 36 | 626,2 | 0 | 818 | 58 | sim |
| tSafety | 20000 | 5000 | 27 | 626,2 | 0 | 851 | 24 | sim |
| tEstimator | 5000 | 5000 | 25 | 619,5 | 0 | 876 | 61 | sim |
| tTractionCtrl | 5000 | 5000 | 68 | 619,5 | 0 | 950 | 130 | sim |
| tCanTx | 10000 | 10000 | 40 | 619,5 | 4000 | 5890 | 163 | sim |
| tHilRx | 10000 | 10000 | 90 | 619,5 | 0 | 1108 | 192 | sim |
| tHilCtrl | 10000 | 10000 | 106 | 616,2 | 0 | 1229 | 404 | sim |
| tHilTx | 10000 | 10000 | 169 | 616,2 | 4340 | 6756 | 3249 | sim |
| Tmr Svc | 5000 | 20000 | 20 | 616,2 | 0 | 1448 | — | sim |
| tDiagnostics | 200000 | 200000 | 827 | 0,0 | 0 | 1689 | 1070 | sim |

Utilização (C com margem, ISRs incluídas): 23.2 %

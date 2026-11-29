# Medições — 2026-11-24_e7_b1

Firmware `m1-14-ga5582e4` · ligação `can` · cenário `launch` · 90.0 s · otimização -O0 (Makefile)

| Tarefa | Prio | n | C máx [µs] | C médio [µs] | R máx [µs] | J [µs] | seção crítica máx [µs] | pilha usada | CPU média [%] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tCanRx | 10 | 9843 | 51,2 | 19,9 | 94 | 0 | 14,9 | 92/192 pal. (47,9 %) | 0,41 |
| tEstimator | 8 | 18200 | 38,6 | 9,4 | 102 | 86 | 13,3 | 84/192 pal. (43,8 %) | 0,40 |
| tTractionCtrl | 7 | 18200 | 63,0 | 26,4 | 151 | 90 | 13,0 | 115/256 pal. (44,9 %) | 0,71 |
| tCanTx | 6 | 9100 | 40,0 | 14,2 | 186 | 115 | 0,0 | 106/192 pal. (55,2 %) | 0,20 |
| tSafety | 9 | 4554 | 60,7 | 11,6 | 118 | 0 | 11,7 | 58/192 pal. (30,2 %) | 0,10 |
| tDiagnostics | 1 | 454 | 973,9 | 292,8 | 2186 | 493 | 0,0 | 131/256 pal. (51,2 %) | 0,12 |
| tHilRx | 5 | 312419 | 66,3 | 3,8 | 192 | 0 | 0,0 | 121/256 pal. (47,3 %) | 7,03 |
| tHilCtrl | 4 | 9100 | 132,3 | 34,5 | 536 | 136 | 73,5 | 98/192 pal. (51,0 %) | 0,44 |
| tHilTx | 3 | 9553 | 313,5 | 64,5 | 3751 | 0 | 0,0 | 90/192 pal. (46,9 %) | 0,97 |

## Sistema

- CPU total média [%]: **10,9**
- CPU total máx. [%]: **12,7**
- heap livre mínimo [B] (de 16 384): **4448**
- fim a fim ISR → fim do controle, máx [µs]: **5011**
- prazos de 5 ms perdidos (controle): **0**
- maior trecho com scheduler suspenso [µs]: **825,4**
- timeouts do state_mutex: **0**
- perdas na fila CAN RX: **0**
- mensagens HIL descartadas: **0**
- B1: ISR → tSafety, máx [µs]: **19**
- comandos da ECU vistos pela planta: 9006, atrasados > 15 ms: 0, maior intervalo 14,0 ms, timeouts > 100 ms: 0
- quadros ECU→PC descartados pelo parser do PC: CRC 1, comprimento 0

## Malha fechada

8 intervenções; menor duração 180,0 ms (retenção mínima 150 ms); maior idade do comando 12,9 ms (amostrada a 100 Hz logo após a planta ler o CAN).

## RTA com C medido × 1,20 e B medido

| Tarefa | T | D | C | B | S | R analítico | R medido | ok |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| tCanRx | 2500 | 2500 | 62 | 898,9 | 0 | 1170 | 94 | sim |
| tSafety | 20000 | 5000 | 73 | 898,9 | 0 | 1255 | 118 | sim |
| tEstimator | 5000 | 5000 | 47 | 898,9 | 0 | 1314 | 102 | sim |
| tTractionCtrl | 5000 | 5000 | 76 | 898,9 | 0 | 1402 | 151 | sim |
| tCanTx | 10000 | 10000 | 48 | 898,9 | 4000 | 6444 | 186 | sim |
| tHilRx | 10000 | 10000 | 80 | 898,9 | 0 | 1548 | 192 | sim |
| tHilCtrl | 10000 | 10000 | 159 | 825,4 | 0 | 1645 | 536 | sim |
| tHilTx | 10000 | 10000 | 377 | 825,4 | 4340 | 7615 | 3751 | sim |
| Tmr Svc | 5000 | 20000 | 20 | 825,4 | 0 | 2113 | — | sim |
| tDiagnostics | 200000 | 200000 | 1169 | 0,0 | 0 | 2597 | 2186 | sim |

Utilização (C com margem, ISRs incluídas): 27.8 %

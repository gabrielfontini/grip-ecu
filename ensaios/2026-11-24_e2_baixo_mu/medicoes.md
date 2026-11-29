# Medições — 2026-11-24_e2_baixo_mu

Firmware `m1-7-g60a05ef-dirty` · ligação `can` · cenário `wet_exit` · 60.0 s · otimização -O0 (Makefile)

| Tarefa | Prio | n | C máx [µs] | C médio [µs] | R máx [µs] | J [µs] | seção crítica máx [µs] | pilha usada | CPU média [%] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tCanRx | 10 | 6543 | 31,0 | 19,2 | 62 | 0 | 14,5 | 82/192 pal. (42,7 %) | 0,39 |
| tEstimator | 8 | 12200 | 15,1 | 9,4 | 49 | 42 | 6,5 | 70/192 pal. (36,5 %) | 0,40 |
| tTractionCtrl | 7 | 12200 | 47,2 | 34,4 | 100 | 42 | 0,9 | 95/256 pal. (37,1 %) | 0,91 |
| tCanTx | 6 | 6100 | 23,7 | 14,4 | 126 | 36 | 0,0 | 84/192 pal. (43,8 %) | 0,20 |
| tSafety | 9 | 3050 | 12,6 | 11,2 | 14 | 0 | 1,1 | 51/192 pal. (26,6 %) | 0,10 |
| tDiagnostics | 1 | 304 | 887,0 | 270,1 | 1390 | 42 | 0,0 | 131/256 pal. (51,2 %) | 0,10 |
| tHilRx | 5 | 209052 | 71,7 | 3,8 | 109 | 0 | 0,0 | 121/256 pal. (47,3 %) | 7,00 |
| tHilCtrl | 4 | 6100 | 32,4 | 32,0 | 171 | 47 | 0,8 | 94/192 pal. (49,0 %) | 0,40 |
| tHilTx | 3 | 6403 | 313,9 | 61,4 | 3749 | 0 | 0,0 | 90/192 pal. (46,9 %) | 0,91 |

## Sistema

- CPU total média [%]: **11,2**
- CPU total máx. [%]: **11,8**
- heap livre mínimo [B] (de 16 384): **4448**
- fim a fim ISR → fim do controle, máx [µs]: **4412**
- prazos de 5 ms perdidos (controle): **0**
- maior trecho com scheduler suspenso [µs]: **736,1**
- timeouts do state_mutex: **0**
- perdas na fila CAN RX: **0**
- mensagens HIL descartadas: **0**
- B1: ISR → tSafety, máx [µs]: **0**
- comandos da ECU vistos pela planta: 6011, atrasados > 15 ms: 0, maior intervalo 12,9 ms, timeouts > 100 ms: 0
- quadros ECU→PC descartados pelo parser do PC: CRC 1, comprimento 0

## Malha fechada

16 intervenções; menor duração 420,0 ms (retenção mínima 150 ms); maior idade do comando 10,9 ms (amostrada a 100 Hz logo após a planta ler o CAN).

## RTA com C medido × 1,20 e B medido

| Tarefa | T | D | C | B | S | R analítico | R medido | ok |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| tCanRx | 2500 | 2500 | 38 | 742,6 | 0 | 955 | 62 | sim |
| tSafety | 20000 | 5000 | 16 | 742,6 | 0 | 977 | 14 | sim |
| tEstimator | 5000 | 5000 | 19 | 737,0 | 0 | 990 | 49 | sim |
| tTractionCtrl | 5000 | 5000 | 57 | 736,9 | 0 | 1064 | 100 | sim |
| tCanTx | 10000 | 10000 | 29 | 736,9 | 4000 | 5969 | 126 | sim |
| tHilRx | 10000 | 10000 | 87 | 736,9 | 0 | 1198 | 109 | sim |
| tHilCtrl | 10000 | 10000 | 39 | 736,1 | 0 | 1242 | 171 | sim |
| tHilTx | 10000 | 10000 | 377 | 736,1 | 4340 | 6983 | 3749 | sim |
| Tmr Svc | 5000 | 20000 | 20 | 736,1 | 0 | 1705 | — | sim |
| tDiagnostics | 200000 | 200000 | 1065 | 0,0 | 0 | 2093 | 1390 | sim |

Utilização (C com margem, ISRs incluídas): 24.3 %

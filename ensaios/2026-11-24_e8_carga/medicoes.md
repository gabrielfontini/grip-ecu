# Medições — 2026-11-24_e8_carga

Firmware `m1-10-g1d87e38` · ligação `can` · cenário `split_mu` · 300.0 s · otimização -O0 (Makefile)

| Tarefa | Prio | n | C máx [µs] | C médio [µs] | R máx [µs] | J [µs] | seção crítica máx [µs] | pilha usada | CPU média [%] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tCanRx | 10 | 32945 | 49,1 | 20,3 | 550 | 0 | 20,3 | 92/192 pal. (47,9 %) | 0,41 |
| tEstimator | 8 | 60200 | 59,5 | 9,7 | 158 | 148 | 67,4 | 84/192 pal. (43,8 %) | 0,41 |
| tTractionCtrl | 7 | 60200 | 99,9 | 36,7 | 230 | 153 | 65,1 | 115/256 pal. (44,9 %) | 0,96 |
| tCanTx | 6 | 30100 | 65,3 | 15,1 | 272 | 154 | 0,0 | 106/192 pal. (55,2 %) | 0,21 |
| tSafety | 9 | 15050 | 60,7 | 11,6 | 121 | 0 | 67,0 | 58/192 pal. (30,2 %) | 0,10 |
| tDiagnostics | 1 | 1504 | 998,9 | 272,2 | 2257 | 744 | 0,0 | 131/256 pal. (51,2 %) | 0,11 |
| tHilRx | 5 | 1025904 | 67,4 | 3,9 | 292 | 0 | 0,0 | 121/256 pal. (47,3 %) | 6,96 |
| tHilCtrl | 4 | 30100 | 134,2 | 38,6 | 603 | 246 | 102,6 | 98/192 pal. (51,0 %) | 0,50 |
| tHilTx | 3 | 31603 | 360,9 | 65,5 | 3876 | 0 | 0,0 | 90/192 pal. (46,9 %) | 0,93 |

## Sistema

- CPU total média [%]: **11,4**
- CPU total máx. [%]: **13,8**
- heap livre mínimo [B] (de 16 384): **4448**
- fim a fim ISR → fim do controle, máx [µs]: **5009**
- prazos de 5 ms perdidos (controle): **0**
- maior trecho com scheduler suspenso [µs]: **928,4**
- timeouts do state_mutex: **0**
- perdas na fila CAN RX: **0**
- mensagens HIL descartadas: **0**
- B1: ISR → tSafety, máx [µs]: **0**
- comandos da ECU vistos pela planta: 30001, atrasados > 15 ms: 0, maior intervalo 13,2 ms, timeouts > 100 ms: 0
- quadros ECU→PC descartados pelo parser do PC: CRC 1, comprimento 0

## Malha fechada

77 intervenções; menor duração 180,0 ms (retenção mínima 150 ms); maior idade do comando 10,7 ms (amostrada a 100 Hz logo após a planta ler o CAN).

## Superaquecimentos do pneu (2 s antes de cada um)

| t [s] | v [km/h] | pneu [°C] | timeout da ECU antes | maior idade do comando [ms] | baixo μ antes | TC ativo [%] | slip máx [%] |
|---:|---:|---:|---|---:|---|---:|---:|
| 45,43 | 203,1 | 140,1 | não | 6,1 | sim | 98,5 | 59,4 |
| 73,94 | 153,4 | 140,0 | não | 7,9 | não | 98,5 | 36,7 |
| 158,78 | 156,3 | 140,0 | não | 4,3 | sim | 98,5 | 35,8 |
| 243,90 | 164,1 | 140,1 | não | 0,6 | não | 99,0 | 33,0 |
| 297,42 | 183,1 | 140,1 | não | 8,4 | sim | 98,5 | 35,4 |

## RTA com C medido × 1,20 e B medido

| Tarefa | T | D | C | B | S | R analítico | R medido | ok |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| tCanRx | 2500 | 2500 | 59 | 1031,0 | 0 | 1323 | 550 | sim |
| tSafety | 20000 | 5000 | 73 | 1031,0 | 0 | 1408 | 121 | sim |
| tEstimator | 5000 | 5000 | 72 | 1031,0 | 0 | 1492 | 158 | sim |
| tTractionCtrl | 5000 | 5000 | 120 | 1031,0 | 0 | 1630 | 230 | sim |
| tCanTx | 10000 | 10000 | 79 | 1031,0 | 4000 | 6784 | 272 | sim |
| tHilRx | 10000 | 10000 | 81 | 1031,0 | 0 | 1814 | 292 | sim |
| tHilCtrl | 10000 | 10000 | 162 | 928,4 | 0 | 1885 | 603 | sim |
| tHilTx | 10000 | 10000 | 434 | 928,4 | 4340 | 8026 | 3876 | sim |
| Tmr Svc | 5000 | 20000 | 20 | 928,4 | 0 | 2416 | — | sim |
| tDiagnostics | 200000 | 200000 | 1199 | 0,0 | 0 | 2812 | 2257 | sim |

Utilização (C com margem, ISRs incluídas): 30.0 %

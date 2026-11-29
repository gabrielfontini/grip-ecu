# Medições — 2026-11-29_e8_carga_O2

Firmware `m2-22-g7e0306c-dirty` · ligação `can` · cenário `split_mu` · 120.0 s · otimização -O2 (make OPT=-O2)

| Tarefa | Prio | n | C máx [µs] | C médio [µs] | R máx [µs] | J [µs] | seção crítica máx [µs] | pilha usada | CPU média [%] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tCanRx | 10 | 64760 | 19,1 | 3,4 | 39 | 0 | 3,0 | 92/192 pal. (47,9 %) | 0,75 |
| tEstimator | 8 | 24200 | 23,7 | 4,9 | 61 | 41 | 30,4 | 86/192 pal. (44,8 %) | 0,20 |
| tTractionCtrl | 7 | 24200 | 40,9 | 20,2 | 93 | 50 | 30,4 | 117/256 pal. (45,7 %) | 0,50 |
| tCanTx | 6 | 12100 | 21,3 | 6,0 | 96 | 50 | 0,0 | 98/192 pal. (51,0 %) | 0,10 |
| tSafety | 9 | 6050 | 17,8 | 6,0 | 34 | 0 | 27,2 | 58/192 pal. (30,2 %) | 0,00 |
| tDiagnostics | 1 | 604 | 227,9 | 69,0 | 428 | 64 | 0,0 | 120/256 pal. (46,9 %) | 0,00 |
| tHilRx | 5 | 12100 | 54,6 | 41,2 | 145 | 50 | 0,0 | 120/256 pal. (46,9 %) | 0,40 |
| tHilCtrl | 4 | 12100 | 31,0 | 19,0 | 171 | 51 | 27,5 | 98/192 pal. (51,0 %) | 0,20 |
| tHilTx | 3 | 12703 | 61,5 | 24,3 | 3204 | 0 | 0,0 | 84/192 pal. (43,8 %) | 0,40 |

## Sistema

- CPU total média [%]: **3,2**
- CPU total máx. [%]: **3,5**
- heap livre mínimo [B] (de 16 384): **5000**
- fim a fim ISR → fim do controle, máx [µs]: **5052**
- prazos de 5 ms perdidos (controle): **0**
- maior trecho com scheduler suspenso [µs]: **0,0**
- timeouts do state_mutex: **0**
- perdas na fila CAN RX: **0**
- mensagens HIL descartadas: **0**
- B1: ISR → tSafety, máx [µs]: **0**

## ISRs (DWT, mensagem 0x89)

| ISR | n | C máx [µs] |
|---|---:|---:|
| FDCAN1_IT0 | 78206 | 9,7 |
| FDCAN1_IT1 | 0 | 0,0 |
| EXTI15_10 (B1) | 0 | 0,0 |
| LPUART1 | 820292 | 3,4 |
| TIM6 | 121200 | 2,7 |

- tHilRx: até 36 B por ativação; parser da ECU com 11965 quadros válidos, 0 erros de CRC e 0 de cabeçalho
- comandos da ECU vistos pela planta: 12008, atrasados > 15 ms: 0, maior intervalo 13,7 ms, timeouts > 100 ms: 0
- quadros ECU→PC descartados pelo parser do PC: CRC 1, comprimento 0 (em 0.03 s)

## Malha fechada

31 intervenções; menor duração 180,0 ms (retenção mínima 150 ms); maior idade do comando 6,9 ms (amostrada a 100 Hz logo após a planta ler o CAN).

## Superaquecimentos do pneu (2 s antes de cada um)

| t [s] | v [km/h] | pneu [°C] | timeout da ECU antes | maior idade do comando [ms] | baixo μ antes | TC ativo [%] | slip máx [%] |
|---:|---:|---:|---|---:|---|---:|---:|
| 45,44 | 203,6 | 140,1 | não | 2,5 | sim | 99,0 | 60,9 |
| 73,92 | 153,5 | 140,0 | não | 5,6 | não | 98,5 | 36,5 |

## RTA com C medido × 1,20 e B medido

| Tarefa | T | D | C | B | S | R analítico | R medido | ok |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| tCanRx | 2500 | 2500 | 23 | 30,4 | 0 | 581 | 39 | sim |
| tSafety | 20000 | 5000 | 22 | 30,4 | 0 | 603 | 34 | sim |
| tEstimator | 5000 | 5000 | 29 | 30,4 | 0 | 636 | 61 | sim |
| tTractionCtrl | 5000 | 5000 | 50 | 27,5 | 0 | 687 | 93 | sim |
| tCanTx | 10000 | 10000 | 26 | 27,5 | 4000 | 5352 | 96 | sim |
| tHilRx | 10000 | 10000 | 66 | 27,5 | 0 | 791 | 145 | sim |
| tHilCtrl | 10000 | 10000 | 38 | 0,0 | 0 | 802 | 171 | sim |
| tHilTx | 10000 | 10000 | 74 | 0,0 | 4340 | 5892 | 3204 | sim |
| Tmr Svc | 5000 | 20000 | 20 | 0,0 | 0 | 904 | — | sim |
| tDiagnostics | 200000 | 200000 | 274 | 0,0 | 0 | 1214 | 428 | sim |

Utilização (C com margem, ISRs incluídas): 17.4 %

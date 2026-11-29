# Medições — 2026-11-29_e8_carga

Firmware `m2-21-g2815c19-dirty` · ligação `can` · cenário `split_mu` · 300.0 s · otimização -O0 (Makefile)

| Tarefa | Prio | n | C máx [µs] | C médio [µs] | R máx [µs] | J [µs] | seção crítica máx [µs] | pilha usada | CPU média [%] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tCanRx | 10 | 160175 | 36,1 | 7,0 | 71 | 0 | 10,6 | 92/192 pal. (47,9 %) | 1,38 |
| tEstimator | 8 | 60200 | 39,7 | 9,7 | 107 | 67 | 54,5 | 86/192 pal. (44,8 %) | 0,40 |
| tTractionCtrl | 7 | 60200 | 69,5 | 35,4 | 161 | 93 | 54,3 | 115/256 pal. (44,9 %) | 0,93 |
| tCanTx | 6 | 30100 | 49,2 | 14,8 | 199 | 89 | 0,0 | 106/192 pal. (55,2 %) | 0,21 |
| tSafety | 9 | 15054 | 39,3 | 11,6 | 98 | 0 | 52,2 | 58/192 pal. (30,2 %) | 0,10 |
| tDiagnostics | 1 | 1504 | 543,4 | 133,8 | 971 | 124 | 0,0 | 129/256 pal. (50,4 %) | 0,00 |
| tHilRx | 5 | 30100 | 164,3 | 84,1 | 316 | 99 | 0,0 | 120/256 pal. (46,9 %) | 0,91 |
| tHilCtrl | 4 | 30100 | 65,4 | 36,0 | 427 | 177 | 56,5 | 98/192 pal. (51,0 %) | 0,45 |
| tHilTx | 3 | 31603 | 151,2 | 57,6 | 3315 | 0 | 0,0 | 90/192 pal. (46,9 %) | 0,80 |

## Sistema

- CPU total média [%]: **6,0**
- CPU total máx. [%]: **6,8**
- heap livre mínimo [B] (de 16 384): **5000**
- fim a fim ISR → fim do controle, máx [µs]: **5066**
- prazos de 5 ms perdidos (controle): **0**
- maior trecho com scheduler suspenso [µs]: **0,0**
- timeouts do state_mutex: **0**
- perdas na fila CAN RX: **0**
- mensagens HIL descartadas: **0**
- B1: ISR → tSafety, máx [µs]: **40**

## ISRs (DWT, mensagem 0x89)

| ISR | n | C máx [µs] |
|---|---:|---:|
| FDCAN1_IT0 | 193421 | 17,0 |
| FDCAN1_IT1 | 0 | 0,0 |
| EXTI15_10 (B1) | 10 | 6,0 |
| LPUART1 | 2042448 | 5,7 |
| TIM6 | 301201 | 4,7 |

- tHilRx: até 62 B por ativação; parser da ECU com 29965 quadros válidos, 0 erros de CRC e 0 de cabeçalho
- comandos da ECU vistos pela planta: 30002, atrasados > 15 ms: 0, maior intervalo 14,6 ms, timeouts > 100 ms: 0
- quadros ECU→PC descartados pelo parser do PC: CRC 1, comprimento 0 (em 0.03 s)

## Malha fechada

64 intervenções; menor duração 200,0 ms (retenção mínima 150 ms); maior idade do comando 12,6 ms (amostrada a 100 Hz logo após a planta ler o CAN).

## Superaquecimentos do pneu (2 s antes de cada um)

| t [s] | v [km/h] | pneu [°C] | timeout da ECU antes | maior idade do comando [ms] | baixo μ antes | TC ativo [%] | slip máx [%] |
|---:|---:|---:|---|---:|---|---:|---:|
| 116,87 | 171,3 | 140,2 | não | 9,1 | sim | 100,0 | 34,6 |
| 142,32 | 158,4 | 140,1 | não | 8,0 | sim | 98,5 | 34,6 |
| 174,70 | 163,1 | 140,0 | não | 6,5 | não | 100,0 | 29,7 |
| 259,05 | 157,9 | 140,1 | não | 2,6 | não | 99,0 | 34,9 |

## RTA com C medido × 1,20 e B medido

| Tarefa | T | D | C | B | S | R analítico | R medido | ok |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| tCanRx | 2500 | 2500 | 44 | 56,5 | 0 | 1113 | 71 | sim |
| tSafety | 20000 | 5000 | 48 | 56,5 | 0 | 1168 | 98 | sim |
| tEstimator | 5000 | 5000 | 48 | 56,5 | 0 | 1230 | 107 | sim |
| tTractionCtrl | 5000 | 5000 | 84 | 56,5 | 0 | 1327 | 161 | sim |
| tCanTx | 10000 | 10000 | 60 | 56,5 | 4000 | 6545 | 199 | sim |
| tHilRx | 10000 | 10000 | 198 | 56,5 | 0 | 1634 | 316 | sim |
| tHilCtrl | 10000 | 10000 | 79 | 0,0 | 0 | 1663 | 427 | sim |
| tHilTx | 10000 | 10000 | 182 | 0,0 | 4340 | 7587 | 3315 | sim |
| Tmr Svc | 5000 | 20000 | 20 | 0,0 | 0 | 1900 | — | sim |
| tDiagnostics | 200000 | 200000 | 653 | 0,0 | 0 | 2765 | 971 | sim |

Utilização (C com margem, ISRs incluídas): 31.0 %

# Medições — 2026-11-29_e5_rajada_can

Firmware `m2-22-g7e0306c-dirty` · ligação `can` · cenário `wet_exit` · 60.0 s · otimização -O0 (Makefile)

| Tarefa | Prio | n | C máx [µs] | C médio [µs] | R máx [µs] | J [µs] | seção crítica máx [µs] | pilha usada | CPU média [%] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tCanRx | 10 | 47142 | 33,4 | 6,3 | 71 | 0 | 9,1 | 92/192 pal. (47,9 %) | 1,99 |
| tEstimator | 8 | 12200 | 29,8 | 9,7 | 90 | 78 | 47,0 | 86/192 pal. (44,8 %) | 0,40 |
| tTractionCtrl | 7 | 12200 | 66,3 | 35,3 | 147 | 80 | 49,3 | 115/256 pal. (44,9 %) | 0,92 |
| tCanTx | 6 | 6100 | 43,6 | 14,8 | 184 | 81 | 0,0 | 106/192 pal. (55,2 %) | 0,20 |
| tSafety | 9 | 3050 | 33,7 | 11,5 | 64 | 0 | 46,4 | 56/192 pal. (29,2 %) | 0,10 |
| tDiagnostics | 1 | 304 | 543,3 | 137,7 | 919 | 122 | 0,0 | 120/256 pal. (46,9 %) | 0,00 |
| tHilRx | 5 | 6100 | 121,2 | 83,0 | 296 | 95 | 0,0 | 120/256 pal. (46,9 %) | 0,91 |
| tHilCtrl | 4 | 6100 | 70,1 | 34,7 | 360 | 104 | 53,6 | 98/192 pal. (51,0 %) | 0,42 |
| tHilTx | 3 | 6403 | 151,2 | 58,4 | 3333 | 0 | 0,0 | 90/192 pal. (46,9 %) | 0,81 |

## Sistema

- CPU total média [%]: **6,6**
- CPU total máx. [%]: **7,7**
- heap livre mínimo [B] (de 16 384): **5000**
- fim a fim ISR → fim do controle, máx [µs]: **5033**
- prazos de 5 ms perdidos (controle): **0**
- maior trecho com scheduler suspenso [µs]: **0,0**
- timeouts do state_mutex: **0**
- perdas na fila CAN RX: **0**
- mensagens HIL descartadas: **0**
- B1: ISR → tSafety, máx [µs]: **0**

## ISRs (DWT, mensagem 0x89)

| ISR | n | C máx [µs] |
|---|---:|---:|
| FDCAN1_IT0 | 54077 | 17,0 |
| FDCAN1_IT1 | 0 | 0,0 |
| EXTI15_10 (B1) | 0 | 0,0 |
| LPUART1 | 408486 | 5,6 |
| TIM6 | 61201 | 4,6 |

- tHilRx: até 44 B por ativação; parser da ECU com 5967 quadros válidos, 0 erros de CRC e 0 de cabeçalho
- comandos da ECU vistos pela planta: 6010, atrasados > 15 ms: 0, maior intervalo 11,8 ms, timeouts > 100 ms: 0
- quadros ECU→PC descartados pelo parser do PC: CRC 0, comprimento 0

## Malha fechada

17 intervenções; menor duração 420,0 ms (retenção mínima 150 ms); maior idade do comando 10,5 ms (amostrada a 100 Hz logo após a planta ler o CAN).

## RTA com C medido × 1,20 e B medido

| Tarefa | T | D | C | B | S | R analítico | R medido | ok |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| tCanRx | 2500 | 2500 | 41 | 53,6 | 0 | 1026 | 71 | sim |
| tSafety | 20000 | 5000 | 41 | 53,6 | 0 | 1074 | 64 | sim |
| tEstimator | 5000 | 5000 | 36 | 53,6 | 0 | 1117 | 90 | sim |
| tTractionCtrl | 5000 | 5000 | 80 | 53,6 | 0 | 1210 | 147 | sim |
| tCanTx | 10000 | 10000 | 53 | 53,6 | 4000 | 6387 | 184 | sim |
| tHilRx | 10000 | 10000 | 146 | 53,6 | 0 | 1450 | 296 | sim |
| tHilCtrl | 10000 | 10000 | 85 | 0,0 | 0 | 1488 | 360 | sim |
| tHilTx | 10000 | 10000 | 182 | 0,0 | 4340 | 7285 | 3333 | sim |
| Tmr Svc | 5000 | 20000 | 20 | 0,0 | 0 | 1724 | — | sim |
| tDiagnostics | 200000 | 200000 | 652 | 0,0 | 0 | 2584 | 919 | sim |

Utilização (C com margem, ISRs incluídas): 29.6 %

# Medições — 2026-11-29_e1_launch

Firmware `m2-22-g7e0306c` · ligação `can` · cenário `launch` · 60.0 s · otimização -O0 (Makefile)

| Tarefa | Prio | n | C máx [µs] | C médio [µs] | R máx [µs] | J [µs] | seção crítica máx [µs] | pilha usada | CPU média [%] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tCanRx | 10 | 6543 | 24,8 | 15,8 | 47 | 0 | 6,9 | 92/192 pal. (47,9 %) | 0,32 |
| tEstimator | 8 | 12200 | 12,9 | 9,6 | 50 | 31 | 3,9 | 84/192 pal. (43,8 %) | 0,40 |
| tTractionCtrl | 7 | 12200 | 41,3 | 26,5 | 90 | 30 | 0,9 | 115/256 pal. (44,9 %) | 0,72 |
| tCanTx | 6 | 6100 | 23,8 | 13,9 | 127 | 36 | 0,0 | 106/192 pal. (55,2 %) | 0,20 |
| tSafety | 9 | 3050 | 12,8 | 11,3 | 15 | 0 | 1,1 | 56/192 pal. (29,2 %) | 0,10 |
| tDiagnostics | 1 | 304 | 543,4 | 136,0 | 835 | 122 | 0,0 | 129/256 pal. (50,4 %) | 0,00 |
| tHilRx | 5 | 6100 | 86,9 | 80,6 | 226 | 47 | 0,0 | 120/256 pal. (46,9 %) | 0,87 |
| tHilCtrl | 4 | 6100 | 37,1 | 35,7 | 271 | 102 | 0,9 | 98/192 pal. (51,0 %) | 0,40 |
| tHilTx | 3 | 6403 | 129,7 | 56,8 | 3257 | 0 | 0,0 | 90/192 pal. (46,9 %) | 0,80 |

## Sistema

- CPU total média [%]: **4,4**
- CPU total máx. [%]: **4,7**
- heap livre mínimo [B] (de 16 384): **5000**
- fim a fim ISR → fim do controle, máx [µs]: **4656**
- prazos de 5 ms perdidos (controle): **0**
- maior trecho com scheduler suspenso [µs]: **0,0**
- timeouts do state_mutex: **0**
- perdas na fila CAN RX: **0**
- mensagens HIL descartadas: **0**
- B1: ISR → tSafety, máx [µs]: **0**

## ISRs (DWT, mensagem 0x89)

| ISR | n | C máx [µs] |
|---|---:|---:|
| FDCAN1_IT0 | 13295 | 17,0 |
| FDCAN1_IT1 | 0 | 0,0 |
| EXTI15_10 (B1) | 0 | 0,0 |
| LPUART1 | 410606 | 5,3 |
| TIM6 | 61201 | 4,6 |

- tHilRx: até 36 B por ativação; parser da ECU com 5967 quadros válidos, 0 erros de CRC e 0 de cabeçalho
- comandos da ECU vistos pela planta: 6010, atrasados > 15 ms: 0, maior intervalo 14,1 ms, timeouts > 100 ms: 0
- quadros ECU→PC descartados pelo parser do PC: CRC 1, comprimento 0 (em 0.03 s)

## Malha fechada

3 intervenções; menor duração 180,0 ms (retenção mínima 150 ms); maior idade do comando 11,8 ms (amostrada a 100 Hz logo após a planta ler o CAN).

## RTA com C medido × 1,20 e B medido

| Tarefa | T | D | C | B | S | R analítico | R medido | ok |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| tCanRx | 2500 | 2500 | 30 | 3,9 | 0 | 890 | 47 | sim |
| tSafety | 20000 | 5000 | 16 | 3,9 | 0 | 906 | 15 | sim |
| tEstimator | 5000 | 5000 | 16 | 0,9 | 0 | 926 | 50 | sim |
| tTractionCtrl | 5000 | 5000 | 50 | 0,9 | 0 | 982 | 90 | sim |
| tCanTx | 10000 | 10000 | 29 | 0,9 | 4000 | 5982 | 127 | sim |
| tHilRx | 10000 | 10000 | 105 | 0,9 | 0 | 1152 | 226 | sim |
| tHilCtrl | 10000 | 10000 | 45 | 0,0 | 0 | 1202 | 271 | sim |
| tHilTx | 10000 | 10000 | 156 | 0,0 | 4340 | 6788 | 3257 | sim |
| Tmr Svc | 5000 | 20000 | 20 | 0,0 | 0 | 1410 | — | sim |
| tDiagnostics | 200000 | 200000 | 653 | 0,0 | 0 | 2188 | 835 | sim |

Utilização (C com margem, ISRs incluídas): 25.7 %

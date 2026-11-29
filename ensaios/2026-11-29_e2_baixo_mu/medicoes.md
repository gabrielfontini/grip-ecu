# Medições — 2026-11-29_e2_baixo_mu

Firmware `m2-22-g7e0306c-dirty` · ligação `can` · cenário `wet_exit` · 60.0 s · otimização -O0 (Makefile)

| Tarefa | Prio | n | C máx [µs] | C médio [µs] | R máx [µs] | J [µs] | seção crítica máx [µs] | pilha usada | CPU média [%] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tCanRx | 10 | 6543 | 33,3 | 15,7 | 67 | 0 | 6,8 | 92/192 pal. (47,9 %) | 0,34 |
| tEstimator | 8 | 12200 | 39,7 | 9,7 | 106 | 57 | 53,3 | 86/192 pal. (44,8 %) | 0,40 |
| tTractionCtrl | 7 | 12200 | 68,7 | 35,4 | 160 | 84 | 53,0 | 115/256 pal. (44,9 %) | 0,92 |
| tCanTx | 6 | 6100 | 23,8 | 14,5 | 127 | 36 | 0,0 | 84/192 pal. (43,8 %) | 0,20 |
| tSafety | 9 | 3050 | 12,8 | 11,3 | 15 | 0 | 1,1 | 51/192 pal. (26,6 %) | 0,10 |
| tDiagnostics | 1 | 304 | 543,3 | 136,5 | 855 | 122 | 0,0 | 120/256 pal. (46,9 %) | 0,00 |
| tHilRx | 5 | 6100 | 87,2 | 80,8 | 226 | 47 | 0,0 | 108/256 pal. (42,2 %) | 0,89 |
| tHilCtrl | 4 | 6100 | 37,1 | 34,3 | 272 | 105 | 0,9 | 94/192 pal. (49,0 %) | 0,40 |
| tHilTx | 3 | 6403 | 124,4 | 56,6 | 3251 | 0 | 0,0 | 84/192 pal. (43,8 %) | 0,80 |

## Sistema

- CPU total média [%]: **4,9**
- CPU total máx. [%]: **5,2**
- heap livre mínimo [B] (de 16 384): **5000**
- fim a fim ISR → fim do controle, máx [µs]: **4644**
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
| LPUART1 | 411179 | 4,5 |
| TIM6 | 61201 | 4,7 |

- tHilRx: até 36 B por ativação; parser da ECU com 5967 quadros válidos, 0 erros de CRC e 0 de cabeçalho
- comandos da ECU vistos pela planta: 6011, atrasados > 15 ms: 1, maior intervalo 16,5 ms, timeouts > 100 ms: 0
- quadros ECU→PC descartados pelo parser do PC: CRC 0, comprimento 0

## Malha fechada

16 intervenções; menor duração 420,0 ms (retenção mínima 150 ms); maior idade do comando 13,6 ms (amostrada a 100 Hz logo após a planta ler o CAN).

## RTA com C medido × 1,20 e B medido

| Tarefa | T | D | C | B | S | R analítico | R medido | ok |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| tCanRx | 2500 | 2500 | 40 | 53,3 | 0 | 820 | 67 | sim |
| tSafety | 20000 | 5000 | 16 | 53,3 | 0 | 842 | 15 | sim |
| tEstimator | 5000 | 5000 | 48 | 53,0 | 0 | 895 | 106 | sim |
| tTractionCtrl | 5000 | 5000 | 83 | 0,9 | 0 | 931 | 160 | sim |
| tCanTx | 10000 | 10000 | 29 | 0,9 | 4000 | 5896 | 127 | sim |
| tHilRx | 10000 | 10000 | 105 | 0,9 | 0 | 1096 | 226 | sim |
| tHilCtrl | 10000 | 10000 | 45 | 0,0 | 0 | 1146 | 272 | sim |
| tHilTx | 10000 | 10000 | 150 | 0,0 | 4340 | 6671 | 3251 | sim |
| Tmr Svc | 5000 | 20000 | 20 | 0,0 | 0 | 1337 | — | sim |
| tDiagnostics | 200000 | 200000 | 652 | 0,0 | 0 | 2096 | 855 | sim |

Utilização (C com margem, ISRs incluídas): 24.8 %

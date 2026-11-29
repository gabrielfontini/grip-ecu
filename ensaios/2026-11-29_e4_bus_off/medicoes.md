# Medições — 2026-11-29_e4_bus_off

Firmware `m2-21-g2815c19-dirty` · ligação `can` · cenário `launch` · 60.0 s · otimização -O0 (Makefile)

| Tarefa | Prio | n | C máx [µs] | C médio [µs] | R máx [µs] | J [µs] | seção crítica máx [µs] | pilha usada | CPU média [%] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tCanRx | 10 | 6512 | 33,2 | 15,8 | 67 | 0 | 7,2 | 92/192 pal. (47,9 %) | 0,36 |
| tEstimator | 8 | 12200 | 42,4 | 9,6 | 106 | 57 | 3,9 | 84/192 pal. (43,8 %) | 0,40 |
| tTractionCtrl | 7 | 12200 | 54,2 | 26,7 | 148 | 84 | 3,6 | 111/256 pal. (43,4 %) | 0,72 |
| tCanTx | 6 | 6100 | 30,9 | 14,0 | 4002 | 32 | 0,0 | 98/192 pal. (51,0 %) | 0,20 |
| tSafety | 9 | 3058 | 43,7 | 11,9 | 101 | 0 | 51,3 | 58/192 pal. (30,2 %) | 0,10 |
| tDiagnostics | 1 | 304 | 543,4 | 135,3 | 835 | 122 | 0,0 | 120/256 pal. (46,9 %) | 0,00 |
| tHilRx | 5 | 6100 | 166,9 | 80,6 | 282 | 42 | 0,0 | 114/256 pal. (44,5 %) | 0,90 |
| tHilCtrl | 4 | 6100 | 37,1 | 35,7 | 331 | 187 | 0,9 | 94/192 pal. (49,0 %) | 0,41 |
| tHilTx | 3 | 6403 | 122,0 | 56,6 | 3248 | 0 | 0,0 | 76/192 pal. (39,6 %) | 0,80 |

## Sistema

- CPU total média [%]: **4,4**
- CPU total máx. [%]: **4,7**
- heap livre mínimo [B] (de 16 384): **5000**
- fim a fim ISR → fim do controle, máx [µs]: **5014**
- prazos de 5 ms perdidos (controle): **0**
- maior trecho com scheduler suspenso [µs]: **0,0**
- timeouts do state_mutex: **0**
- perdas na fila CAN RX: **0**
- mensagens HIL descartadas: **0**
- B1: ISR → tSafety, máx [µs]: **0**

## ISRs (DWT, mensagem 0x89)

| ISR | n | C máx [µs] |
|---|---:|---:|
| FDCAN1_IT0 | 13231 | 17,0 |
| FDCAN1_IT1 | 12 | 13,9 |
| EXTI15_10 (B1) | 0 | 0,0 |
| LPUART1 | 411545 | 4,4 |
| TIM6 | 61201 | 4,5 |

- tHilRx: até 72 B por ativação; parser da ECU com 5968 quadros válidos, 0 erros de CRC e 0 de cabeçalho
- comandos da ECU vistos pela planta: 5980, atrasados > 15 ms: 1, maior intervalo 335,9 ms, timeouts > 100 ms: 1
- quadros ECU→PC descartados pelo parser do PC: CRC 0, comprimento 0

## Malha fechada

3 intervenções; menor duração 190,0 ms (retenção mínima 150 ms); maior idade do comando 334,2 ms (amostrada a 100 Hz logo após a planta ler o CAN).

## RTA com C medido × 1,20 e B medido

| Tarefa | T | D | C | B | S | R analítico | R medido | ok |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| tCanRx | 2500 | 2500 | 40 | 51,3 | 0 | 818 | 67 | sim |
| tSafety | 20000 | 5000 | 53 | 3,9 | 0 | 823 | 101 | sim |
| tEstimator | 5000 | 5000 | 51 | 3,6 | 0 | 884 | 106 | sim |
| tTractionCtrl | 5000 | 5000 | 66 | 0,9 | 0 | 953 | 148 | sim |
| tCanTx | 10000 | 10000 | 38 | 0,9 | 4000 | 5900 | 4002 | sim |
| tHilRx | 10000 | 10000 | 201 | 0,9 | 0 | 1239 | 282 | sim |
| tHilCtrl | 10000 | 10000 | 45 | 0,0 | 0 | 1288 | 331 | sim |
| tHilTx | 10000 | 10000 | 147 | 0,0 | 4340 | 6791 | 3248 | sim |
| Tmr Svc | 5000 | 20000 | 20 | 0,0 | 0 | 1482 | — | sim |
| tDiagnostics | 200000 | 200000 | 653 | 0,0 | 0 | 2234 | 835 | sim |

Utilização (C com margem, ISRs incluídas): 25.5 %

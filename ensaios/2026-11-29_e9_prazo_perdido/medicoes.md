# Medições — 2026-11-29_e9_prazo_perdido

Firmware `m2-22-g7e0306c-dirty` · ligação `can` · cenário `split_mu` · 60.0 s · otimização -O0 (Makefile), TEST=overrun (E9)

| Tarefa | Prio | n | C máx [µs] | C médio [µs] | R máx [µs] | J [µs] | seção crítica máx [µs] | pilha usada | CPU média [%] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tCanRx | 10 | 6541 | 34,3 | 15,7 | 67 | 0 | 7,7 | 92/192 pal. (47,9 %) | 0,34 |
| tEstimator | 8 | 12200 | 39,7 | 9,4 | 128 | 115 | 4,0 | 86/192 pal. (44,8 %) | 0,40 |
| tTractionCtrl | 7 | 12200 | 6553,5 | 288,7 | 65535 | 65535 | 54,0 | 117/256 pal. (45,7 %) | 6,07 |
| tCanTx | 6 | 6100 | 48,1 | 15,2 | 65535 | 65535 | 0,0 | 98/192 pal. (51,0 %) | 0,21 |
| tSafety | 9 | 3050 | 41,1 | 11,6 | 100 | 0 | 52,7 | 58/192 pal. (30,2 %) | 0,10 |
| tDiagnostics | 1 | 304 | 542,7 | 138,7 | 65535 | 65535 | 0,0 | 120/256 pal. (46,9 %) | 0,00 |
| tHilRx | 5 | 6100 | 1200,3 | 83,0 | 65535 | 65535 | 0,0 | 120/256 pal. (46,9 %) | 0,92 |
| tHilCtrl | 4 | 6100 | 60,1 | 34,0 | 65535 | 65535 | 7,3 | 98/192 pal. (51,0 %) | 0,41 |
| tHilTx | 3 | 6273 | 123,8 | 57,4 | 3250 | 0 | 0,0 | 90/192 pal. (46,9 %) | 0,76 |

## Sistema

- CPU total média [%]: **10,0**
- CPU total máx. [%]: **15,2**
- heap livre mínimo [B] (de 16 384): **5000**
- fim a fim ISR → fim do controle, máx [µs]: **124488**
- prazos de 5 ms perdidos (controle): **26**
- maior trecho com scheduler suspenso [µs]: **0,0**
- timeouts do state_mutex: **0**
- perdas na fila CAN RX: **0**
- mensagens HIL descartadas: **371**
- B1: ISR → tSafety, máx [µs]: **0**

## ISRs (DWT, mensagem 0x89)

| ISR | n | C máx [µs] |
|---|---:|---:|
| FDCAN1_IT0 | 13293 | 17,0 |
| FDCAN1_IT1 | 0 | 0,0 |
| EXTI15_10 (B1) | 0 | 0,0 |
| LPUART1 | 406841 | 4,4 |
| TIM6 | 61201 | 4,6 |

- tHilRx: até 492 B por ativação; parser da ECU com 5964 quadros válidos, 0 erros de CRC e 0 de cabeçalho
- comandos da ECU vistos pela planta: 6012, atrasados > 15 ms: 26, maior intervalo 131,5 ms, timeouts > 100 ms: 26
- quadros ECU→PC descartados pelo parser do PC: CRC 1, comprimento 0 (em 0.03 s)

## Malha fechada

40 intervenções; menor duração 140,0 ms (retenção mínima 150 ms); maior idade do comando 128,6 ms (amostrada a 100 Hz logo após a planta ler o CAN).

## Superaquecimentos do pneu (2 s antes de cada um)

| t [s] | v [km/h] | pneu [°C] | timeout da ECU antes | maior idade do comando [ms] | baixo μ antes | TC ativo [%] | slip máx [%] |
|---:|---:|---:|---|---:|---|---:|---:|
| 46,94 | 190,8 | 140,2 | sim | 128,6 | sim | 98,5 | 45,4 |

## RTA com C medido × 1,20 e B medido

| Tarefa | T | D | C | B | S | R analítico | R medido | ok |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| tCanRx | 2500 | 2500 | 42 | 54,0 | 0 | 809 | 67 | sim |
| tSafety | 20000 | 5000 | 50 | 54,0 | 0 | 864 | 100 | sim |
| tEstimator | 5000 | 5000 | 48 | 54,0 | 0 | 923 | 128 | sim |
| tTractionCtrl | 5000 | 5000 | 7865 | 7,3 | 0 | 10556 | 65535 | NÃO |
| tCanTx | 10000 | 10000 | 58 | 7,3 | 4000 | 4121856 | 65535 | NÃO |
| tHilRx | 10000 | 10000 | 1441 | 7,3 | 0 | 3168674 | 65535 | NÃO |
| tHilCtrl | 10000 | 10000 | 73 | 0,0 | 0 | 5865600 | 65535 | NÃO |
| tHilTx | 10000 | 10000 | 149 | 0,0 | 4340 | 9887891 | 3250 | NÃO |
| Tmr Svc | 5000 | 20000 | 20 | 0,0 | 0 | 6504207 | — | NÃO |
| tDiagnostics | 200000 | 200000 | 652 | 0,0 | 0 | 7604589 | 65535 | NÃO |

Utilização (C com margem, ISRs incluídas): 194.3 %

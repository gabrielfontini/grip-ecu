# Dimensionamento de filas e memória

## Filas e buffers

| Objeto | Tamanho | Justificativa |
|---|---:|---|
| FIFO FDCAN de hardware | 3 frames | limite do periférico STM32G431 |
| `can_rx_queue` | 32 frames | blackout pessimista de 50 ms / Tmin 2,5 ms + burst 2 = 22; arredondado para 32 |
| anel de RX do HIL (M3; era `hil_rx_stream`) | 512 bytes | 230400/10 = 23040 B/s; a tHilRx lê a cada 10 ms com R ≤ 10 ms → no máximo 20 ms sem leitura = 461 bytes (M2: stream de 256 B a 115200) |
| `hil_plant_queue` | 4 estados | quatro períodos de planta de 10 ms; ao lotar, descarta o mais antigo |
| `hil_tx_queue` | 8 mensagens | comando de 10 ms mais diagnóstico e margem para jitter UART |
| mailboxes de controle | 1 item cada | sem backlog: consumidor precisa apenas do comando mais recente |

Perdas de FIFO/queue CAN, timeout de TX CAN, bytes UART descartados e mensagens
HIL descartadas possuem contadores e aparecem no diagnóstico periódico.

## Heap

O projeto usa `heap_4` com 16384 bytes. O pico estático estimado antes de
medição é:

| Uso | Estimativa |
|---|---:|
| pilhas das nove tarefas | 7680 B |
| pilha temporária de `tBootstrap` | 512 B |
| TCBs | aproximadamente 1000 B |
| armazenamento das filas/stream | aproximadamente 1600 B |
| estruturas de filas, mutex, event group e timer | aproximadamente 900 B |
| alinhamento/margem | aproximadamente 4692 B |

Idle e timer task usam buffers estáticos fornecidos pela camada CMSIS e não
consomem esse heap. `vApplicationMallocFailedHook` e
`vApplicationStackOverflowHook` levam a ECU ao estado fatal. A tarefa de
diagnóstico lê `xPortGetMinimumEverFreeHeapSize` e o high-water mark de todas
as tarefas; a aceitação final exige registrar esses valores no pior cenário.

## Buffers estáticos fora do heap

`build_runtime_payload` (tDiagnostics) usa `TaskStatus_t status[15]` e os
contadores anteriores como `static`, em `.bss`, para não aumentar a pilha de
256 palavras de tDiagnostics. O `.bss` total do firmware fica em ~23 KiB
(inclui o heap de 16 KiB) dos 32 KiB de SRAM do STM32G431RB.

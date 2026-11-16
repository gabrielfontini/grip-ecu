# Protocolo HIL pela VCP

Transporte: LPUART1/VCP, 115200 bit/s, 8N1. Todos os inteiros e `float32`
IEEE-754 são little-endian. O tamanho máximo de payload é 64 bytes.

## Quadro

| Offset | Campo | Tamanho |
|---:|---|---:|
| 0 | SOF | 2 bytes: `A5 5A` |
| 2 | versão | 1 byte, valor 1 |
| 3 | tipo | 1 byte |
| 4 | tamanho do payload | 1 byte |
| 5 | sequência | 1 byte |
| 6 | payload | 0 a 64 bytes |
| variável | CRC-16/CCITT-FALSE | 2 bytes little-endian |

O CRC usa polinômio 0x1021, inicialização 0xFFFF, sem reflexão e sem XOR
final. Ele cobre `versão`, `tipo`, `tamanho`, `sequência` e o payload; não
cobre o SOF.

## Mensagens

### 0x01 — estado da planta, PC para ECU

Formato Python `struct`: `<5fII`, 28 bytes.

1. velocidade do veículo [m/s]
2. velocidade da roda motriz [m/s]
3. demanda do motorista [%]
4. torque atual do motor [%]
5. coeficiente de atrito (menor μ entre as rodas)
6. flags da planta: bit 0 evento esporádico de baixo μ, bit 1 falha física
   (pneu > 140 °C), bit 2 planta sem TSC1 há mais de 100 ms
7. sequência da planta

A planta envia essa mensagem a cada 10 ms. No firmware atual, velocidades e
torques de controle chegam pelo CAN/J1939; a mensagem HIL fornece atrito,
flags e heartbeat independente, evitando que o canal HIL substitua o objeto
de avaliação do driver CAN.

### 0x81 — comando do atuador, ECU para PC

Formato `<2fII`, 16 bytes: limite de torque [%], slip, flags do sistema e
sequência do controle. É enviado a cada 10 ms.

### 0x82 — diagnóstico, ECU para PC

Formato `<9I2H9H3H`, 64 bytes:

- uptime, flags, heap livre, menor heap livre observado;
- frames CAN RX, perdas CAN RX, frames CAN TX, timeouts CAN TX;
- maior latência botão-resposta em microssegundos;
- WCET do controle e estimador em microssegundos;
- high-water mark em palavras para as nove tarefas, na ordem declarada em
  `ecu_diag.h`;
- mensagens HIL perdidas, bytes RX descartados e timeouts de TX UART.

É enviado a cada 1 s.

### 0x83 — temporização, ECU para PC

Formato `<9H9H4I4B2I`, 64 bytes, a cada 1 s (tarefas na ordem de `ecu_diag.h`):

- `wcet_us[9]`: maior tempo início→fim de cada ativação (DWT, inclui preempção);
- `release_jitter_us[9]`: maior desvio do intervalo entre ativações em relação ao período (TIM2);
- latência fim a fim máxima e última [µs]: ISR do HRW/EBC2 → fim do controle;
- eventos de bus-off e recuperações;
- TEC, REC, último código de erro do FDCAN (PSR.LEC) e flags (bit 0 error-passive, bit 1 bus-off);
- ativações do controle e prazos de 5 ms perdidos.

### 0x84 — run-time stats, ECU para PC

Formato `<I9H4H`, 30 bytes, a cada 1 s: janela [µs], CPU por tarefa em ‰
(mesma ordem), Idle, `Tmr Svc`, outras e número de tarefas do kernel. Vem de
`uxTaskGetSystemState` com o contador TIM2 de 1 MHz.

Frames inválidos, versão desconhecida, comprimento
maior que 64 ou CRC incorreto são descartados pelo parser ressíncrono.

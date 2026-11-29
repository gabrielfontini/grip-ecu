#ifndef HIL_UART_DRIVER_H
#define HIL_UART_DRIVER_H

#include "stm32g4xx_hal.h"

#include "FreeRTOS.h"
#include "task.h"
#include <stdbool.h>

/* VCP bit rate of the HIL link. CubeMX's BSP_COM_Init opens LPUART1 at
 * 115200; HilUart_Start re-initialises it at this rate. 230400 halves the
 * line time that a 0x81 command can wait behind a diagnostic message
 * (tHilTx self-suspension), see docs/mudancas.md (M2). */
#define HIL_UART_BAUD 230400U

/* RX ring buffer: 230400 bit/s = 23 040 B/s; the reader (tHilRx, every
 * 10 ms) may wait up to T + R <= 20 ms = 461 B -> 512 B (power of two). */
#define HIL_UART_RX_RING_SIZE 512U

typedef struct
{
  uint32_t rx_bytes;
  uint32_t rx_dropped_bytes;
  uint32_t rx_errors;
  uint32_t tx_frames;
  uint32_t tx_timeouts;
  uint32_t tx_errors;
} HilUartStats;

bool HilUart_Init(UART_HandleTypeDef *handle);
void HilUart_BindTxTask(TaskHandle_t task);
bool HilUart_Start(void);
bool HilUart_Send(const uint8_t *data, uint16_t length, TickType_t timeout);
/* Copies up to `capacity` received bytes (non-blocking); returns the count.
 * Single consumer: only tHilRx calls it. */
size_t HilUart_Read(uint8_t *destination, size_t capacity);
void HilUart_GetStats(HilUartStats *stats);
/* LPUART1_IRQHandler (stm32g4xx_it.c) calls this; the HAL IRQ path is not used. */
void HilUart_IrqHandler(void);

#endif

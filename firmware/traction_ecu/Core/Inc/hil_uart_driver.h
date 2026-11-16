#ifndef HIL_UART_DRIVER_H
#define HIL_UART_DRIVER_H

#include "stm32g4xx_hal.h"

#include "FreeRTOS.h"
#include "stream_buffer.h"
#include "task.h"
#include <stdbool.h>

typedef struct
{
  uint32_t rx_bytes;
  uint32_t rx_dropped_bytes;
  uint32_t rx_errors;
  uint32_t tx_frames;
  uint32_t tx_timeouts;
  uint32_t tx_errors;
} HilUartStats;

bool HilUart_Init(UART_HandleTypeDef *handle, StreamBufferHandle_t receive_stream);
void HilUart_BindTxTask(TaskHandle_t task);
bool HilUart_Start(void);
bool HilUart_Send(const uint8_t *data, uint16_t length, TickType_t timeout);
void HilUart_GetStats(HilUartStats *stats);

#endif

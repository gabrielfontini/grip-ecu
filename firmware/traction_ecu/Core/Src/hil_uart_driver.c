#include "hil_uart_driver.h"

#include <string.h>

#define HIL_UART_TX_BUFFER_SIZE 80U

typedef struct
{
  UART_HandleTypeDef *handle;
  StreamBufferHandle_t receive_stream;
  TaskHandle_t tx_task;
  uint8_t receive_byte;
  uint8_t transmit_buffer[HIL_UART_TX_BUFFER_SIZE];
  volatile HilUartStats stats;
} HilUartContext;

static HilUartContext uart_driver;

bool HilUart_Init(UART_HandleTypeDef *handle, StreamBufferHandle_t receive_stream)
{
  memset(&uart_driver, 0, sizeof(uart_driver));
  uart_driver.handle = handle;
  uart_driver.receive_stream = receive_stream;
  return (handle != NULL) && (receive_stream != NULL);
}

void HilUart_BindTxTask(TaskHandle_t task)
{
  uart_driver.tx_task = task;
}

bool HilUart_Start(void)
{
  if (uart_driver.handle == NULL)
  {
    return false;
  }
  if (uart_driver.handle->Init.BaudRate != HIL_UART_BAUD)
  {
    uart_driver.handle->Init.BaudRate = HIL_UART_BAUD;
    if (HAL_UART_Init(uart_driver.handle) != HAL_OK)
    {
      return false;
    }
  }
  HAL_NVIC_SetPriority(LPUART1_IRQn, 7U, 0U);
  HAL_NVIC_EnableIRQ(LPUART1_IRQn);
  return HAL_UART_Receive_IT(uart_driver.handle,
                            &uart_driver.receive_byte, 1U) == HAL_OK;
}

bool HilUart_Send(const uint8_t *data, uint16_t length, TickType_t timeout)
{
  if ((data == NULL) || (length == 0U) ||
      (length > sizeof(uart_driver.transmit_buffer)))
  {
    return false;
  }

  memcpy(uart_driver.transmit_buffer, data, length);
  (void)ulTaskNotifyTake(pdTRUE, 0U);
  if (HAL_UART_Transmit_IT(uart_driver.handle,
                          uart_driver.transmit_buffer, length) != HAL_OK)
  {
    uart_driver.stats.tx_errors++;
    return false;
  }
  if (ulTaskNotifyTake(pdTRUE, timeout) == 0U)
  {
    (void)HAL_UART_AbortTransmit(uart_driver.handle);
    uart_driver.stats.tx_timeouts++;
    return false;
  }
  uart_driver.stats.tx_frames++;
  return true;
}

void HilUart_GetStats(HilUartStats *stats)
{
  taskENTER_CRITICAL();
  memcpy(stats, (const void *)&uart_driver.stats, sizeof(*stats));
  taskEXIT_CRITICAL();
}

void HAL_UART_RxCpltCallback(UART_HandleTypeDef *handle)
{
  if (handle == uart_driver.handle)
  {
    BaseType_t higher_priority_woken = pdFALSE;
    size_t sent = xStreamBufferSendFromISR(uart_driver.receive_stream,
                                           &uart_driver.receive_byte, 1U,
                                           &higher_priority_woken);
    uart_driver.stats.rx_bytes++;
    if (sent == 0U)
    {
      uart_driver.stats.rx_dropped_bytes++;
    }
    (void)HAL_UART_Receive_IT(uart_driver.handle,
                             &uart_driver.receive_byte, 1U);
    portYIELD_FROM_ISR(higher_priority_woken);
  }
}

void HAL_UART_TxCpltCallback(UART_HandleTypeDef *handle)
{
  if ((handle == uart_driver.handle) && (uart_driver.tx_task != NULL))
  {
    BaseType_t higher_priority_woken = pdFALSE;
    vTaskNotifyGiveFromISR(uart_driver.tx_task, &higher_priority_woken);
    portYIELD_FROM_ISR(higher_priority_woken);
  }
}

void HAL_UART_ErrorCallback(UART_HandleTypeDef *handle)
{
  if (handle == uart_driver.handle)
  {
    uart_driver.stats.rx_errors++;
    (void)HAL_UART_Receive_IT(uart_driver.handle,
                             &uart_driver.receive_byte, 1U);
  }
}

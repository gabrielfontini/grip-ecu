#include "hil_uart_driver.h"

#include <string.h>

#define HIL_UART_TX_BUFFER_SIZE 80U

/* M3: the per-byte interrupt path no longer goes through the HAL
 * (HAL_UART_IRQHandler -> callback -> HAL_UART_Receive_IT re-arm took up to
 * ~27 us per byte at -O0, measured by the DWT). HilUart_IrqHandler serves
 * LPUART1 straight from the registers: RXNE -> one byte into a lock-free
 * ring buffer; TXE -> next byte of the frame; TC -> notify the gatekeeper.
 * The ring replaces the FreeRTOS stream buffer: tHilRx is periodic (M3) and
 * nobody has to be woken per byte, so the RX path needs no kernel call. The
 * HAL is still used to configure the peripheral (HAL_UART_Init). FIFO mode
 * is off (BSP default), so one interrupt = one byte. */
#define UART_RX_ERRORS (USART_ISR_ORE | USART_ISR_FE | USART_ISR_NE | USART_ISR_PE)
#define UART_RX_ERROR_CLEAR (USART_ICR_ORECF | USART_ICR_FECF | USART_ICR_NECF | \
                             USART_ICR_PECF)

typedef struct
{
  UART_HandleTypeDef *handle;
  TaskHandle_t tx_task;
  /* single producer (ISR) / single consumer (tHilRx): the ISR only writes
   * rx_head, the task only writes rx_tail; 16-bit stores are atomic. */
  uint8_t rx_ring[HIL_UART_RX_RING_SIZE];
  volatile uint16_t rx_head;
  volatile uint16_t rx_tail;
  uint8_t transmit_buffer[HIL_UART_TX_BUFFER_SIZE];
  volatile uint16_t tx_length;
  volatile uint16_t tx_index;
  volatile HilUartStats stats;
} HilUartContext;

static HilUartContext uart_driver;

bool HilUart_Init(UART_HandleTypeDef *handle)
{
  memset(&uart_driver, 0, sizeof(uart_driver));
  uart_driver.handle = handle;
  return handle != NULL;
}

size_t HilUart_Read(uint8_t *destination, size_t capacity)
{
  size_t count = 0U;
  uint16_t tail = uart_driver.rx_tail;
  uint16_t head = uart_driver.rx_head;
  while ((tail != head) && (count < capacity))
  {
    destination[count++] = uart_driver.rx_ring[tail];
    tail = (uint16_t)((tail + 1U) & (HIL_UART_RX_RING_SIZE - 1U));
  }
  __DMB();                      /* bytes read before the slots are released */
  uart_driver.rx_tail = tail;
  return count;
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
  USART_TypeDef *uart = uart_driver.handle->Instance;
  uart->ICR = UART_RX_ERROR_CLEAR;
  (void)uart->RDR;                               /* drop a stale byte */
  HAL_NVIC_SetPriority(LPUART1_IRQn, 7U, 0U);
  SET_BIT(uart->CR1, USART_CR1_RXNEIE_RXFNEIE);  /* RX for the whole run */
  SET_BIT(uart->CR3, USART_CR3_EIE);
  HAL_NVIC_EnableIRQ(LPUART1_IRQn);
  return true;
}

bool HilUart_Send(const uint8_t *data, uint16_t length, TickType_t timeout)
{
  if ((data == NULL) || (length == 0U) ||
      (length > sizeof(uart_driver.transmit_buffer)))
  {
    return false;
  }
  USART_TypeDef *uart = uart_driver.handle->Instance;

  memcpy(uart_driver.transmit_buffer, data, length);
  uart_driver.tx_index = 0U;
  uart_driver.tx_length = length;
  (void)ulTaskNotifyTake(pdTRUE, 0U);
  /* CR1 is also written by the ISR: read-modify-write with LPUART1 masked. */
  taskENTER_CRITICAL();
  SET_BIT(uart->CR1, USART_CR1_TXEIE_TXFNFIE);
  taskEXIT_CRITICAL();
  if (ulTaskNotifyTake(pdTRUE, timeout) == 0U)
  {
    taskENTER_CRITICAL();
    CLEAR_BIT(uart->CR1, USART_CR1_TXEIE_TXFNFIE | USART_CR1_TCIE);
    taskEXIT_CRITICAL();
    uart_driver.tx_length = 0U;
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

void HilUart_IrqHandler(void)
{
  USART_TypeDef *uart = uart_driver.handle->Instance;
  uint32_t isr = uart->ISR;
  uint32_t cr1 = uart->CR1;
  BaseType_t higher_priority_woken = pdFALSE;

  if ((isr & UART_RX_ERRORS) != 0U)
  {
    uart->ICR = UART_RX_ERROR_CLEAR;
    uart_driver.stats.rx_errors++;
  }
  if ((isr & USART_ISR_RXNE_RXFNE) != 0U)
  {
    uint8_t byte = (uint8_t)uart->RDR;
    uint16_t head = uart_driver.rx_head;
    uint16_t next = (uint16_t)((head + 1U) & (HIL_UART_RX_RING_SIZE - 1U));
    uart_driver.stats.rx_bytes++;
    if (next == uart_driver.rx_tail)
    {
      uart_driver.stats.rx_dropped_bytes++;     /* ring full: byte lost */
    }
    else
    {
      uart_driver.rx_ring[head] = byte;
      __DMB();                  /* byte stored before the head moves */
      uart_driver.rx_head = next;
    }
  }
  if (((cr1 & USART_CR1_TXEIE_TXFNFIE) != 0U) &&
      ((isr & USART_ISR_TXE_TXFNF) != 0U))
  {
    if (uart_driver.tx_index < uart_driver.tx_length)
    {
      uart->TDR = uart_driver.transmit_buffer[uart_driver.tx_index++];
    }
    if (uart_driver.tx_index >= uart_driver.tx_length)
    {
      /* Last byte in the shift register: wait for transmission complete. */
      uart->CR1 = (cr1 & ~USART_CR1_TXEIE_TXFNFIE) | USART_CR1_TCIE;
    }
  }
  else if (((cr1 & USART_CR1_TCIE) != 0U) && ((isr & USART_ISR_TC) != 0U))
  {
    CLEAR_BIT(uart->CR1, USART_CR1_TCIE);
    uart->ICR = USART_ICR_TCCF;
    if (uart_driver.tx_task != NULL)
    {
      vTaskNotifyGiveFromISR(uart_driver.tx_task, &higher_priority_woken);
    }
  }
  portYIELD_FROM_ISR(higher_priority_woken);
}

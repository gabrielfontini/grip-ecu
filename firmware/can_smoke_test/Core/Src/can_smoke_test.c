#include "can_smoke_test.h"

#include "main.h"

#include "FreeRTOS.h"
#include "queue.h"
#include "semphr.h"
#include "task.h"

#include <stdio.h>
#include <string.h>

#define HEARTBEAT_PERIOD_MS   5000U
#define ACK_WAIT_MS            100U
#define BUS_OFF_HOLD_MS        100U
#define MONITOR_POLL_MS        100U

#define HEARTBEAT_STD_ID      0x123U
/* Priority 6, PGN 0xFF50 (proprietary B), source address 0x21 (the ECU). */
#define HEARTBEAT_EXT_ID      0x18FF5021UL

#define RX_QUEUE_LENGTH         16U
#define LOG_QUEUE_LENGTH        16U

#define PRIO_RX       (tskIDLE_PRIORITY + 4U)
#define PRIO_TX       (tskIDLE_PRIORITY + 3U)
#define PRIO_MONITOR  (tskIDLE_PRIORITY + 2U)

typedef struct
{
  uint32_t identifier;
  bool extended;
  uint8_t dlc;
  uint8_t data[8];
} SmokeFrame;

typedef enum
{
  TX_ACKED = 0,
  TX_NO_ACK,
  TX_FIFO_FULL,
  TX_HAL_ERROR
} TxResult;

typedef enum
{
  LOG_HEARTBEAT = 0,
  LOG_RECEIVED,
  LOG_BUS_OFF,
  LOG_BUS_RECOVERED
} LogKind;

typedef struct
{
  LogKind kind;
  SmokeFrame frame;
  SmokeFrame echo;
  TxResult result;
  TxResult echo_result;
  uint32_t counter;
  TickType_t tick;
} LogEvent;

typedef struct
{
  FDCAN_HandleTypeDef *can;
  QueueHandle_t rx_queue;
  QueueHandle_t log_queue;
  SemaphoreHandle_t tx_mutex;
  TaskHandle_t tx_task;
  TaskHandle_t rx_task;
  TaskHandle_t monitor_task;
  volatile bool bus_off;
  volatile TickType_t bus_off_tick;
  volatile uint32_t rx_frames;
  volatile uint32_t rx_lost;
  uint32_t tx_acked;
  uint32_t tx_no_ack;
  uint32_t tx_errors;
  uint32_t log_lost;
} SmokeContext;

static SmokeContext smoke;

static const char *const lec_names[8] = {
  "none", "STUFF", "FORM", "ACK", "BIT1", "BIT0", "CRC", "-"
};

static void TxTask(void *argument);
static void RxTask(void *argument);
static void MonitorTask(void *argument);

/* ------------------------------------------------------------------------ */
/* VCP output: only MonitorTask writes, so no locking is needed.             */
/* ------------------------------------------------------------------------ */

static void vcp_write(const char *text)
{
  size_t length = strlen(text);
  if (length > 0U)
  {
    (void)HAL_UART_Transmit(&hcom_uart[COM1], (const uint8_t *)text,
                            (uint16_t)length, 100U);
  }
}

static int format_frame(char *buffer, size_t size, const SmokeFrame *frame)
{
  int used = frame->extended ?
             snprintf(buffer, size, "ext 0x%08lX [%u]",
                      (unsigned long)frame->identifier, frame->dlc) :
             snprintf(buffer, size, "std 0x%03lX     [%u]",
                      (unsigned long)frame->identifier, frame->dlc);
  for (uint8_t i = 0U; (i < frame->dlc) && (used > 0) && ((size_t)used < size); ++i)
  {
    used += snprintf(&buffer[used], size - (size_t)used, " %02X", frame->data[i]);
  }
  return used;
}

static const char *result_text(TxResult result)
{
  switch (result)
  {
    case TX_ACKED:     return "ACK ok";
    case TX_NO_ACK:    return "SEM ACK";
    case TX_FIFO_FULL: return "FIFO TX cheia";
    default:           return "erro HAL";
  }
}

static void log_event(const LogEvent *event)
{
  if (xQueueSend(smoke.log_queue, event, 0U) != pdPASS)
  {
    smoke.log_lost++;
  }
}

/* ------------------------------------------------------------------------ */
/* Transmission: tx_mutex makes TxTask and RxTask (echo) share the FDCAN.    */
/* ------------------------------------------------------------------------ */

static TxResult send_frame(const SmokeFrame *frame)
{
  FDCAN_TxHeaderTypeDef header = {0};
  header.Identifier = frame->identifier;
  header.IdType = frame->extended ? FDCAN_EXTENDED_ID : FDCAN_STANDARD_ID;
  header.TxFrameType = FDCAN_DATA_FRAME;
  header.DataLength = frame->dlc;
  header.ErrorStateIndicator = FDCAN_ESI_ACTIVE;
  header.BitRateSwitch = FDCAN_BRS_OFF;
  header.FDFormat = FDCAN_CLASSIC_CAN;
  header.TxEventFifoControl = FDCAN_NO_TX_EVENTS;

  TxResult result;
  (void)xSemaphoreTake(smoke.tx_mutex, portMAX_DELAY);
  if (HAL_FDCAN_GetTxFifoFreeLevel(smoke.can) == 0U)
  {
    result = TX_FIFO_FULL;
  }
  else if (HAL_FDCAN_AddMessageToTxFifoQ(smoke.can, &header,
                                         (uint8_t *)frame->data) != HAL_OK)
  {
    result = TX_HAL_ERROR;
  }
  else
  {
    /* A frame stays pending until some other node ACKs it. Without ACK the
     * controller would retry forever, so the request is aborted after
     * ACK_WAIT_MS and reported as "no ACK". */
    uint32_t buffer = HAL_FDCAN_GetLatestTxFifoQRequestBuffer(smoke.can);
    TickType_t start = xTaskGetTickCount();
    result = TX_ACKED;
    while (HAL_FDCAN_IsTxBufferMessagePending(smoke.can, buffer) != 0U)
    {
      if ((xTaskGetTickCount() - start) >= pdMS_TO_TICKS(ACK_WAIT_MS))
      {
        (void)HAL_FDCAN_AbortTxRequest(smoke.can, buffer);
        result = TX_NO_ACK;
        break;
      }
      vTaskDelay(pdMS_TO_TICKS(1U));
    }
  }

  if (result == TX_ACKED)
  {
    smoke.tx_acked++;
    BSP_LED_Toggle(LED_GREEN);
  }
  else if (result == TX_NO_ACK)
  {
    smoke.tx_no_ack++;
  }
  else
  {
    smoke.tx_errors++;
  }
  xSemaphoreGive(smoke.tx_mutex);
  return result;
}

static void fill_heartbeat(SmokeFrame *frame, uint32_t identifier,
                           bool extended, uint32_t counter)
{
  uint32_t uptime_s = xTaskGetTickCount() / configTICK_RATE_HZ;
  frame->identifier = identifier;
  frame->extended = extended;
  frame->dlc = 8U;
  frame->data[0] = (uint8_t)(counter >> 24);
  frame->data[1] = (uint8_t)(counter >> 16);
  frame->data[2] = (uint8_t)(counter >> 8);
  frame->data[3] = (uint8_t)counter;
  frame->data[4] = (uint8_t)(uptime_s >> 8);
  frame->data[5] = (uint8_t)uptime_s;
  frame->data[6] = 0xCAU;
  frame->data[7] = 0xFEU;
}

/* ------------------------------------------------------------------------ */
/* Public API                                                                */
/* ------------------------------------------------------------------------ */

bool CanSmoke_Create(FDCAN_HandleTypeDef *can_handle)
{
  memset(&smoke, 0, sizeof(smoke));
  smoke.can = can_handle;
  smoke.rx_queue = xQueueCreate(RX_QUEUE_LENGTH, sizeof(SmokeFrame));
  smoke.log_queue = xQueueCreate(LOG_QUEUE_LENGTH, sizeof(LogEvent));
  smoke.tx_mutex = xSemaphoreCreateMutex();
  if ((can_handle == NULL) || (smoke.rx_queue == NULL) ||
      (smoke.log_queue == NULL) || (smoke.tx_mutex == NULL))
  {
    return false;
  }
  return (xTaskCreate(RxTask, "tSmokeRx", 256U, NULL, PRIO_RX,
                      &smoke.rx_task) == pdPASS) &&
         (xTaskCreate(TxTask, "tSmokeTx", 256U, NULL, PRIO_TX,
                      &smoke.tx_task) == pdPASS) &&
         (xTaskCreate(MonitorTask, "tSmokeMon", 512U, NULL, PRIO_MONITOR,
                      &smoke.monitor_task) == pdPASS);
}

bool CanSmoke_Start(void)
{
  /* Accept every standard and extended data frame into RX FIFO 0. */
  if (HAL_FDCAN_ConfigGlobalFilter(smoke.can, FDCAN_ACCEPT_IN_RX_FIFO0,
                                   FDCAN_ACCEPT_IN_RX_FIFO0,
                                   FDCAN_REJECT_REMOTE,
                                   FDCAN_REJECT_REMOTE) != HAL_OK)
  {
    return false;
  }
  if (HAL_FDCAN_ConfigInterruptLines(smoke.can, FDCAN_IT_GROUP_PROTOCOL_ERROR,
                                     FDCAN_INTERRUPT_LINE1) != HAL_OK)
  {
    return false;
  }
  if (HAL_FDCAN_ActivateNotification(smoke.can,
                                     FDCAN_IT_RX_FIFO0_NEW_MESSAGE |
                                     FDCAN_IT_RX_FIFO0_MESSAGE_LOST |
                                     FDCAN_IT_BUS_OFF, 0U) != HAL_OK)
  {
    return false;
  }
  return HAL_FDCAN_Start(smoke.can) == HAL_OK;
}

void CanSmoke_Panic(void)
{
  __disable_irq();
  BSP_LED_Init(LED_GREEN);
  BSP_LED_On(LED_GREEN);
  for (;;)
  {
    __NOP();
  }
}

/* ------------------------------------------------------------------------ */
/* Tasks                                                                     */
/* ------------------------------------------------------------------------ */

static void TxTask(void *argument)
{
  (void)argument;
  uint32_t counter = 0U;
  TickType_t next_release = xTaskGetTickCount();

  for (;;)
  {
    TickType_t now = xTaskGetTickCount();
    TickType_t wait = ((TickType_t)(next_release - now) <=
                       pdMS_TO_TICKS(HEARTBEAT_PERIOD_MS)) ?
                      (TickType_t)(next_release - now) : 0U;
    /* Periodic release, or earlier when B1 notifies the task. */
    bool button = ulTaskNotifyTake(pdTRUE, wait) != 0U;
    if (!button)
    {
      next_release += pdMS_TO_TICKS(HEARTBEAT_PERIOD_MS);
    }

    counter++;
    LogEvent event = {0};
    event.kind = LOG_HEARTBEAT;
    event.counter = counter;
    event.tick = xTaskGetTickCount();
    fill_heartbeat(&event.frame, HEARTBEAT_STD_ID, false, counter);
    fill_heartbeat(&event.echo, HEARTBEAT_EXT_ID, true, counter);
    event.result = send_frame(&event.frame);
    event.echo_result = send_frame(&event.echo);
    log_event(&event);
  }
}

static void RxTask(void *argument)
{
  (void)argument;
  for (;;)
  {
    LogEvent event = {0};
    if (xQueueReceive(smoke.rx_queue, &event.frame, portMAX_DELAY) != pdPASS)
    {
      continue;
    }
    event.kind = LOG_RECEIVED;
    event.tick = xTaskGetTickCount();
    event.echo = event.frame;
    event.echo.identifier = event.frame.extended ?
                            ((event.frame.identifier + 1U) & 0x1FFFFFFFUL) :
                            ((event.frame.identifier + 1U) & 0x7FFUL);
    event.echo_result = send_frame(&event.echo);
    BSP_LED_Toggle(LED_GREEN);
    log_event(&event);
  }
}

static void print_bus_state(void)
{
  char line[160];
  FDCAN_ProtocolStatusTypeDef protocol;
  FDCAN_ErrorCountersTypeDef counters;
  (void)HAL_FDCAN_GetProtocolStatus(smoke.can, &protocol);
  (void)HAL_FDCAN_GetErrorCounters(smoke.can, &counters);

  const char *state = (protocol.BusOff != 0U) ? "BUS-OFF" :
                      (protocol.ErrorPassive != 0U) ? "ERROR-PASSIVE" :
                      (protocol.Warning != 0U) ? "WARNING" : "ERROR-ACTIVE";
  (void)snprintf(line, sizeof(line),
                 "           estado=%s TEC=%lu REC=%lu ultimo_erro=%s | "
                 "rx=%lu perdidos=%lu ack=%lu sem_ack=%lu erros=%lu\r\n",
                 state, (unsigned long)counters.TxErrorCnt,
                 (unsigned long)counters.RxErrorCnt,
                 lec_names[protocol.LastErrorCode & 0x7U],
                 (unsigned long)smoke.rx_frames, (unsigned long)smoke.rx_lost,
                 (unsigned long)smoke.tx_acked, (unsigned long)smoke.tx_no_ack,
                 (unsigned long)smoke.tx_errors);
  vcp_write(line);
}

static void print_event(const LogEvent *event)
{
  char line[256];
  char frame_text[80];
  char echo_text[80];
  uint32_t ms = event->tick * portTICK_PERIOD_MS;
  (void)format_frame(frame_text, sizeof(frame_text), &event->frame);
  (void)format_frame(echo_text, sizeof(echo_text), &event->echo);

  switch (event->kind)
  {
    case LOG_HEARTBEAT:
      (void)snprintf(line, sizeof(line),
                     "[%6lu.%03lu] TX #%lu %s  -> %s\r\n"
                     "                     %s  -> %s\r\n",
                     (unsigned long)(ms / 1000U), (unsigned long)(ms % 1000U),
                     (unsigned long)event->counter, frame_text,
                     result_text(event->result), echo_text,
                     result_text(event->echo_result));
      vcp_write(line);
      print_bus_state();
      if ((event->result == TX_NO_ACK) && (event->echo_result == TX_NO_ACK))
      {
        vcp_write("           dica: nenhum no confirmou (ACK). Verifique C3CAN "
                  "aberto (ip link ... up) a 500k (-s6), CANH-CANH/CANL-CANL, "
                  "GND comum, transceiver alimentado e ~60 ohm entre CANH e "
                  "CANL com tudo desligado.\r\n");
      }
      break;

    case LOG_RECEIVED:
      (void)snprintf(line, sizeof(line),
                     "[%6lu.%03lu] RX %s  -> eco %s %s\r\n",
                     (unsigned long)(ms / 1000U), (unsigned long)(ms % 1000U),
                     frame_text, echo_text, result_text(event->echo_result));
      vcp_write(line);
      break;

    case LOG_BUS_OFF:
      vcp_write("!!! BUS-OFF: o controlador saiu do barramento (TEC > 255). "
                "Tentando religar em 100 ms...\r\n");
      break;

    case LOG_BUS_RECOVERED:
      vcp_write("--- barramento recuperado (error-active novamente)\r\n");
      break;

    default:
      break;
  }
}

static void MonitorTask(void *argument)
{
  (void)argument;
  vcp_write("\r\n=== C3CAN smoke test - NUCLEO-G431RB FDCAN1 500 kbit/s ===\r\n"
            "PA11=FDCAN1_RX  PA12=FDCAN1_TX (via transceiver)\r\n"
            "TX a cada 5 s: std 0x123 e ext 0x18FF5021 | B1 envia na hora\r\n"
            "Todo frame recebido e devolvido com ID+1 (mesmos dados)\r\n\r\n");

  bool reported_bus_off = false;
  for (;;)
  {
    LogEvent event;
    if (xQueueReceive(smoke.log_queue, &event,
                      pdMS_TO_TICKS(MONITOR_POLL_MS)) == pdPASS)
    {
      print_event(&event);
    }

    /* Bus-off recovery: hold the controller off-bus for BUS_OFF_HOLD_MS,
     * then clear CCCR.INIT to start the 128 x 11 recessive-bit sequence. */
    if (smoke.bus_off)
    {
      FDCAN_GlobalTypeDef *can = smoke.can->Instance;
      if (!reported_bus_off)
      {
        event.kind = LOG_BUS_OFF;
        print_event(&event);
        reported_bus_off = true;
      }
      if ((can->PSR & FDCAN_PSR_BO) == 0U)
      {
        smoke.bus_off = false;
        reported_bus_off = false;
        event.kind = LOG_BUS_RECOVERED;
        print_event(&event);
      }
      else if (((can->CCCR & FDCAN_CCCR_INIT) != 0U) &&
               ((xTaskGetTickCount() - smoke.bus_off_tick) >=
                pdMS_TO_TICKS(BUS_OFF_HOLD_MS)))
      {
        CLEAR_BIT(can->CCCR, FDCAN_CCCR_INIT);
      }
    }
  }
}

/* ------------------------------------------------------------------------ */
/* Interrupt callbacks                                                       */
/* ------------------------------------------------------------------------ */

void HAL_FDCAN_RxFifo0Callback(FDCAN_HandleTypeDef *handle, uint32_t interrupts)
{
  if (handle != smoke.can)
  {
    return;
  }
  BaseType_t higher_priority_woken = pdFALSE;
  if ((interrupts & FDCAN_IT_RX_FIFO0_MESSAGE_LOST) != 0U)
  {
    smoke.rx_lost++;
  }
  while (HAL_FDCAN_GetRxFifoFillLevel(handle, FDCAN_RX_FIFO0) > 0U)
  {
    FDCAN_RxHeaderTypeDef header;
    SmokeFrame frame = {0};
    if (HAL_FDCAN_GetRxMessage(handle, FDCAN_RX_FIFO0, &header,
                               frame.data) != HAL_OK)
    {
      break;
    }
    frame.identifier = header.Identifier;
    frame.extended = header.IdType == FDCAN_EXTENDED_ID;
    frame.dlc = (header.DataLength > 8U) ? 8U : (uint8_t)header.DataLength;
    smoke.rx_frames++;
    if (xQueueSendFromISR(smoke.rx_queue, &frame,
                          &higher_priority_woken) != pdPASS)
    {
      smoke.rx_lost++;
    }
  }
  portYIELD_FROM_ISR(higher_priority_woken);
}

void HAL_FDCAN_ErrorStatusCallback(FDCAN_HandleTypeDef *handle,
                                   uint32_t error_status_interrupts)
{
  if ((handle == smoke.can) &&
      ((error_status_interrupts & FDCAN_IT_BUS_OFF) != 0U) &&
      ((handle->Instance->PSR & FDCAN_PSR_BO) != 0U))
  {
    smoke.bus_off_tick = xTaskGetTickCountFromISR();
    smoke.bus_off = true;
  }
}

/* FreeRTOSConfig.h (generated from the .ioc) keeps run-time statistics
 * enabled; TIM2 runs free at 1 MHz. */
extern TIM_HandleTypeDef htim2;

void vConfigureTimerForRunTimeStats(void)
{
  __HAL_TIM_SET_COUNTER(&htim2, 0U);
  (void)HAL_TIM_Base_Start(&htim2);
}

uint32_t ulGetRunTimeCounterValue(void)
{
  return (uint32_t)__HAL_TIM_GET_COUNTER(&htim2);
}

void BSP_PB_Callback(Button_TypeDef button)
{
  if ((button == BUTTON_USER) && (smoke.tx_task != NULL) &&
      (xTaskGetSchedulerState() != taskSCHEDULER_NOT_STARTED))
  {
    BaseType_t higher_priority_woken = pdFALSE;
    vTaskNotifyGiveFromISR(smoke.tx_task, &higher_priority_woken);
    portYIELD_FROM_ISR(higher_priority_woken);
  }
}

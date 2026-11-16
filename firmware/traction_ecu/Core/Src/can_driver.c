#include "can_driver.h"

#include "j1939_codec.h"
#include "main.h"
#include <string.h>

extern TIM_HandleTypeDef htim2;

typedef struct
{
  FDCAN_HandleTypeDef *handle;
  QueueHandle_t receive_queue;
  EventGroupHandle_t system_events;
  TaskHandle_t tx_task;
  TaskHandle_t safety_task;
  volatile bool bus_off;
  volatile TickType_t bus_off_tick;
  volatile CanDriverStats stats;
} CanDriverContext;

static CanDriverContext driver;

static bool configure_pgn_filter(uint32_t index, uint32_t pgn)
{
  FDCAN_FilterTypeDef filter = {0};
  filter.IdType = FDCAN_EXTENDED_ID;
  filter.FilterIndex = index;
  filter.FilterType = FDCAN_FILTER_MASK;
  filter.FilterConfig = FDCAN_FILTER_TO_RXFIFO0;
  filter.FilterID1 = (pgn << 8) & 0x03FFFF00UL;
  filter.FilterID2 = 0x03FFFF00UL;
  return HAL_FDCAN_ConfigFilter(driver.handle, &filter) == HAL_OK;
}

bool CanDriver_Init(FDCAN_HandleTypeDef *handle, QueueHandle_t receive_queue,
                    EventGroupHandle_t system_events)
{
  memset(&driver, 0, sizeof(driver));
  driver.handle = handle;
  driver.receive_queue = receive_queue;
  driver.system_events = system_events;
  return (handle != NULL) && (receive_queue != NULL) && (system_events != NULL);
}

void CanDriver_BindTasks(TaskHandle_t tx_task, TaskHandle_t safety_task)
{
  driver.tx_task = tx_task;
  driver.safety_task = safety_task;
}

bool CanDriver_Start(void)
{
  if ((driver.handle == NULL) ||
      !configure_pgn_filter(0U, J1939_PGN_EBC2) ||
      !configure_pgn_filter(1U, J1939_PGN_EEC1) ||
      !configure_pgn_filter(2U, J1939_PGN_HRW))
  {
    driver.stats.hal_errors++;
    return false;
  }

  if (HAL_FDCAN_ConfigGlobalFilter(driver.handle, FDCAN_REJECT, FDCAN_REJECT,
                                   FDCAN_REJECT_REMOTE,
                                   FDCAN_REJECT_REMOTE) != HAL_OK)
  {
    driver.stats.hal_errors++;
    return false;
  }

  /* Status changes (warning, passive, bus-off) go to FDCAN1_IT1, which has a
   * lower NVIC priority than the RX path on IT0. The line selection works on
   * interrupt *groups* (ILS register), not on individual IE flags. */
  if (HAL_FDCAN_ConfigInterruptLines(driver.handle,
                                     FDCAN_IT_GROUP_BIT_LINE_ERROR |
                                     FDCAN_IT_GROUP_PROTOCOL_ERROR,
                                     FDCAN_INTERRUPT_LINE1) != HAL_OK)
  {
    driver.stats.hal_errors++;
    return false;
  }

  /* Per-frame protocol-error interrupts (PEA/PED) are deliberately left
   * disabled: with no other node acknowledging, every retransmission would
   * raise one (an IRQ every ~250 us at 500 kbit/s). The error counters and
   * the last error code are read on demand by CanDriver_GetBusState(). */
  uint32_t error_interrupts = FDCAN_IT_BUS_OFF | FDCAN_IT_ERROR_PASSIVE |
                              FDCAN_IT_ERROR_WARNING;
  uint32_t notifications = FDCAN_IT_RX_FIFO0_NEW_MESSAGE |
                           FDCAN_IT_RX_FIFO0_MESSAGE_LOST |
                           FDCAN_IT_TX_COMPLETE | error_interrupts;
  if (HAL_FDCAN_ActivateNotification(driver.handle, notifications,
                                     FDCAN_TX_BUFFER0 | FDCAN_TX_BUFFER1 |
                                     FDCAN_TX_BUFFER2) != HAL_OK)
  {
    driver.stats.hal_errors++;
    return false;
  }

  if (HAL_FDCAN_Start(driver.handle) != HAL_OK)
  {
    driver.stats.hal_errors++;
    return false;
  }
  return true;
}

bool CanDriver_Send(const EcuCanFrame *frame, TickType_t timeout)
{
  if ((frame == NULL) || (frame->dlc > 8U) || (driver.handle == NULL))
  {
    return false;
  }

  TickType_t start = xTaskGetTickCount();
  while (HAL_FDCAN_GetTxFifoFreeLevel(driver.handle) == 0U)
  {
    TickType_t elapsed = xTaskGetTickCount() - start;
    if (elapsed >= timeout)
    {
      driver.stats.tx_timeouts++;
      return false;
    }
    (void)ulTaskNotifyTake(pdTRUE, timeout - elapsed);
  }

  FDCAN_TxHeaderTypeDef header = {0};
  header.Identifier = frame->identifier;
  header.IdType = frame->extended ? FDCAN_EXTENDED_ID : FDCAN_STANDARD_ID;
  header.TxFrameType = FDCAN_DATA_FRAME;
  header.DataLength = frame->dlc;
  header.ErrorStateIndicator = FDCAN_ESI_ACTIVE;
  header.BitRateSwitch = FDCAN_BRS_OFF;
  header.FDFormat = FDCAN_CLASSIC_CAN;
  header.TxEventFifoControl = FDCAN_STORE_TX_EVENTS;
  header.MessageMarker = (uint32_t)(driver.stats.tx_frames & 0xFFU);

  if (HAL_FDCAN_AddMessageToTxFifoQ(driver.handle, &header,
                                    (uint8_t *)frame->data) != HAL_OK)
  {
    driver.stats.hal_errors++;
    return false;
  }
  driver.stats.tx_frames++;
  return true;
}

void CanDriver_GetStats(CanDriverStats *stats)
{
  taskENTER_CRITICAL();
  memcpy(stats, (const void *)&driver.stats, sizeof(*stats));
  taskEXIT_CRITICAL();
}

void CanDriver_GetBusState(CanDriverBusState *state)
{
  FDCAN_GlobalTypeDef *can = driver.handle->Instance;
  uint32_t ecr = can->ECR;
  uint32_t psr = can->PSR;
  state->tx_error_counter = (uint8_t)((ecr & FDCAN_ECR_TEC) >> FDCAN_ECR_TEC_Pos);
  state->rx_error_counter = (uint8_t)((ecr & FDCAN_ECR_REC) >> FDCAN_ECR_REC_Pos);
  state->last_error_code = (uint8_t)((psr & FDCAN_PSR_LEC) >> FDCAN_PSR_LEC_Pos);
  state->error_passive = (psr & FDCAN_PSR_EP) != 0U;
  state->bus_off = (psr & FDCAN_PSR_BO) != 0U;
}

bool CanDriver_IsBusOff(void)
{
  return driver.bus_off;
}

bool CanDriver_ServiceBusOff(TickType_t min_hold)
{
  if (!driver.bus_off || (driver.handle == NULL))
  {
    return false;
  }

  FDCAN_GlobalTypeDef *can = driver.handle->Instance;
  if ((can->PSR & FDCAN_PSR_BO) == 0U)
  {
    /* Recovery sequence (128 x 11 recessive bits) finished. */
    taskENTER_CRITICAL();
    driver.bus_off = false;
    driver.stats.bus_off_recoveries++;
    taskEXIT_CRITICAL();
    (void)xEventGroupClearBits(driver.system_events, ECU_EVT_CAN_BUS_OFF);
    return false;
  }

  /* On bus-off the FDCAN sets CCCR.INIT and stays off the bus until software
   * clears it. Holding for min_hold keeps a faulty node from babbling. */
  if (((can->CCCR & FDCAN_CCCR_INIT) != 0U) &&
      ((xTaskGetTickCount() - driver.bus_off_tick) >= min_hold))
  {
    CLEAR_BIT(can->CCCR, FDCAN_CCCR_INIT);
  }
  return true;
}

void HAL_FDCAN_RxFifo0Callback(FDCAN_HandleTypeDef *handle, uint32_t interrupts)
{
  if ((handle != driver.handle) ||
      ((interrupts & (FDCAN_IT_RX_FIFO0_NEW_MESSAGE |
                      FDCAN_IT_RX_FIFO0_MESSAGE_LOST)) == 0U))
  {
    return;
  }

  BaseType_t higher_priority_woken = pdFALSE;
  HAL_GPIO_WritePin(TRACE_ISR_GPIO_Port, TRACE_ISR_Pin, GPIO_PIN_SET);

  if ((interrupts & FDCAN_IT_RX_FIFO0_MESSAGE_LOST) != 0U)
  {
    driver.stats.rx_hardware_losses++;
  }

  while (HAL_FDCAN_GetRxFifoFillLevel(handle, FDCAN_RX_FIFO0) > 0U)
  {
    FDCAN_RxHeaderTypeDef header;
    EcuCanFrame frame;
    memset(&frame, 0, sizeof(frame));
    if (HAL_FDCAN_GetRxMessage(handle, FDCAN_RX_FIFO0, &header,
                               frame.data) != HAL_OK)
    {
      driver.stats.hal_errors++;
      break;
    }
    frame.identifier = header.Identifier;
    frame.extended = header.IdType == FDCAN_EXTENDED_ID;
    frame.dlc = (uint8_t)header.DataLength;
    frame.timestamp_us = (uint32_t)__HAL_TIM_GET_COUNTER(&htim2);
    driver.stats.rx_frames++;

    uint32_t pgn = J1939_GetPgn(frame.identifier);
    if (frame.extended && ((pgn == J1939_PGN_HRW) ||
                           (pgn == J1939_PGN_EBC2)))
    {
      HAL_GPIO_WritePin(TRACE_E2E_GPIO_Port, TRACE_E2E_Pin, GPIO_PIN_SET);
    }

    if (xQueueSendFromISR(driver.receive_queue, &frame,
                          &higher_priority_woken) != pdPASS)
    {
      driver.stats.rx_queue_overruns++;
    }
  }

  HAL_GPIO_WritePin(TRACE_ISR_GPIO_Port, TRACE_ISR_Pin, GPIO_PIN_RESET);
  portYIELD_FROM_ISR(higher_priority_woken);
}

void HAL_FDCAN_TxBufferCompleteCallback(FDCAN_HandleTypeDef *handle,
                                        uint32_t buffer_indexes)
{
  (void)buffer_indexes;
  if ((handle == driver.handle) && (driver.tx_task != NULL))
  {
    BaseType_t higher_priority_woken = pdFALSE;
    vTaskNotifyGiveFromISR(driver.tx_task, &higher_priority_woken);
    portYIELD_FROM_ISR(higher_priority_woken);
  }
}

void HAL_FDCAN_ErrorStatusCallback(FDCAN_HandleTypeDef *handle,
                                   uint32_t error_status_interrupts)
{
  if (handle != driver.handle)
  {
    return;
  }

  BaseType_t higher_priority_woken = pdFALSE;
  /* BO/EP/EW flag a *change* of state (entering or leaving), so the actual
   * level is taken from PSR. Leaving bus-off is handled by tSafety. */
  if (((error_status_interrupts & FDCAN_IT_BUS_OFF) != 0U) &&
      ((handle->Instance->PSR & FDCAN_PSR_BO) != 0U) && !driver.bus_off)
  {
    driver.bus_off = true;
    driver.bus_off_tick = xTaskGetTickCountFromISR();
    driver.stats.bus_off_events++;
    if (driver.system_events != NULL)
    {
      (void)xEventGroupSetBitsFromISR(driver.system_events, ECU_EVT_CAN_BUS_OFF,
                                     &higher_priority_woken);
    }
  }
  if (driver.safety_task != NULL)
  {
    (void)xTaskNotifyFromISR(driver.safety_task, ECU_NOTIFY_CAN_ERROR,
                            eSetBits, &higher_priority_woken);
  }
  portYIELD_FROM_ISR(higher_priority_woken);
}

void HAL_FDCAN_ErrorCallback(FDCAN_HandleTypeDef *handle)
{
  if (handle == driver.handle)
  {
    driver.stats.hal_errors++;
  }
}

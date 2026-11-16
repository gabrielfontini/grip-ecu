#ifndef CAN_DRIVER_H
#define CAN_DRIVER_H

#include "ecu_types.h"
#include "stm32g4xx_hal.h"

#include "FreeRTOS.h"
#include "event_groups.h"
#include "queue.h"
#include "task.h"

typedef struct
{
  uint32_t rx_frames;
  uint32_t rx_queue_overruns;
  uint32_t rx_hardware_losses;
  uint32_t tx_frames;
  uint32_t tx_timeouts;
  uint32_t hal_errors;
  uint32_t bus_off_events;
  uint32_t bus_off_recoveries;
} CanDriverStats;

typedef struct
{
  uint8_t tx_error_counter;
  uint8_t rx_error_counter;
  uint8_t last_error_code;
  bool error_passive;
  bool bus_off;
} CanDriverBusState;

bool CanDriver_Init(FDCAN_HandleTypeDef *handle, QueueHandle_t receive_queue,
                    EventGroupHandle_t system_events);
void CanDriver_BindTasks(TaskHandle_t tx_task, TaskHandle_t safety_task);
bool CanDriver_Start(void);
bool CanDriver_Send(const EcuCanFrame *frame, TickType_t timeout);
void CanDriver_GetStats(CanDriverStats *stats);
void CanDriver_GetBusState(CanDriverBusState *state);
bool CanDriver_IsBusOff(void);

/* Called from task context (tSafety). Restarts the controller after a
 * bus-off once min_hold has elapsed and reports when the node is back
 * error-active. Returns true while the controller is still bus-off. */
bool CanDriver_ServiceBusOff(TickType_t min_hold);

#endif

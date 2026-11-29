#include "traction_ecu.h"

#include "can_driver.h"
#include "ecu_diag.h"
#include "hil_protocol.h"
#include "hil_uart_driver.h"
#include "j1939_codec.h"
#include "main.h"
#include "traction_control.h"

#include "FreeRTOS.h"
#include "event_groups.h"
#include "queue.h"
#include "semphr.h"
#include "stream_buffer.h"
#include "task.h"
#include "timers.h"

#include <string.h>

#define CAN_RX_QUEUE_LENGTH       32U
#define HIL_PLANT_QUEUE_LENGTH     4U
#define HIL_TX_QUEUE_LENGTH        8U
/* 230400 bit/s = 23 040 B/s; 20 ms without reading = 461 B -> 512 B. */
#define HIL_RX_STREAM_LENGTH     512U

#define ESTIMATOR_PERIOD_MS        5U
#define CONTROL_PERIOD_MS          5U
#define CAN_TX_PERIOD_MS          10U
#define SAFETY_PERIOD_MS          20U
#define HIL_CTRL_PERIOD_MS        10U
/* M3 (M2 feedback): tHilRx used to block on the stream buffer with a trigger
 * level of 1 byte, so it ran once per received byte (~3 400 jobs/s) while
 * the RTA assumed T = 10 ms. It is now periodic: every 10 ms it drains what
 * the LPUART ISR stored. T is exact, and the 512-byte stream buffer covers
 * the worst gap between two drains (T + R <= 20 ms -> 461 B at 230 400). */
#define HIL_RX_PERIOD_MS          10U
/* Upper bound on the bytes parsed per job, so C stays bounded even if the
 * line were saturated while the task was delayed. */
#define HIL_RX_MAX_BYTES_PER_JOB  HIL_RX_STREAM_LENGTH
/* tDiagnostics runs every 200 ms and sends ONE supervision message per job
 * (0x82, 0x83, 0x84, 0x85, 0x86, 0x89 in turn), so each goes out every
 * 1.2 s and tHilTx never has more than one 64-byte diagnostic frame ahead
 * of the 10 ms actuator frame (M1 RTA: tHilTx R = 24.4 ms > D with the
 * burst). */
#define DIAGNOSTICS_PERIOD_MS    200U
#define DIAGNOSTICS_SLOTS          6U
#define STATE_MUTEX_TIMEOUT_MS     1U

/* Fallback for bench work without a CAN link: wheel speeds, demand and
 * torque come from the HIL plant frame (0x01) instead of HRW/EEC1, and
 * tCanTx stops transmitting. Build with: make firmware WHEEL_SRC=hil */
#ifndef ECU_WHEEL_SOURCE_HIL
#define ECU_WHEEL_SOURCE_HIL       0
#endif

/* E9 (deliberate deadline miss): make firmware TEST=overrun. From 10 s after
 * boot, every 2 s tTractionCtrl keeps the CPU for 120 ms. It starves tCanTx,
 * so the plant sees the TSC1 late (> 15 ms) and then missing (> 100 ms). */
#ifndef ECU_TEST_OVERRUN
#define ECU_TEST_OVERRUN           0
#endif
#define TEST_OVERRUN_START_MS  10000U
#define TEST_OVERRUN_EVERY_MS   2000U
#define TEST_OVERRUN_BURN_MS     120U

#define WHEEL_DATA_TIMEOUT_MS     50U
#define ENGINE_DATA_TIMEOUT_MS   100U
#define HIL_DATA_TIMEOUT_MS      100U
#define SLIP_HOLD_TIME_MS        150U
#define BUTTON_DEBOUNCE_MS       100U
#define BUS_OFF_HOLD_MS          100U

#define PRIO_CAN_RX     (tskIDLE_PRIORITY + 10U)
#define PRIO_SAFETY     (tskIDLE_PRIORITY + 9U)
#define PRIO_ESTIMATOR  (tskIDLE_PRIORITY + 8U)
#define PRIO_CONTROL    (tskIDLE_PRIORITY + 7U)
#define PRIO_CAN_TX     (tskIDLE_PRIORITY + 6U)
#define PRIO_HIL_RX     (tskIDLE_PRIORITY + 5U)
#define PRIO_HIL_CTRL   (tskIDLE_PRIORITY + 4U)
#define PRIO_HIL_TX     (tskIDLE_PRIORITY + 3U)
#define PRIO_DIAG       (tskIDLE_PRIORITY + 1U)

typedef struct
{
  EcuPlantState raw;
  EcuPlantState estimated;
  TickType_t last_wheel_tick;
  TickType_t last_hrw_tick;
  TickType_t last_engine_tick;
  TickType_t last_hil_tick;
  uint32_t wheel_timestamp_us;
  bool wheel_pending_e2e;
  bool hrw_seen;
  bool wheel_valid;
  bool engine_valid;
  bool hil_seen;
} SharedVehicleState;

typedef struct __attribute__((packed))
{
  uint32_t uptime_ms;
  uint32_t system_flags;
  uint32_t free_heap_bytes;
  uint32_t minimum_free_heap_bytes;
  uint32_t can_rx_frames;
  uint32_t can_rx_losses;
  uint32_t can_tx_frames;
  uint32_t can_tx_timeouts;
  uint32_t button_latency_us_max;
  uint16_t control_wcet_us;
  uint16_t estimator_wcet_us;
  uint16_t stack_high_water[ECU_TASK_COUNT];
  uint16_t hil_message_losses;
  uint16_t hil_uart_dropped_bytes;
  uint16_t hil_uart_tx_timeouts;
} EcuDiagnosticPayload;

_Static_assert(sizeof(EcuDiagnosticPayload) == 64U,
               "HIL diagnostic payload layout changed");

typedef struct __attribute__((packed))
{
  uint16_t wcet_us[ECU_TASK_COUNT];
  uint16_t release_jitter_us[ECU_TASK_COUNT];
  uint32_t e2e_latency_us_max;
  uint32_t e2e_latency_us_last;
  uint32_t can_bus_off_events;
  uint32_t can_bus_off_recoveries;
  uint8_t can_tx_error_counter;
  uint8_t can_rx_error_counter;
  uint8_t can_last_error_code;
  uint8_t can_state_flags;
  uint32_t control_activations;
  uint32_t control_deadline_misses;
} EcuTimingPayload;

_Static_assert(sizeof(EcuTimingPayload) == 64U,
               "HIL timing payload layout changed");

/* FreeRTOS run-time statistics (TIM2, 1 MHz) over the last diagnostics
 * window, in per mille of CPU time. */
/* 0x85: measured execution and response times (M2). */
typedef struct __attribute__((packed))
{
  uint16_t exec_max_01us[ECU_TASK_COUNT];   /* C max, 0.1 us, preemption excluded */
  uint16_t exec_avg_01us[ECU_TASK_COUNT];   /* C mean, 0.1 us */
  uint16_t response_max_us[ECU_TASK_COUNT]; /* R max from release, us */
  uint16_t scheduler_lock_max_01us;         /* uxTaskGetSystemState */
  uint16_t button_edges;                    /* B1 ISR notifications (with bounce) */
  uint16_t button_accepted;                 /* after the 100 ms debounce */
} EcuExecPayload;

_Static_assert(sizeof(EcuExecPayload) == 60U,
               "HIL exec payload layout changed");

/* 0x86: sample counts and state_mutex blocking (M2). */
typedef struct __attribute__((packed))
{
  uint32_t activations[ECU_TASK_COUNT];
  uint16_t mutex_hold_max_01us[ECU_TASK_COUNT]; /* longest critical section */
  uint8_t mutex_wait_max_us[ECU_TASK_COUNT];    /* longest wait to take it */
  uint8_t mutex_timeouts;
} EcuCountersPayload;

_Static_assert(sizeof(EcuCountersPayload) == 64U,
               "HIL counters payload layout changed");

/* 0x89: ISR execution times (DWT, M3) and build identification. */
typedef struct __attribute__((packed))
{
  uint16_t isr_max_01us[ECU_ISR_COUNT];  /* longest handler, 0.1 us */
  uint32_t isr_count[ECU_ISR_COUNT];     /* handler entries */
  uint16_t hil_rx_bytes_max;             /* most bytes drained by one tHilRx job */
  uint32_t hil_rx_frames_ok;             /* tHilRx parser: valid frames */
  uint16_t hil_rx_crc_errors;            /* tHilRx parser: CRC rejected */
  uint16_t hil_rx_header_errors;         /* tHilRx parser: bad version/length */
  uint8_t build_flags;                   /* bit0 optimised (-O1+), bit1 TEST=overrun,
                                            bit2 WHEEL_SRC=hil */
  uint8_t reserved;
} EcuIsrPayload;

_Static_assert(sizeof(EcuIsrPayload) == 42U,
               "HIL ISR payload layout changed");

typedef struct __attribute__((packed))
{
  uint32_t window_us;
  uint16_t task_permille[ECU_TASK_COUNT];
  uint16_t idle_permille;
  uint16_t timer_task_permille;
  uint16_t other_permille;
  uint16_t kernel_task_count;
} EcuRuntimePayload;

_Static_assert(sizeof(EcuRuntimePayload) == 30U,
               "HIL runtime payload layout changed");

#define RUNTIME_SLOTS (ECU_TASK_COUNT + 3U)   /* + idle, timer, other */
#define RUNTIME_STATUS_CAPACITY (ECU_TASK_COUNT + 6U)

typedef struct
{
  QueueHandle_t can_rx_queue;
  QueueHandle_t control_mailbox;
  QueueHandle_t hil_control_mailbox;
  QueueHandle_t hil_plant_queue;
  QueueHandle_t hil_tx_queue;
  StreamBufferHandle_t hil_rx_stream;
  SemaphoreHandle_t state_mutex;
  EventGroupHandle_t events;
  TimerHandle_t slip_hold_timer;

  TaskHandle_t tasks[ECU_TASK_COUNT];
  SharedVehicleState vehicle;
  EcuControlOutput last_control;
  TractionController controller;
  volatile uint32_t button_isr_timestamp_us;
  volatile uint32_t button_edges;
  uint32_t button_accepted;
  uint32_t button_latency_us_max;
  uint32_t lock_wait_cycles[ECU_TASK_COUNT];
  uint32_t lock_taken_cycles[ECU_TASK_COUNT];
  uint32_t mutex_timeouts;
  uint32_t e2e_latency_us_max;
  uint32_t e2e_latency_us_last;
  uint32_t control_deadline_misses;
  uint32_t hil_message_losses;
  uint32_t hil_rx_bytes_max;
  uint32_t hil_rx_frames_ok;
  uint32_t hil_rx_crc_errors;
  uint32_t hil_rx_header_errors;
  uint32_t hil_sequence;
  volatile EcuPanicReason panic_reason;
} TractionEcuContext;

static TractionEcuContext ecu;

static void CanRxTask(void *argument);
static void EstimatorTask(void *argument);
static void ControlTask(void *argument);
static void CanTxTask(void *argument);
static void SafetyTask(void *argument);
static void DiagnosticsTask(void *argument);
static void HilRxTask(void *argument);
static void HilControlTask(void *argument);
static void HilTxTask(void *argument);
static void SlipHoldTimerCallback(TimerHandle_t timer);
static void build_runtime_payload(EcuRuntimePayload *payload);

static uint16_t sat16(uint32_t value)
{
  return (value > 0xFFFFU) ? 0xFFFFU : (uint16_t)value;
}

/* Cycles -> 0.1 us, saturated. */
static uint16_t cycles_to_01us(uint32_t cycles)
{
  return sat16((uint32_t)(((uint64_t)cycles * 10U) /
                          (SystemCoreClock / 1000000U)));
}

/* state_mutex with instrumentation: wait to obtain it and time held (DWT).
 * Each task only touches its own slot, so no extra locking is needed. */
static bool state_lock(EcuTaskId task)
{
  uint32_t t0 = EcuDiag_CycleNow();
  bool ok = xSemaphoreTake(ecu.state_mutex,
                           pdMS_TO_TICKS(STATE_MUTEX_TIMEOUT_MS)) == pdPASS;
  uint32_t t1 = EcuDiag_CycleNow();
  ecu.lock_wait_cycles[task] = t1 - t0;
  ecu.lock_taken_cycles[task] = t1;
  if (!ok)
  {
    ecu.mutex_timeouts++;
    EcuDiag_RecordMutex(task, t1 - t0, 0U);
  }
  return ok;
}

static void state_unlock(EcuTaskId task)
{
  uint32_t hold = EcuDiag_CycleNow() - ecu.lock_taken_cycles[task];
  xSemaphoreGive(ecu.state_mutex);
  EcuDiag_RecordMutex(task, ecu.lock_wait_cycles[task], hold);
}

static bool create_task(TaskFunction_t entry, const char *name,
                        uint16_t stack_words, UBaseType_t priority,
                        EcuTaskId id)
{
  return xTaskCreate(entry, name, stack_words, NULL, priority,
                     &ecu.tasks[id]) == pdPASS;
}

static void queue_hil_message(const HilMessage *message)
{
  if (xQueueSend(ecu.hil_tx_queue, message, 0U) != pdPASS)
  {
    HilMessage discarded;
    (void)xQueueReceive(ecu.hil_tx_queue, &discarded, 0U);
    (void)xQueueSend(ecu.hil_tx_queue, message, 0U);
    ecu.hil_message_losses++;
  }
}

bool TractionEcu_Create(FDCAN_HandleTypeDef *can_handle)
{
  memset(&ecu, 0, sizeof(ecu));
  EcuDiag_InitCycleCounter();

  ecu.can_rx_queue = xQueueCreate(CAN_RX_QUEUE_LENGTH, sizeof(EcuCanFrame));
  ecu.control_mailbox = xQueueCreate(1U, sizeof(EcuControlOutput));
  ecu.hil_control_mailbox = xQueueCreate(1U, sizeof(EcuControlOutput));
  ecu.hil_plant_queue = xQueueCreate(HIL_PLANT_QUEUE_LENGTH, sizeof(EcuPlantState));
  ecu.hil_tx_queue = xQueueCreate(HIL_TX_QUEUE_LENGTH, sizeof(HilMessage));
  ecu.hil_rx_stream = xStreamBufferCreate(HIL_RX_STREAM_LENGTH, 1U);
  ecu.state_mutex = xSemaphoreCreateMutex();
  ecu.events = xEventGroupCreate();
  ecu.slip_hold_timer = xTimerCreate("tmSlipHold",
                                     pdMS_TO_TICKS(SLIP_HOLD_TIME_MS),
                                     pdFALSE, NULL,
                                     SlipHoldTimerCallback);

  if ((ecu.can_rx_queue == NULL) || (ecu.control_mailbox == NULL) ||
      (ecu.hil_control_mailbox == NULL) || (ecu.hil_plant_queue == NULL) ||
      (ecu.hil_tx_queue == NULL) || (ecu.hil_rx_stream == NULL) ||
      (ecu.state_mutex == NULL) || (ecu.events == NULL) ||
      (ecu.slip_hold_timer == NULL))
  {
    ecu.panic_reason = ECU_PANIC_OBJECT_CREATE;
    return false;
  }

  TractionControl_Init(&ecu.controller, NULL);
  ecu.vehicle.raw.driver_demand_pct = 100.0F;
  ecu.vehicle.estimated.driver_demand_pct = 100.0F;
  ecu.vehicle.raw.road_friction = 1.0F;
  ecu.last_control.failsafe_active = true;
  ecu.last_control.intervention_active = true;

  bool tasks_ok =
      create_task(CanRxTask, "tCanRx", 192U, PRIO_CAN_RX, ECU_TASK_CAN_RX) &&
      create_task(EstimatorTask, "tEstimator", 192U, PRIO_ESTIMATOR, ECU_TASK_ESTIMATOR) &&
      create_task(ControlTask, "tTractionCtrl", 256U, PRIO_CONTROL, ECU_TASK_CONTROL) &&
      create_task(CanTxTask, "tCanTx", 192U, PRIO_CAN_TX, ECU_TASK_CAN_TX) &&
      create_task(SafetyTask, "tSafety", 192U, PRIO_SAFETY, ECU_TASK_SAFETY) &&
      create_task(DiagnosticsTask, "tDiagnostics", 256U, PRIO_DIAG, ECU_TASK_DIAGNOSTICS) &&
      create_task(HilRxTask, "tHilRx", 256U, PRIO_HIL_RX, ECU_TASK_HIL_RX) &&
      create_task(HilControlTask, "tHilCtrl", 192U, PRIO_HIL_CTRL, ECU_TASK_HIL_CTRL) &&
      create_task(HilTxTask, "tHilTx", 192U, PRIO_HIL_TX, ECU_TASK_HIL_TX);

  if (!tasks_ok || !CanDriver_Init(can_handle, ecu.can_rx_queue, ecu.events))
  {
    ecu.panic_reason = ECU_PANIC_OBJECT_CREATE;
    return false;
  }
  for (uint32_t i = 0U; i < ECU_TASK_COUNT; ++i)
  {
    EcuDiag_RegisterTask((EcuTaskId)i, ecu.tasks[i]);
  }

  CanDriver_BindTasks(ecu.tasks[ECU_TASK_CAN_TX], ecu.tasks[ECU_TASK_SAFETY]);
  return true;
}

bool TractionEcu_Start(UART_HandleTypeDef *hil_uart_handle)
{
  if (!HilUart_Init(hil_uart_handle, ecu.hil_rx_stream))
  {
    ecu.panic_reason = ECU_PANIC_UART_INIT;
    return false;
  }
  HilUart_BindTxTask(ecu.tasks[ECU_TASK_HIL_TX]);

  if (!CanDriver_Start())
  {
    ecu.panic_reason = ECU_PANIC_CAN_INIT;
    return false;
  }
  if (!HilUart_Start())
  {
    ecu.panic_reason = ECU_PANIC_UART_INIT;
    return false;
  }
  return true;
}

static void CanRxTask(void *argument)
{
  (void)argument;
  EcuCanFrame frame;
  for (;;)
  {
    if (xQueueReceive(ecu.can_rx_queue, &frame, portMAX_DELAY) == pdPASS)
    {
      uint32_t start = EcuDiag_Begin(ECU_TASK_CAN_RX);
      /* Released by the FDCAN ISR that queued the frame. */
      EcuDiag_SetReleaseUs(ECU_TASK_CAN_RX, frame.timestamp_us);
      J1939WheelSpeed wheel;
      J1939EngineState engine;
      bool is_hrw = J1939_DecodeHrw(&frame, &wheel);
      bool is_ebc2 = !is_hrw && J1939_DecodeEbc2(&frame, &wheel);
#if ECU_WHEEL_SOURCE_HIL
      is_hrw = false;     /* wheel speeds come from the HIL plant frame */
      is_ebc2 = false;
#endif
      if (is_hrw || is_ebc2)
      {
        if (state_lock(ECU_TASK_CAN_RX))
        {
          TickType_t now = xTaskGetTickCount();
          /* EBC2 relative speeds saturate at +/-7.8 km/h, so it only feeds
           * the controller as a fallback while HRW is missing. */
          bool hrw_fresh = ecu.vehicle.hrw_seen &&
                           ((now - ecu.vehicle.last_hrw_tick) <=
                            pdMS_TO_TICKS(WHEEL_DATA_TIMEOUT_MS));
          if (is_hrw || !hrw_fresh)
          {
            ecu.vehicle.raw.vehicle_speed_mps = wheel.reference_speed_mps;
            ecu.vehicle.raw.driven_wheel_speed_mps = wheel.driven_wheel_speed_mps;
            ecu.vehicle.last_wheel_tick = now;
            ecu.vehicle.wheel_timestamp_us = frame.timestamp_us;
            ecu.vehicle.wheel_pending_e2e = true;
            ecu.vehicle.wheel_valid = true;
            ecu.vehicle.raw.sequence++;
          }
          if (is_hrw)
          {
            ecu.vehicle.last_hrw_tick = now;
            ecu.vehicle.hrw_seen = true;
          }
          state_unlock(ECU_TASK_CAN_RX);
        }
        xEventGroupSetBits(ecu.events, ECU_EVT_CAN_ONLINE);
      }
      else if (!ECU_WHEEL_SOURCE_HIL && J1939_DecodeEec1(&frame, &engine))
      {
        if (state_lock(ECU_TASK_CAN_RX))
        {
          ecu.vehicle.raw.driver_demand_pct = engine.driver_demand_pct;
          ecu.vehicle.raw.engine_torque_pct = engine.actual_torque_pct;
          ecu.vehicle.last_engine_tick = xTaskGetTickCount();
          ecu.vehicle.engine_valid = true;
          state_unlock(ECU_TASK_CAN_RX);
        }
      }
      EcuDiag_RecordExecution(ECU_TASK_CAN_RX, start);
    }
  }
}

static void EstimatorTask(void *argument)
{
  (void)argument;
  TickType_t last_release = xTaskGetTickCount();
  const TickType_t period = pdMS_TO_TICKS(ESTIMATOR_PERIOD_MS);
  for (;;)
  {
    vTaskDelayUntil(&last_release, period);
    EcuDiag_RecordRelease(ECU_TASK_ESTIMATOR, ESTIMATOR_PERIOD_MS * 1000U,
                          last_release);
    uint32_t start = EcuDiag_Begin(ECU_TASK_ESTIMATOR);

    if (state_lock(ECU_TASK_ESTIMATOR))
    {
      const float alpha = 0.35F;
      ecu.vehicle.estimated.vehicle_speed_mps += alpha *
          (ecu.vehicle.raw.vehicle_speed_mps - ecu.vehicle.estimated.vehicle_speed_mps);
      ecu.vehicle.estimated.driven_wheel_speed_mps += alpha *
          (ecu.vehicle.raw.driven_wheel_speed_mps -
           ecu.vehicle.estimated.driven_wheel_speed_mps);
      ecu.vehicle.estimated.driver_demand_pct = ecu.vehicle.raw.driver_demand_pct;
      ecu.vehicle.estimated.engine_torque_pct = ecu.vehicle.raw.engine_torque_pct;
      ecu.vehicle.estimated.road_friction = ecu.vehicle.raw.road_friction;
      ecu.vehicle.estimated.flags = ecu.vehicle.raw.flags;
      ecu.vehicle.estimated.sequence = ecu.vehicle.raw.sequence;
      state_unlock(ECU_TASK_ESTIMATOR);
    }
    EcuDiag_RecordExecution(ECU_TASK_ESTIMATOR, start);
  }
}

static void ControlTask(void *argument)
{
  (void)argument;
  TickType_t last_release = xTaskGetTickCount();
  const TickType_t period = pdMS_TO_TICKS(CONTROL_PERIOD_MS);
  for (;;)
  {
    vTaskDelayUntil(&last_release, period);
    EcuDiag_RecordRelease(ECU_TASK_CONTROL, CONTROL_PERIOD_MS * 1000U,
                          last_release);
    uint32_t start = EcuDiag_Begin(ECU_TASK_CONTROL);
    uint32_t release_us = EcuDiag_NowUs();
    HAL_GPIO_WritePin(TRACE_CTRL_GPIO_Port, TRACE_CTRL_Pin, GPIO_PIN_SET);

    EcuPlantState state = {0};
    bool wheel_valid = false;
    bool measure_e2e = false;
    uint32_t wheel_timestamp_us = 0U;
    TickType_t wheel_tick = 0U;
    if (state_lock(ECU_TASK_CONTROL))
    {
      state = ecu.vehicle.estimated;
      wheel_valid = ecu.vehicle.wheel_valid;
      wheel_tick = ecu.vehicle.last_wheel_tick;
      measure_e2e = ecu.vehicle.wheel_pending_e2e;
      wheel_timestamp_us = ecu.vehicle.wheel_timestamp_us;
      ecu.vehicle.wheel_pending_e2e = false;
      state_unlock(ECU_TASK_CONTROL);
    }

    EventBits_t bits = xEventGroupGetBits(ecu.events);
    TickType_t wheel_age = xTaskGetTickCount() - wheel_tick;
    TractionControlInput input = {
      .vehicle_speed_mps = state.vehicle_speed_mps,
      .driven_wheel_speed_mps = state.driven_wheel_speed_mps,
      .driver_demand_pct = state.driver_demand_pct,
      .data_valid = wheel_valid &&
                    (wheel_age <= pdMS_TO_TICKS(WHEEL_DATA_TIMEOUT_MS)),
      .force_failsafe = (bits & (ECU_EVT_MANUAL_INHIBIT |
                                 ECU_EVT_CAN_BUS_OFF)) != 0U,
      .hold_intervention = (bits & ECU_EVT_SLIP_HOLD) != 0U
    };

    TractionControl_Step(&ecu.controller, &input,
                         (float)CONTROL_PERIOD_MS / 1000.0F,
                         &ecu.last_control);
    ecu.last_control.input_sequence = state.sequence;

    if (ecu.last_control.slip_ratio >= ecu.controller.config.slip_engage)
    {
      xEventGroupSetBits(ecu.events, ECU_EVT_SLIP_HOLD);
      (void)xTimerReset(ecu.slip_hold_timer, 0U);
    }
    if (ecu.last_control.intervention_active)
    {
      xEventGroupSetBits(ecu.events, ECU_EVT_TC_ACTIVE);
    }
    else
    {
      xEventGroupClearBits(ecu.events, ECU_EVT_TC_ACTIVE);
    }

#if ECU_TEST_OVERRUN
    {
      /* Deliberate fault for E9 only (never in the normal build). */
      uint32_t uptime_ms = xTaskGetTickCount() * portTICK_PERIOD_MS;
      if ((uptime_ms >= TEST_OVERRUN_START_MS) &&
          ((uptime_ms % TEST_OVERRUN_EVERY_MS) < CONTROL_PERIOD_MS))
      {
        uint32_t burn_start = EcuDiag_CycleNow();
        while ((EcuDiag_CycleNow() - burn_start) <
               (SystemCoreClock / 1000U) * TEST_OVERRUN_BURN_MS)
        {
        }
      }
    }
#endif
    (void)xQueueOverwrite(ecu.control_mailbox, &ecu.last_control);
    (void)xQueueOverwrite(ecu.hil_control_mailbox, &ecu.last_control);
    HAL_GPIO_WritePin(TRACE_E2E_GPIO_Port, TRACE_E2E_Pin, GPIO_PIN_RESET);
    HAL_GPIO_WritePin(TRACE_CTRL_GPIO_Port, TRACE_CTRL_Pin, GPIO_PIN_RESET);

    uint32_t done_us = EcuDiag_NowUs();
    if (measure_e2e)
    {
      /* Wheel-speed frame timestamped in the FDCAN ISR -> command ready. */
      ecu.e2e_latency_us_last = done_us - wheel_timestamp_us;
      if (ecu.e2e_latency_us_last > ecu.e2e_latency_us_max)
      {
        ecu.e2e_latency_us_max = ecu.e2e_latency_us_last;
      }
    }
    if ((done_us - release_us) > (CONTROL_PERIOD_MS * 1000U))
    {
      ecu.control_deadline_misses++;
    }
    EcuDiag_RecordExecution(ECU_TASK_CONTROL, start);
  }
}

static void CanTxTask(void *argument)
{
  (void)argument;
  TickType_t last_release = xTaskGetTickCount();
  const TickType_t period = pdMS_TO_TICKS(CAN_TX_PERIOD_MS);
  uint32_t status_divider = 0U;
  EcuControlOutput control = {
    .torque_limit_pct = 0.0F,
    .intervention_active = true,
    .failsafe_active = true
  };

  for (;;)
  {
    vTaskDelayUntil(&last_release, period);
    EcuDiag_RecordRelease(ECU_TASK_CAN_TX, CAN_TX_PERIOD_MS * 1000U,
                          last_release);
    uint32_t start = EcuDiag_Begin(ECU_TASK_CAN_TX);
    (void)xQueuePeek(ecu.control_mailbox, &control, 0U);

    EcuCanFrame frame;
    bool enable = control.intervention_active || control.failsafe_active;
    J1939_EncodeTsc1(control.torque_limit_pct, enable, &frame);
#if !ECU_WHEEL_SOURCE_HIL
    (void)CanDriver_Send(&frame, pdMS_TO_TICKS(2U));
#endif

    if (++status_divider >= 10U)
    {
      status_divider = 0U;
      J1939_EncodeTractionStatus(&control,
                                 xEventGroupGetBits(ecu.events), &frame);
#if !ECU_WHEEL_SOURCE_HIL
      (void)CanDriver_Send(&frame, pdMS_TO_TICKS(2U));
#endif
    }
    EcuDiag_RecordExecution(ECU_TASK_CAN_TX, start);
  }
}

static void SafetyTask(void *argument)
{
  (void)argument;
  TickType_t last_button_tick = 0U;
  for (;;)
  {
    uint32_t notifications = 0U;
    (void)xTaskNotifyWait(0U, UINT32_MAX, &notifications,
                          pdMS_TO_TICKS(SAFETY_PERIOD_MS));
    uint32_t start = EcuDiag_Begin(ECU_TASK_SAFETY);
    TickType_t now = xTaskGetTickCount();

    if ((notifications & ECU_NOTIFY_BUTTON) != 0U)
    {
      /* Response time of the sporadic B1 event: from the EXTI ISR. */
      EcuDiag_SetReleaseUs(ECU_TASK_SAFETY, ecu.button_isr_timestamp_us);
      if ((now - last_button_tick) >= pdMS_TO_TICKS(BUTTON_DEBOUNCE_MS))
      {
        last_button_tick = now;
        ecu.button_accepted++;
        EventBits_t bits = xEventGroupGetBits(ecu.events);
        if ((bits & ECU_EVT_MANUAL_INHIBIT) != 0U)
        {
          xEventGroupClearBits(ecu.events, ECU_EVT_MANUAL_INHIBIT);
        }
        else
        {
          xEventGroupSetBits(ecu.events, ECU_EVT_MANUAL_INHIBIT);
        }
        uint32_t latency = EcuDiag_NowUs() - ecu.button_isr_timestamp_us;
        if (latency > ecu.button_latency_us_max)
        {
          ecu.button_latency_us_max = latency;
        }
      }
    }

    bool wheel_stale;
    if (state_lock(ECU_TASK_SAFETY))
    {
      wheel_stale = !ecu.vehicle.wheel_valid ||
                    ((now - ecu.vehicle.last_wheel_tick) >
                     pdMS_TO_TICKS(WHEEL_DATA_TIMEOUT_MS));
      if (ecu.vehicle.engine_valid &&
          ((now - ecu.vehicle.last_engine_tick) >
           pdMS_TO_TICKS(ENGINE_DATA_TIMEOUT_MS)))
      {
        ecu.vehicle.engine_valid = false;
      }
      if (ecu.vehicle.hil_seen &&
          ((now - ecu.vehicle.last_hil_tick) >
           pdMS_TO_TICKS(HIL_DATA_TIMEOUT_MS)))
      {
        xEventGroupClearBits(ecu.events, ECU_EVT_HIL_ONLINE);
      }
      state_unlock(ECU_TASK_SAFETY);
    }
    else
    {
      wheel_stale = true;
    }

    /* Bus-off: torque stays at the safe 0% (force_failsafe) until the
     * controller has been held off-bus and has rejoined error-active. */
    (void)CanDriver_ServiceBusOff(pdMS_TO_TICKS(BUS_OFF_HOLD_MS));

    if (wheel_stale)
    {
      xEventGroupSetBits(ecu.events, ECU_EVT_SENSOR_STALE);
    }
    else
    {
      xEventGroupClearBits(ecu.events, ECU_EVT_SENSOR_STALE);
    }
    EcuDiag_RecordExecution(ECU_TASK_SAFETY, start);
  }
}

static void send_diagnostics(const EcuTaskMetric *metrics)
{
  CanDriverStats can_stats;
  CanDriver_GetStats(&can_stats);
  HilUartStats uart_stats;
  HilUart_GetStats(&uart_stats);

  EcuDiagnosticPayload payload = {0};
  payload.uptime_ms = xTaskGetTickCount() * portTICK_PERIOD_MS;
  payload.system_flags = xEventGroupGetBits(ecu.events);
  payload.free_heap_bytes = xPortGetFreeHeapSize();
  payload.minimum_free_heap_bytes = xPortGetMinimumEverFreeHeapSize();
  payload.can_rx_frames = can_stats.rx_frames;
  payload.can_rx_losses = can_stats.rx_queue_overruns +
                          can_stats.rx_hardware_losses;
  payload.can_tx_frames = can_stats.tx_frames;
  payload.can_tx_timeouts = can_stats.tx_timeouts;
  payload.button_latency_us_max = ecu.button_latency_us_max;
  payload.control_wcet_us =
      sat16(EcuDiag_CyclesToUs(metrics[ECU_TASK_CONTROL].wcet_cycles));
  payload.estimator_wcet_us =
      sat16(EcuDiag_CyclesToUs(metrics[ECU_TASK_ESTIMATOR].wcet_cycles));
  for (uint32_t i = 0U; i < ECU_TASK_COUNT; ++i)
  {
    payload.stack_high_water[i] = sat16(metrics[i].stack_high_water_words);
  }
  payload.hil_message_losses = sat16(ecu.hil_message_losses);
  payload.hil_uart_dropped_bytes = sat16(uart_stats.rx_dropped_bytes);
  payload.hil_uart_tx_timeouts = sat16(uart_stats.tx_timeouts);

  HilMessage message = {
    .type = HIL_MSG_DIAGNOSTICS,
    .sequence = (uint8_t)(ecu.hil_sequence++ & 0xFFU),
    .length = sizeof(payload)
  };
  memcpy(message.payload, &payload, sizeof(payload));
  queue_hil_message(&message);
}

static void send_timing(const EcuTaskMetric *metrics)
{
  CanDriverStats can_stats;
  CanDriver_GetStats(&can_stats);
  CanDriverBusState bus;
  CanDriver_GetBusState(&bus);

  EcuTimingPayload timing = {0};
  for (uint32_t i = 0U; i < ECU_TASK_COUNT; ++i)
  {
    timing.wcet_us[i] = sat16(EcuDiag_CyclesToUs(metrics[i].wcet_cycles));
    timing.release_jitter_us[i] = sat16(metrics[i].max_release_jitter_us);
  }
  timing.e2e_latency_us_max = ecu.e2e_latency_us_max;
  timing.e2e_latency_us_last = ecu.e2e_latency_us_last;
  timing.can_bus_off_events = can_stats.bus_off_events;
  timing.can_bus_off_recoveries = can_stats.bus_off_recoveries;
  timing.can_tx_error_counter = bus.tx_error_counter;
  timing.can_rx_error_counter = bus.rx_error_counter;
  timing.can_last_error_code = bus.last_error_code;
  timing.can_state_flags = (uint8_t)((bus.error_passive ? 0x01U : 0x00U) |
                                     (bus.bus_off ? 0x02U : 0x00U));
  timing.control_activations = metrics[ECU_TASK_CONTROL].activations;
  timing.control_deadline_misses = ecu.control_deadline_misses;

  HilMessage message = {
    .type = HIL_MSG_TIMING,
    .sequence = (uint8_t)(ecu.hil_sequence++ & 0xFFU),
    .length = sizeof(timing)
  };
  memcpy(message.payload, &timing, sizeof(timing));
  queue_hil_message(&message);
}

static void send_runtime(void)
{
  EcuRuntimePayload runtime;
  build_runtime_payload(&runtime);
  HilMessage message = {
    .type = HIL_MSG_RUNTIME,
    .sequence = (uint8_t)(ecu.hil_sequence++ & 0xFFU),
    .length = sizeof(runtime)
  };
  memcpy(message.payload, &runtime, sizeof(runtime));
  queue_hil_message(&message);
}

static void send_exec(const EcuTaskMetric *metrics)
{
  EcuExecPayload exec = {0};
  for (uint32_t i = 0U; i < ECU_TASK_COUNT; ++i)
  {
    uint32_t mean = (metrics[i].activations == 0U) ? 0U :
        (uint32_t)(metrics[i].exec_sum_cycles / metrics[i].activations);
    exec.exec_max_01us[i] = cycles_to_01us(metrics[i].exec_max_cycles);
    exec.exec_avg_01us[i] = cycles_to_01us(mean);
    exec.response_max_us[i] = sat16(metrics[i].response_max_us);
  }
  exec.scheduler_lock_max_01us =
      cycles_to_01us(EcuDiag_SchedulerLockMaxCycles());
  exec.button_edges = sat16(ecu.button_edges);
  exec.button_accepted = sat16(ecu.button_accepted);

  HilMessage message = {
    .type = HIL_MSG_EXEC,
    .sequence = (uint8_t)(ecu.hil_sequence++ & 0xFFU),
    .length = sizeof(exec)
  };
  memcpy(message.payload, &exec, sizeof(exec));
  queue_hil_message(&message);
}

static void send_counters(const EcuTaskMetric *metrics)
{
  EcuCountersPayload counters = {0};
  for (uint32_t i = 0U; i < ECU_TASK_COUNT; ++i)
  {
    uint32_t wait_us = EcuDiag_CyclesToUs(metrics[i].mutex_wait_max_cycles);
    counters.activations[i] = metrics[i].activations;
    counters.mutex_hold_max_01us[i] =
        cycles_to_01us(metrics[i].mutex_hold_max_cycles);
    counters.mutex_wait_max_us[i] = (wait_us > 0xFFU) ? 0xFFU : (uint8_t)wait_us;
  }
  counters.mutex_timeouts =
      (ecu.mutex_timeouts > 0xFFU) ? 0xFFU : (uint8_t)ecu.mutex_timeouts;

  HilMessage message = {
    .type = HIL_MSG_EXEC_COUNTERS,
    .sequence = (uint8_t)(ecu.hil_sequence++ & 0xFFU),
    .length = sizeof(counters)
  };
  memcpy(message.payload, &counters, sizeof(counters));
  queue_hil_message(&message);
}

static void send_isr_timing(void)
{
  static EcuIsrMetric isr[ECU_ISR_COUNT];
  EcuDiag_CopyIsrMetrics(isr);
  EcuIsrPayload payload = {0};
  for (uint32_t i = 0U; i < ECU_ISR_COUNT; ++i)
  {
    payload.isr_max_01us[i] = cycles_to_01us(isr[i].max_cycles);
    payload.isr_count[i] = isr[i].count;
  }
  payload.hil_rx_bytes_max = sat16(ecu.hil_rx_bytes_max);
  payload.hil_rx_frames_ok = ecu.hil_rx_frames_ok;
  payload.hil_rx_crc_errors = sat16(ecu.hil_rx_crc_errors);
  payload.hil_rx_header_errors = sat16(ecu.hil_rx_header_errors);
#if defined(__OPTIMIZE__)
  payload.build_flags |= 0x01U;
#endif
#if ECU_TEST_OVERRUN
  payload.build_flags |= 0x02U;
#endif
#if ECU_WHEEL_SOURCE_HIL
  payload.build_flags |= 0x04U;
#endif

  HilMessage message = {
    .type = HIL_MSG_ISR_TIMING,
    .sequence = (uint8_t)(ecu.hil_sequence++ & 0xFFU),
    .length = sizeof(payload)
  };
  memcpy(message.payload, &payload, sizeof(payload));
  queue_hil_message(&message);
}

static void update_led(void)
{
  EventBits_t bits = xEventGroupGetBits(ecu.events);
  if ((bits & (ECU_EVT_FATAL | ECU_EVT_CAN_BUS_OFF |
               ECU_EVT_SENSOR_STALE)) != 0U)
  {
    BSP_LED_On(LED_GREEN);
  }
  else if ((bits & ECU_EVT_TC_ACTIVE) != 0U)
  {
    BSP_LED_Toggle(LED_GREEN);
  }
  else
  {
    BSP_LED_Off(LED_GREEN);
  }
}

static void DiagnosticsTask(void *argument)
{
  (void)argument;
  /* 9 x 64 B: static so it does not live on this task's 256-word stack. */
  static EcuTaskMetric metrics[ECU_TASK_COUNT];
  TickType_t last_release = xTaskGetTickCount();
  const TickType_t period = pdMS_TO_TICKS(DIAGNOSTICS_PERIOD_MS);
  uint32_t slot = 0U;
  for (;;)
  {
    vTaskDelayUntil(&last_release, period);
    EcuDiag_RecordRelease(ECU_TASK_DIAGNOSTICS, DIAGNOSTICS_PERIOD_MS * 1000U,
                          last_release);
    uint32_t start = EcuDiag_Begin(ECU_TASK_DIAGNOSTICS);

    if (slot == 0U)
    {
      for (uint32_t i = 0U; i < ECU_TASK_COUNT; ++i)
      {
        if (ecu.tasks[i] != NULL)
        {
          EcuDiag_SetStackWatermark((EcuTaskId)i,
                                    uxTaskGetStackHighWaterMark(ecu.tasks[i]));
        }
      }
    }
    EcuDiag_CopyMetrics(metrics);

    switch (slot)
    {
      case 0U:
        send_diagnostics(metrics);
        update_led();
        break;
      case 1U:
        send_timing(metrics);
        break;
      case 2U:
        send_runtime();
        break;
      case 3U:
        send_exec(metrics);
        break;
      case 4U:
        send_counters(metrics);
        break;
      default:
        send_isr_timing();
        break;
    }
    slot = (slot + 1U) % DIAGNOSTICS_SLOTS;
    EcuDiag_RecordExecution(ECU_TASK_DIAGNOSTICS, start);
  }
}

/* Called only by tDiagnostics; static buffers keep its stack small. */
static void build_runtime_payload(EcuRuntimePayload *payload)
{
  static TaskStatus_t status[RUNTIME_STATUS_CAPACITY];
  static uint32_t previous[RUNTIME_SLOTS];
  static uint32_t previous_total;

  uint32_t total = 0U;
  uint32_t current[RUNTIME_SLOTS] = {0};
  /* uxTaskGetSystemState runs with the scheduler suspended: it blocks
   * every task, so its length is a blocking term (B) in the RTA. */
  uint32_t lock_start = EcuDiag_CycleNow();
  UBaseType_t count = uxTaskGetSystemState(status, RUNTIME_STATUS_CAPACITY,
                                           &total);
  EcuDiag_RecordSchedulerLock(EcuDiag_CycleNow() - lock_start);
  for (UBaseType_t n = 0U; n < count; ++n)
  {
    uint32_t slot = ECU_TASK_COUNT + 2U;               /* other */
    if (strcmp(status[n].pcTaskName, "IDLE") == 0)
    {
      slot = ECU_TASK_COUNT;
    }
    else if (strcmp(status[n].pcTaskName, "Tmr Svc") == 0)
    {
      slot = ECU_TASK_COUNT + 1U;
    }
    else
    {
      for (uint32_t i = 0U; i < ECU_TASK_COUNT; ++i)
      {
        if (status[n].xHandle == ecu.tasks[i])
        {
          slot = i;
          break;
        }
      }
    }
    current[slot] += status[n].ulRunTimeCounter;
  }

  uint32_t window = total - previous_total;
  memset(payload, 0, sizeof(*payload));
  payload->window_us = window;
  payload->kernel_task_count = (uint16_t)count;
  for (uint32_t slot = 0U; slot < RUNTIME_SLOTS; ++slot)
  {
    /* A deleted task (tBootstrap) makes a slot shrink: restart from zero. */
    uint32_t delta = (current[slot] >= previous[slot]) ?
                     (current[slot] - previous[slot]) : current[slot];
    uint64_t scaled = (window == 0U) ? 0U : ((uint64_t)delta * 1000U) / window;
    uint16_t permille = (scaled > 1000U) ? 1000U : (uint16_t)scaled;
    if (slot < ECU_TASK_COUNT)
    {
      payload->task_permille[slot] = permille;
    }
    else if (slot == ECU_TASK_COUNT)
    {
      payload->idle_permille = permille;
    }
    else if (slot == ECU_TASK_COUNT + 1U)
    {
      payload->timer_task_permille = permille;
    }
    else
    {
      payload->other_permille = permille;
    }
    previous[slot] = current[slot];
  }
  previous_total = total;
}

static void HilRxTask(void *argument)
{
  (void)argument;
  HilParser parser;
  HilProtocol_ParserInit(&parser);
  uint8_t bytes[32];
  TickType_t last_release = xTaskGetTickCount();
  const TickType_t period = pdMS_TO_TICKS(HIL_RX_PERIOD_MS);
  for (;;)
  {
    /* Same release tick as tHilCtrl (10 ms) but higher priority, so the
     * plant frame is in hil_plant_queue before tHilCtrl reads it. */
    vTaskDelayUntil(&last_release, period);
    EcuDiag_RecordRelease(ECU_TASK_HIL_RX, HIL_RX_PERIOD_MS * 1000U,
                          last_release);
    uint32_t start = EcuDiag_Begin(ECU_TASK_HIL_RX);
    uint32_t drained = 0U;
    size_t count;
    while ((drained < HIL_RX_MAX_BYTES_PER_JOB) &&
           ((count = xStreamBufferReceive(ecu.hil_rx_stream, bytes,
                                          sizeof(bytes), 0U)) > 0U))
    {
      drained += count;
      for (size_t i = 0U; i < count; ++i)
      {
        HilMessage message;
        if (!HilProtocol_ParseByte(&parser, bytes[i], &message))
        {
          continue;
        }
        EcuPlantState state;
        if (!HilProtocol_DecodePlantState(&message, &state))
        {
          continue;
        }
#if ECU_WHEEL_SOURCE_HIL
        /* Fallback chain: the plant frame is the wheel-speed sensor. */
        uint32_t rx_us = EcuDiag_NowUs();
        HAL_GPIO_WritePin(TRACE_E2E_GPIO_Port, TRACE_E2E_Pin, GPIO_PIN_SET);
        if (state_lock(ECU_TASK_HIL_RX))
        {
          TickType_t now = xTaskGetTickCount();
          ecu.vehicle.raw.vehicle_speed_mps = state.vehicle_speed_mps;
          ecu.vehicle.raw.driven_wheel_speed_mps = state.driven_wheel_speed_mps;
          ecu.vehicle.raw.driver_demand_pct = state.driver_demand_pct;
          ecu.vehicle.raw.engine_torque_pct = state.engine_torque_pct;
          ecu.vehicle.raw.sequence = state.sequence;
          ecu.vehicle.last_wheel_tick = now;
          ecu.vehicle.last_engine_tick = now;
          ecu.vehicle.wheel_timestamp_us = rx_us;
          ecu.vehicle.wheel_pending_e2e = true;
          ecu.vehicle.wheel_valid = true;
          ecu.vehicle.engine_valid = true;
          state_unlock(ECU_TASK_HIL_RX);
        }
#endif
        if (xQueueSend(ecu.hil_plant_queue, &state, 0U) != pdPASS)
        {
          EcuPlantState discarded;
          (void)xQueueReceive(ecu.hil_plant_queue, &discarded, 0U);
          (void)xQueueSend(ecu.hil_plant_queue, &state, 0U);
          ecu.hil_message_losses++;
        }
        xEventGroupSetBits(ecu.events, ECU_EVT_HIL_ONLINE);
      }
    }
    if (drained > ecu.hil_rx_bytes_max)
    {
      ecu.hil_rx_bytes_max = drained;
    }
    ecu.hil_rx_frames_ok = parser.frames_ok;
    ecu.hil_rx_crc_errors = parser.crc_errors;
    ecu.hil_rx_header_errors = parser.header_errors;
    EcuDiag_RecordExecution(ECU_TASK_HIL_RX, start);
  }
}

static void HilControlTask(void *argument)
{
  (void)argument;
  TickType_t last_release = xTaskGetTickCount();
  const TickType_t period = pdMS_TO_TICKS(HIL_CTRL_PERIOD_MS);
  EcuControlOutput control = {0};
  for (;;)
  {
    vTaskDelayUntil(&last_release, period);
    EcuDiag_RecordRelease(ECU_TASK_HIL_CTRL, HIL_CTRL_PERIOD_MS * 1000U,
                          last_release);
    uint32_t start = EcuDiag_Begin(ECU_TASK_HIL_CTRL);

    EcuPlantState plant;
    bool got_plant = false;
    while (xQueueReceive(ecu.hil_plant_queue, &plant, 0U) == pdPASS)
    {
      got_plant = true;
    }
    if (got_plant && state_lock(ECU_TASK_HIL_CTRL))
    {
      ecu.vehicle.raw.road_friction = plant.road_friction;
      ecu.vehicle.raw.flags = plant.flags;
      ecu.vehicle.last_hil_tick = xTaskGetTickCount();
      ecu.vehicle.hil_seen = true;
      state_unlock(ECU_TASK_HIL_CTRL);
    }

    if (xQueuePeek(ecu.hil_control_mailbox, &control, 0U) == pdPASS)
    {
      HilMessage message;
      HilProtocol_MakeActuator(&control, xEventGroupGetBits(ecu.events),
                               (uint8_t)(ecu.hil_sequence++ & 0xFFU), &message);
      queue_hil_message(&message);
    }
    EcuDiag_RecordExecution(ECU_TASK_HIL_CTRL, start);
  }
}

static void HilTxTask(void *argument)
{
  (void)argument;
  HilMessage message;
  uint8_t encoded[HIL_MAX_FRAME_SIZE];
  for (;;)
  {
    if (xQueueReceive(ecu.hil_tx_queue, &message, portMAX_DELAY) == pdPASS)
    {
      uint32_t start = EcuDiag_Begin(ECU_TASK_HIL_TX);
      size_t length = HilProtocol_Encode(&message, encoded, sizeof(encoded));
      if (length > 0U)
      {
        (void)HilUart_Send(encoded, (uint16_t)length, pdMS_TO_TICKS(20U));
      }
      EcuDiag_RecordExecution(ECU_TASK_HIL_TX, start);
    }
  }
}

static void SlipHoldTimerCallback(TimerHandle_t timer)
{
  (void)timer;
  xEventGroupClearBits(ecu.events, ECU_EVT_SLIP_HOLD);
}

void BSP_PB_Callback(Button_TypeDef button)
{
  if ((button == BUTTON_USER) && (ecu.tasks[ECU_TASK_SAFETY] != NULL) &&
      (xTaskGetSchedulerState() != taskSCHEDULER_NOT_STARTED))
  {
    BaseType_t higher_priority_woken = pdFALSE;
    ecu.button_isr_timestamp_us = EcuDiag_NowUs();
    ecu.button_edges++;
    (void)xTaskNotifyFromISR(ecu.tasks[ECU_TASK_SAFETY], ECU_NOTIFY_BUTTON,
                            eSetBits, &higher_priority_woken);
    portYIELD_FROM_ISR(higher_priority_woken);
  }
}

void TractionEcu_Panic(EcuPanicReason reason)
{
  /* May run inside the kernel (stack-overflow hook, malloc hook) or before
   * the scheduler starts, so no RTOS API is called here. */
  __disable_irq();
  ecu.panic_reason = reason;
  BSP_LED_Init(LED_GREEN);
  BSP_LED_On(LED_GREEN);
  for (;;)
  {
    __NOP();
  }
}

EcuPanicReason TractionEcu_GetPanicReason(void)
{
  return ecu.panic_reason;
}

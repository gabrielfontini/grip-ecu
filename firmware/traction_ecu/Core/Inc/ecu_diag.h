#ifndef ECU_DIAG_H
#define ECU_DIAG_H

#include <stdint.h>

#include "FreeRTOS.h"
#include "task.h"

typedef enum
{
  ECU_TASK_CAN_RX = 0,
  ECU_TASK_ESTIMATOR,
  ECU_TASK_CONTROL,
  ECU_TASK_CAN_TX,
  ECU_TASK_SAFETY,
  ECU_TASK_DIAGNOSTICS,
  ECU_TASK_HIL_RX,
  ECU_TASK_HIL_CTRL,
  ECU_TASK_HIL_TX,
  ECU_TASK_COUNT
} EcuTaskId;

typedef struct
{
  uint32_t wcet_cycles;
  uint32_t last_cycles;
  uint32_t max_release_jitter_us;
  uint32_t last_release_us;
  uint32_t activations;
  UBaseType_t stack_high_water_words;
} EcuTaskMetric;

void EcuDiag_InitCycleCounter(void);
uint32_t EcuDiag_CycleNow(void);
void EcuDiag_RecordExecution(EcuTaskId task, uint32_t start_cycles);
/* Call right after vTaskDelayUntil(). Jitter is the deviation, in TIM2
 * microseconds, of the measured inter-activation interval from the period. */
void EcuDiag_RecordRelease(EcuTaskId task, uint32_t period_us);
void EcuDiag_SetStackWatermark(EcuTaskId task, UBaseType_t words);
void EcuDiag_CopyMetrics(EcuTaskMetric destination[ECU_TASK_COUNT]);
uint32_t EcuDiag_NowUs(void);

/* FreeRTOS run-time statistics callbacks configured in FreeRTOSConfig.h. */
void vConfigureTimerForRunTimeStats(void);
uint32_t ulGetRunTimeCounterValue(void);

#endif

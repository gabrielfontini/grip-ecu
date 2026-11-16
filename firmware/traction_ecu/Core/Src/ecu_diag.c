#include "ecu_diag.h"

#include "main.h"
#include <string.h>

extern TIM_HandleTypeDef htim2;

static EcuTaskMetric metrics[ECU_TASK_COUNT];

void EcuDiag_InitCycleCounter(void)
{
  CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;
  DWT->CYCCNT = 0U;
  DWT->CTRL |= DWT_CTRL_CYCCNTENA_Msk;
  memset(metrics, 0, sizeof(metrics));
}

uint32_t EcuDiag_CycleNow(void)
{
  return DWT->CYCCNT;
}

void EcuDiag_RecordExecution(EcuTaskId task, uint32_t start_cycles)
{
  uint32_t elapsed = DWT->CYCCNT - start_cycles;
  if (task >= ECU_TASK_COUNT)
  {
    return;
  }
  metrics[task].last_cycles = elapsed;
  metrics[task].activations++;
  if (elapsed > metrics[task].wcet_cycles)
  {
    metrics[task].wcet_cycles = elapsed;
  }
}

void EcuDiag_RecordRelease(EcuTaskId task, uint32_t period_us)
{
  if (task >= ECU_TASK_COUNT)
  {
    return;
  }
  uint32_t now_us = EcuDiag_NowUs();
  EcuTaskMetric *metric = &metrics[task];
  if (metric->last_release_us != 0U)
  {
    uint32_t interval = now_us - metric->last_release_us;
    uint32_t jitter = (interval >= period_us) ? (interval - period_us) :
                                                (period_us - interval);
    if (jitter > metric->max_release_jitter_us)
    {
      metric->max_release_jitter_us = jitter;
    }
  }
  metric->last_release_us = (now_us == 0U) ? 1U : now_us;
}

void EcuDiag_SetStackWatermark(EcuTaskId task, UBaseType_t words)
{
  if (task < ECU_TASK_COUNT)
  {
    metrics[task].stack_high_water_words = words;
  }
}

void EcuDiag_CopyMetrics(EcuTaskMetric destination[ECU_TASK_COUNT])
{
  taskENTER_CRITICAL();
  memcpy(destination, metrics, sizeof(metrics));
  taskEXIT_CRITICAL();
}

uint32_t EcuDiag_NowUs(void)
{
  return (uint32_t)__HAL_TIM_GET_COUNTER(&htim2);
}

void vConfigureTimerForRunTimeStats(void)
{
  __HAL_TIM_SET_COUNTER(&htim2, 0U);
  (void)HAL_TIM_Base_Start(&htim2);
}

uint32_t ulGetRunTimeCounterValue(void)
{
  return (uint32_t)__HAL_TIM_GET_COUNTER(&htim2);
}

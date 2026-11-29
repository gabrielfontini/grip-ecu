#include "ecu_diag.h"

#include "main.h"
#include <stdbool.h>
#include <string.h>

extern TIM_HandleTypeDef htim2;

static EcuTaskMetric metrics[ECU_TASK_COUNT];
static bool release_pending[ECU_TASK_COUNT];

/* CPU-time accounting driven by the scheduler trace hooks (PendSV context).
 * exec_total[i] accumulates DWT cycles of the slices task i has finished;
 * the slice in progress is (CYCCNT - switched_in_cycles). */
static volatile uint32_t exec_total[ECU_TASK_COUNT];
static volatile uint32_t switched_in_cycles;

/* SysTick instant of the most recent tick, in TIM2 microseconds, and our own
 * tick count. The hook runs once per SysTick even while the scheduler is
 * suspended (when xTickCount lags behind and catches up later), so counting
 * here always matches the tick number vTaskDelayUntil reports. */
static volatile uint32_t last_tick_us;
static volatile TickType_t last_tick_count;

static uint32_t scheduler_lock_max_cycles;
static EcuIsrMetric isr_metrics[ECU_ISR_COUNT];

void EcuDiag_InitCycleCounter(void)
{
  CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;
  DWT->CYCCNT = 0U;
  DWT->CTRL |= DWT_CTRL_CYCCNTENA_Msk;
  memset(metrics, 0, sizeof(metrics));
  memset(release_pending, 0, sizeof(release_pending));
  memset((void *)exec_total, 0, sizeof(exec_total));
  scheduler_lock_max_cycles = 0U;
  memset(isr_metrics, 0, sizeof(isr_metrics));
}

uint32_t EcuDiag_CycleNow(void)
{
  return DWT->CYCCNT;
}

uint32_t EcuDiag_CyclesToUs(uint32_t cycles)
{
  return cycles / (SystemCoreClock / 1000000U);
}

void EcuDiag_RegisterTask(EcuTaskId task, TaskHandle_t handle)
{
  if ((task < ECU_TASK_COUNT) && (handle != NULL))
  {
    /* Tag = index + 1 so that untagged kernel tasks (NULL) are ignored. */
    vTaskSetApplicationTaskTag(handle,
                               (TaskHookFunction_t)(uintptr_t)(task + 1U));
  }
}

void EcuDiag_TaskSwitchedIn(void *tag)
{
  (void)tag;
  switched_in_cycles = DWT->CYCCNT;
}

void EcuDiag_TaskSwitchedOut(void *tag)
{
  uint32_t id = (uint32_t)(uintptr_t)tag;
  if ((id >= 1U) && (id <= ECU_TASK_COUNT))
  {
    exec_total[id - 1U] += DWT->CYCCNT - switched_in_cycles;
  }
}

void EcuDiag_OnTick(void)
{
  last_tick_us = (uint32_t)__HAL_TIM_GET_COUNTER(&htim2);
  last_tick_count++;
}

/* CPU time consumed so far by the calling task (it must be `task`). */
static uint32_t exec_now(EcuTaskId task)
{
  taskENTER_CRITICAL();
  uint32_t value = exec_total[task] + (DWT->CYCCNT - switched_in_cycles);
  taskEXIT_CRITICAL();
  return value;
}

uint32_t EcuDiag_Begin(EcuTaskId task)
{
  if (task >= ECU_TASK_COUNT)
  {
    return DWT->CYCCNT;
  }
  if (!release_pending[task])
  {
    metrics[task].release_us = EcuDiag_NowUs();
  }
  release_pending[task] = false;
  metrics[task].exec_at_begin = exec_now(task);
  return DWT->CYCCNT;
}

void EcuDiag_SetReleaseUs(EcuTaskId task, uint32_t release_us)
{
  if (task < ECU_TASK_COUNT)
  {
    metrics[task].release_us = release_us;
  }
}

void EcuDiag_RecordExecution(EcuTaskId task, uint32_t start_cycles)
{
  uint32_t elapsed = DWT->CYCCNT - start_cycles;
  if (task >= ECU_TASK_COUNT)
  {
    return;
  }
  EcuTaskMetric *metric = &metrics[task];
  uint32_t exec = exec_now(task) - metric->exec_at_begin;
  uint32_t response = EcuDiag_NowUs() - metric->release_us;

  metric->last_cycles = elapsed;
  metric->exec_last_cycles = exec;
  metric->exec_sum_cycles += exec;
  metric->activations++;
  if (elapsed > metric->wcet_cycles)
  {
    metric->wcet_cycles = elapsed;
  }
  if (exec > metric->exec_max_cycles)
  {
    metric->exec_max_cycles = exec;
  }
  if (response > metric->response_max_us)
  {
    metric->response_max_us = response;
  }
}

void EcuDiag_RecordRelease(EcuTaskId task, uint32_t period_us,
                           TickType_t release_tick)
{
  if (task >= ECU_TASK_COUNT)
  {
    return;
  }
  uint32_t now_us = EcuDiag_NowUs();

  taskENTER_CRITICAL();
  uint32_t tick_us = last_tick_us;
  TickType_t tick = last_tick_count;
  taskEXIT_CRITICAL();
  /* Normally the task starts within the tick that released it (tick ==
   * release_tick); if it was delayed past further ticks, step back. */
  uint32_t ticks_late = (uint32_t)(tick - release_tick);
  if (ticks_late > configTICK_RATE_HZ)
  {
    ticks_late = 0U;     /* out of sync (should not happen): use the last tick */
  }
  metrics[task].release_us = tick_us - ticks_late * (1000000U / configTICK_RATE_HZ);
  release_pending[task] = true;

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

void EcuDiag_RecordMutex(EcuTaskId task, uint32_t wait_cycles,
                         uint32_t hold_cycles)
{
  if (task >= ECU_TASK_COUNT)
  {
    return;
  }
  if (wait_cycles > metrics[task].mutex_wait_max_cycles)
  {
    metrics[task].mutex_wait_max_cycles = wait_cycles;
  }
  if (hold_cycles > metrics[task].mutex_hold_max_cycles)
  {
    metrics[task].mutex_hold_max_cycles = hold_cycles;
  }
}

void EcuDiag_RecordSchedulerLock(uint32_t cycles)
{
  if (cycles > scheduler_lock_max_cycles)
  {
    scheduler_lock_max_cycles = cycles;
  }
}

uint32_t EcuDiag_SchedulerLockMaxCycles(void)
{
  return scheduler_lock_max_cycles;
}

/* Exclusive ISR time. isr_nested_total grows by the full elapsed time of
 * every measured handler when it returns (its own time plus the nested ones,
 * which were already added). A handler's nested time is therefore the growth
 * of isr_nested_total between its entry and exit. Each metric slot is
 * written only by its own ISR, which cannot nest with itself. */
static volatile uint32_t isr_nested_total;

EcuIsrStamp EcuDiag_IsrEnter(void)
{
  /* Both reads must see the same instant: a higher-priority ISR that
   * completed between them would be charged to this one. */
  uint32_t primask = __get_PRIMASK();
  __disable_irq();
  EcuIsrStamp stamp = {DWT->CYCCNT, isr_nested_total};
  __set_PRIMASK(primask);
  return stamp;
}

void EcuDiag_IsrExit(EcuIsrId isr, EcuIsrStamp stamp)
{
  uint32_t primask = __get_PRIMASK();
  __disable_irq();                 /* a few cycles: keep the += atomic */
  uint32_t elapsed = DWT->CYCCNT - stamp.start_cycles;
  uint32_t nested = isr_nested_total - stamp.nested_at_start;
  isr_nested_total += elapsed - nested;
  __set_PRIMASK(primask);
  uint32_t own = elapsed - nested;
  if (isr < ECU_ISR_COUNT)
  {
    isr_metrics[isr].count++;
    if (own > isr_metrics[isr].max_cycles)
    {
      isr_metrics[isr].max_cycles = own;
    }
  }
}

void EcuDiag_CopyIsrMetrics(EcuIsrMetric destination[ECU_ISR_COUNT])
{
  /* Masks NVIC priorities 5..15, i.e. every measured ISR. */
  taskENTER_CRITICAL();
  memcpy(destination, isr_metrics, sizeof(isr_metrics));
  taskEXIT_CRITICAL();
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

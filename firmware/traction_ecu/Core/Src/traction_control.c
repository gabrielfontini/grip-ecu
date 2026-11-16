#include "traction_control.h"

#include <string.h>

static float clampf(float value, float low, float high)
{
  if (value < low)
  {
    return low;
  }
  if (value > high)
  {
    return high;
  }
  return value;
}

void TractionControl_Init(TractionController *controller,
                          const TractionControlConfig *config)
{
  memset(controller, 0, sizeof(*controller));
  if (config != NULL)
  {
    controller->config = *config;
  }
  else
  {
    controller->config.slip_engage = 0.12F;
    controller->config.slip_release = 0.08F;
    controller->config.minimum_control_speed_mps = 1.0F;
    controller->config.proportional_gain = 220.0F;
    controller->config.integral_gain = 80.0F;
    controller->config.baseline_reduction_pct = 8.0F;
  }
}

void TractionControl_Step(TractionController *controller,
                          const TractionControlInput *input,
                          float dt_seconds,
                          EcuControlOutput *output)
{
  memset(output, 0, sizeof(*output));
  output->vehicle_speed_mps = input->vehicle_speed_mps;
  output->driven_wheel_speed_mps = input->driven_wheel_speed_mps;
  output->sequence = ++controller->sequence;

  float denominator = input->vehicle_speed_mps;
  if (denominator < controller->config.minimum_control_speed_mps)
  {
    denominator = controller->config.minimum_control_speed_mps;
  }
  output->slip_ratio = (input->driven_wheel_speed_mps - input->vehicle_speed_mps) /
                       denominator;
  output->slip_ratio = clampf(output->slip_ratio, -1.0F, 3.0F);

  if (!input->data_valid || input->force_failsafe)
  {
    controller->active = false;
    controller->integral_reduction_pct = 0.0F;
    output->torque_limit_pct = 0.0F;
    output->failsafe_active = true;
    output->intervention_active = true;
    return;
  }

  if (input->vehicle_speed_mps < controller->config.minimum_control_speed_mps)
  {
    controller->active = false;
    controller->integral_reduction_pct = 0.0F;
  }
  else if (!controller->active && (output->slip_ratio >= controller->config.slip_engage))
  {
    controller->active = true;
  }
  else if (controller->active && !input->hold_intervention &&
           (output->slip_ratio <= controller->config.slip_release))
  {
    controller->active = false;
    controller->integral_reduction_pct = 0.0F;
  }

  float driver_demand = clampf(input->driver_demand_pct, 0.0F, 100.0F);
  output->torque_limit_pct = driver_demand;
  output->intervention_active = controller->active || input->hold_intervention;

  if (output->intervention_active)
  {
    float slip_error = output->slip_ratio - controller->config.slip_release;
    if (slip_error < 0.0F)
    {
      slip_error = 0.0F;
    }
    controller->integral_reduction_pct += controller->config.integral_gain *
                                          slip_error * dt_seconds;
    controller->integral_reduction_pct = clampf(controller->integral_reduction_pct,
                                                0.0F, 100.0F);
    float reduction = controller->config.baseline_reduction_pct +
                      controller->config.proportional_gain * slip_error +
                      controller->integral_reduction_pct;
    reduction = clampf(reduction, 0.0F, 100.0F);
    output->torque_limit_pct = clampf(driver_demand - reduction, 0.0F, driver_demand);
  }
}

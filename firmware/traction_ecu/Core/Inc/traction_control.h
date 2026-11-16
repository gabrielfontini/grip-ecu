#ifndef TRACTION_CONTROL_H
#define TRACTION_CONTROL_H

#include "ecu_types.h"

typedef struct
{
  float slip_engage;
  float slip_release;
  float minimum_control_speed_mps;
  float proportional_gain;
  float integral_gain;
  float baseline_reduction_pct;
} TractionControlConfig;

typedef struct
{
  TractionControlConfig config;
  float integral_reduction_pct;
  bool active;
  uint32_t sequence;
} TractionController;

typedef struct
{
  float vehicle_speed_mps;
  float driven_wheel_speed_mps;
  float driver_demand_pct;
  bool data_valid;
  bool force_failsafe;
  bool hold_intervention;
} TractionControlInput;

void TractionControl_Init(TractionController *controller,
                          const TractionControlConfig *config);
void TractionControl_Step(TractionController *controller,
                          const TractionControlInput *input,
                          float dt_seconds,
                          EcuControlOutput *output);

#endif

#ifndef J1939_CODEC_H
#define J1939_CODEC_H

#include "ecu_types.h"

#define J1939_PGN_TSC1  0x00000UL
#define J1939_PGN_EEC1  0x0F004UL
#define J1939_PGN_HRW   0x0FE6EUL
#define J1939_PGN_EBC2  0x0FEBFUL
#define J1939_PGN_TC_STATUS 0x0FF20UL

#define J1939_SA_ENGINE       0x00U
#define J1939_SA_BRAKE        0x0BU
#define J1939_SA_TRACTION_ECU 0x21U

typedef struct
{
  float reference_speed_mps;
  float driven_wheel_speed_mps;
} J1939WheelSpeed;

typedef struct
{
  float driver_demand_pct;
  float actual_torque_pct;
  float engine_speed_rpm;
} J1939EngineState;

uint32_t J1939_BuildIdentifier(uint8_t priority, uint32_t pgn,
                               uint8_t destination, uint8_t source);
uint32_t J1939_GetPgn(uint32_t identifier);
uint8_t J1939_GetSourceAddress(uint32_t identifier);
bool J1939_DecodeEbc2(const EcuCanFrame *frame, J1939WheelSpeed *speed);
bool J1939_DecodeHrw(const EcuCanFrame *frame, J1939WheelSpeed *speed);
bool J1939_DecodeEec1(const EcuCanFrame *frame, J1939EngineState *engine);
void J1939_EncodeTsc1(float torque_limit_pct, bool enable, EcuCanFrame *frame);
void J1939_EncodeTractionStatus(const EcuControlOutput *control,
                                uint32_t system_flags, EcuCanFrame *frame);

#endif

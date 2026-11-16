#include "j1939_codec.h"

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

uint32_t J1939_BuildIdentifier(uint8_t priority, uint32_t pgn,
                               uint8_t destination, uint8_t source)
{
  uint32_t identifier = ((uint32_t)(priority & 0x07U) << 26);
  uint8_t pdu_format = (uint8_t)((pgn >> 8) & 0xFFU);

  identifier |= (pgn & 0x3FF00UL) << 8;
  if (pdu_format >= 240U)
  {
    identifier |= (pgn & 0xFFUL) << 8;
  }
  else
  {
    identifier |= (uint32_t)destination << 8;
  }
  identifier |= source;
  return identifier & 0x1FFFFFFFUL;
}

uint32_t J1939_GetPgn(uint32_t identifier)
{
  uint32_t pgn = (identifier >> 8) & 0x3FFFFUL;
  uint8_t pdu_format = (uint8_t)((identifier >> 16) & 0xFFU);

  if (pdu_format < 240U)
  {
    pgn &= 0x3FF00UL;
  }
  return pgn;
}

uint8_t J1939_GetSourceAddress(uint32_t identifier)
{
  return (uint8_t)(identifier & 0xFFU);
}

bool J1939_DecodeEbc2(const EcuCanFrame *frame, J1939WheelSpeed *speed)
{
  if ((frame == NULL) || (speed == NULL) || !frame->extended ||
      (frame->dlc < 5U) || (J1939_GetPgn(frame->identifier) != J1939_PGN_EBC2))
  {
    return false;
  }

  uint16_t raw_axle = (uint16_t)frame->data[0] |
                      ((uint16_t)frame->data[1] << 8);
  if ((raw_axle == 0xFFFFU) || (frame->data[4] == 0xFFU))
  {
    return false;
  }

  /* SPN 904: front-axle speed. SPN 907: rear-axle #1 left wheel. */
  float axle_kph = (float)raw_axle / 256.0F;
  float relative_kph = ((float)frame->data[4] / 16.0F) - 7.8125F;
  speed->reference_speed_mps = axle_kph / 3.6F;
  speed->driven_wheel_speed_mps = (axle_kph + relative_kph) / 3.6F;
  if (speed->driven_wheel_speed_mps < 0.0F)
  {
    speed->driven_wheel_speed_mps = 0.0F;
  }
  return true;
}

bool J1939_DecodeHrw(const EcuCanFrame *frame, J1939WheelSpeed *speed)
{
  if ((frame == NULL) || (speed == NULL) || !frame->extended ||
      (frame->dlc < 8U) || (J1939_GetPgn(frame->identifier) != J1939_PGN_HRW))
  {
    return false;
  }

  uint16_t raw_front_left = (uint16_t)frame->data[0] |
                            ((uint16_t)frame->data[1] << 8);
  uint16_t raw_front_right = (uint16_t)frame->data[2] |
                             ((uint16_t)frame->data[3] << 8);
  uint16_t raw_rear_left = (uint16_t)frame->data[4] |
                           ((uint16_t)frame->data[5] << 8);
  if ((raw_front_left == 0xFFFFU) || (raw_front_right == 0xFFFFU) ||
      (raw_rear_left == 0xFFFFU))
  {
    return false;
  }

  /* HRW SPN 1592/1593/1594: 1/256 km/h, zero offset. */
  float front_kph = ((float)raw_front_left + (float)raw_front_right) / 512.0F;
  float driven_kph = (float)raw_rear_left / 256.0F;
  speed->reference_speed_mps = front_kph / 3.6F;
  speed->driven_wheel_speed_mps = driven_kph / 3.6F;
  return true;
}

bool J1939_DecodeEec1(const EcuCanFrame *frame, J1939EngineState *engine)
{
  if ((frame == NULL) || (engine == NULL) || !frame->extended ||
      (frame->dlc < 5U) || (J1939_GetPgn(frame->identifier) != J1939_PGN_EEC1))
  {
    return false;
  }

  uint16_t raw_rpm = (uint16_t)frame->data[3] |
                     ((uint16_t)frame->data[4] << 8);
  engine->driver_demand_pct = clampf((float)frame->data[1] - 125.0F,
                                     0.0F, 100.0F);
  engine->actual_torque_pct = clampf((float)frame->data[2] - 125.0F,
                                     -100.0F, 100.0F);
  engine->engine_speed_rpm = (raw_rpm == 0xFFFFU) ? 0.0F : (float)raw_rpm * 0.125F;
  return true;
}

void J1939_EncodeTsc1(float torque_limit_pct, bool enable, EcuCanFrame *frame)
{
  memset(frame, 0, sizeof(*frame));
  frame->identifier = J1939_BuildIdentifier(3U, J1939_PGN_TSC1,
                                            J1939_SA_ENGINE,
                                            J1939_SA_TRACTION_ECU);
  frame->extended = true;
  frame->dlc = 8U;
  memset(frame->data, 0xFF, sizeof(frame->data));

  if (enable)
  {
    /* Bits 1-2 = 11: speed/torque-limit mode. Reserved bits remain 1. */
    frame->data[0] = 0xC3U;
    torque_limit_pct = clampf(torque_limit_pct, 0.0F, 100.0F);
    frame->data[3] = (uint8_t)(torque_limit_pct + 125.5F);
  }
  else
  {
    /* Bits 1-2 = 00: override disabled. Reserved bits remain 1. */
    frame->data[0] = 0xC0U;
  }
}

void J1939_EncodeTractionStatus(const EcuControlOutput *control,
                                uint32_t system_flags, EcuCanFrame *frame)
{
  memset(frame, 0, sizeof(*frame));
  frame->identifier = J1939_BuildIdentifier(6U, J1939_PGN_TC_STATUS,
                                            0xFFU, J1939_SA_TRACTION_ECU);
  frame->extended = true;
  frame->dlc = 8U;

  float slip = clampf(control->slip_ratio, -1.0F, 1.0F);
  int16_t slip_raw = (int16_t)(slip * 10000.0F);
  uint16_t speed_raw = (uint16_t)clampf(control->vehicle_speed_mps * 100.0F,
                                        0.0F, 65535.0F);
  frame->data[0] = (uint8_t)(slip_raw & 0xFF);
  frame->data[1] = (uint8_t)(((uint16_t)slip_raw >> 8) & 0xFFU);
  frame->data[2] = (uint8_t)clampf(control->torque_limit_pct, 0.0F, 100.0F);
  frame->data[3] = (uint8_t)(system_flags & 0xFFU);
  frame->data[4] = (uint8_t)(speed_raw & 0xFFU);
  frame->data[5] = (uint8_t)(speed_raw >> 8);
  frame->data[6] = (uint8_t)(control->sequence & 0xFFU);
  frame->data[7] = (uint8_t)((control->sequence >> 8) & 0xFFU);
}

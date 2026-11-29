#include "hil_protocol.h"

#include <string.h>

#define HIL_SOF_1 0xA5U
#define HIL_SOF_2 0x5AU

_Static_assert(sizeof(EcuPlantState) == 28U,
               "HIL plant-state wire layout changed");

enum
{
  PARSER_SOF_1 = 0,
  PARSER_SOF_2,
  PARSER_HEADER,
  PARSER_PAYLOAD,
  PARSER_CRC_0,
  PARSER_CRC_1
};

uint16_t HilProtocol_Crc16(const uint8_t *data, size_t length)
{
  uint16_t crc = 0xFFFFU;
  for (size_t i = 0U; i < length; ++i)
  {
    crc ^= (uint16_t)data[i] << 8;
    for (uint8_t bit = 0U; bit < 8U; ++bit)
    {
      crc = (crc & 0x8000U) ? (uint16_t)((crc << 1) ^ 0x1021U) :
                              (uint16_t)(crc << 1);
    }
  }
  return crc;
}

void HilProtocol_ParserInit(HilParser *parser)
{
  memset(parser, 0, sizeof(*parser));
  parser->state = PARSER_SOF_1;
}

bool HilProtocol_ParseByte(HilParser *parser, uint8_t byte, HilMessage *message)
{
  switch (parser->state)
  {
    case PARSER_SOF_1:
      if (byte == HIL_SOF_1)
      {
        parser->state = PARSER_SOF_2;
      }
      break;

    case PARSER_SOF_2:
      if (byte == HIL_SOF_2)
      {
        parser->state = PARSER_HEADER;
      }
      else
      {
        /* Preserve a repeated first SOF byte as the start of a new frame. */
        parser->state = (byte == HIL_SOF_1) ? PARSER_SOF_2 : PARSER_SOF_1;
      }
      parser->header_index = 0U;
      break;

    case PARSER_HEADER:
      parser->header[parser->header_index++] = byte;
      if (parser->header_index == sizeof(parser->header))
      {
        if ((parser->header[0] != HIL_PROTOCOL_VERSION) ||
            (parser->header[2] > HIL_MAX_PAYLOAD))
        {
          parser->header_errors++;
          parser->state = PARSER_SOF_1;
          break;
        }
        parser->message.type = parser->header[1];
        parser->message.length = parser->header[2];
        parser->message.sequence = parser->header[3];
        parser->payload_index = 0U;
        parser->state = (parser->message.length == 0U) ?
                        PARSER_CRC_0 : PARSER_PAYLOAD;
      }
      break;

    case PARSER_PAYLOAD:
      parser->message.payload[parser->payload_index++] = byte;
      if (parser->payload_index == parser->message.length)
      {
        parser->state = PARSER_CRC_0;
      }
      break;

    case PARSER_CRC_0:
      parser->crc_bytes[0] = byte;
      parser->state = PARSER_CRC_1;
      break;

    case PARSER_CRC_1:
    {
      parser->crc_bytes[1] = byte;
      uint8_t crc_data[4U + HIL_MAX_PAYLOAD];
      memcpy(crc_data, parser->header, sizeof(parser->header));
      memcpy(&crc_data[sizeof(parser->header)], parser->message.payload,
             parser->message.length);
      uint16_t expected = HilProtocol_Crc16(crc_data,
                                            sizeof(parser->header) +
                                            parser->message.length);
      uint16_t received = (uint16_t)parser->crc_bytes[0] |
                          ((uint16_t)parser->crc_bytes[1] << 8);
      parser->state = (byte == HIL_SOF_1) ? PARSER_SOF_2 : PARSER_SOF_1;
      if (expected == received)
      {
        parser->frames_ok++;
        *message = parser->message;
        return true;
      }
      parser->crc_errors++;
      break;
    }

    default:
      parser->state = PARSER_SOF_1;
      break;
  }
  return false;
}

size_t HilProtocol_Encode(const HilMessage *message, uint8_t *destination,
                          size_t capacity)
{
  size_t total = (size_t)message->length + 8U;
  if ((message->length > HIL_MAX_PAYLOAD) || (capacity < total))
  {
    return 0U;
  }

  destination[0] = HIL_SOF_1;
  destination[1] = HIL_SOF_2;
  destination[2] = HIL_PROTOCOL_VERSION;
  destination[3] = message->type;
  destination[4] = message->length;
  destination[5] = message->sequence;
  memcpy(&destination[6], message->payload, message->length);
  uint16_t crc = HilProtocol_Crc16(&destination[2], 4U + message->length);
  destination[6U + message->length] = (uint8_t)(crc & 0xFFU);
  destination[7U + message->length] = (uint8_t)(crc >> 8);
  return total;
}

bool HilProtocol_DecodePlantState(const HilMessage *message,
                                  EcuPlantState *state)
{
  if ((message->type != HIL_MSG_PLANT_STATE) ||
      (message->length != sizeof(EcuPlantState)))
  {
    return false;
  }
  memcpy(state, message->payload, sizeof(*state));
  return true;
}

void HilProtocol_MakeActuator(const EcuControlOutput *control,
                              uint32_t system_flags, uint8_t sequence,
                              HilMessage *message)
{
  typedef struct
  {
    float torque_limit_pct;
    float slip_ratio;
    uint32_t flags;
    uint32_t control_sequence;
    uint32_t input_sequence;
  } ActuatorPayload;

  ActuatorPayload payload = {
    .torque_limit_pct = control->torque_limit_pct,
    .slip_ratio = control->slip_ratio,
    .flags = system_flags,
    .control_sequence = control->sequence,
    .input_sequence = control->input_sequence
  };
  memset(message, 0, sizeof(*message));
  message->type = HIL_MSG_ACTUATOR_COMMAND;
  message->sequence = sequence;
  message->length = sizeof(payload);
  memcpy(message->payload, &payload, sizeof(payload));
}

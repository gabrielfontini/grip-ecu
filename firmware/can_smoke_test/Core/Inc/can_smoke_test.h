#ifndef CAN_SMOKE_TEST_H
#define CAN_SMOKE_TEST_H

#include "stm32g4xx_hal.h"
#include <stdbool.h>

/* Bench test for the NUCLEO FDCAN1 + transceiver + C3CAN/SocketCAN chain.
 *
 * - every 5 s sends a heartbeat as standard ID 0x123 and as extended
 *   (J1939-style) ID 0x18FF5021, and reports whether another node ACKed it;
 * - every frame received is echoed back with ID + 1 (same data);
 * - B1 sends an extra heartbeat immediately;
 * - everything is logged on the ST-LINK VCP (LPUART1, 115200 8N1). */

bool CanSmoke_Create(FDCAN_HandleTypeDef *can_handle);
bool CanSmoke_Start(void);
void CanSmoke_Panic(void);

#endif

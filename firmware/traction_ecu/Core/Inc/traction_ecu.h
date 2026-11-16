#ifndef TRACTION_ECU_H
#define TRACTION_ECU_H

#include "ecu_types.h"
#include "stm32g4xx_hal.h"
#include <stdbool.h>

bool TractionEcu_Create(FDCAN_HandleTypeDef *can_handle);
bool TractionEcu_Start(UART_HandleTypeDef *hil_uart_handle);
void TractionEcu_Panic(EcuPanicReason reason);
EcuPanicReason TractionEcu_GetPanicReason(void);

#endif

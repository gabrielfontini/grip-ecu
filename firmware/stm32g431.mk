# Command-line build shared by the STM32CubeIDE projects in firmware/.
# It does not depend on the generated Debug/ folder, so it works from a clean
# clone. Each project Makefile sets PROJECT (and optionally APP_SRCS) and
# includes this file.
#
#   make            build build/$(PROJECT).elf/.bin
#   make flash      program the NUCLEO through the ST-LINK
#   make clean
#
# Defaults mirror the CubeIDE "Debug" configuration (-O0 -g3) so that WCET
# measured with either build is comparable. Override with: make OPT=-O2

PREFIX ?= arm-none-eabi-
CC      := $(PREFIX)gcc
OBJCOPY := $(PREFIX)objcopy
SIZE    := $(PREFIX)size
PROGRAMMER ?= STM32_Programmer_CLI

BUILD ?= build
OPT   ?= -O0

APP_SRCS ?= $(wildcard Core/Src/*.c)

HAL_MODULES := hal hal_cortex hal_dma hal_dma_ex hal_exti hal_fdcan hal_flash \
               hal_flash_ex hal_flash_ramfunc hal_gpio hal_pwr hal_pwr_ex \
               hal_rcc hal_rcc_ex hal_tim hal_tim_ex hal_uart hal_uart_ex \
               hal_usart hal_usart_ex
RTOS := Middlewares/Third_Party/FreeRTOS/Source

C_SRCS := $(APP_SRCS) \
          $(HAL_MODULES:%=Drivers/STM32G4xx_HAL_Driver/Src/stm32g4xx_%.c) \
          Drivers/BSP/STM32G4xx_Nucleo/stm32g4xx_nucleo.c \
          $(RTOS)/CMSIS_RTOS_V2/cmsis_os2.c \
          $(RTOS)/croutine.c $(RTOS)/event_groups.c $(RTOS)/list.c \
          $(RTOS)/queue.c $(RTOS)/stream_buffer.c $(RTOS)/tasks.c \
          $(RTOS)/timers.c \
          $(RTOS)/portable/GCC/ARM_CM4F/port.c \
          $(RTOS)/portable/MemMang/heap_4.c
ASM_SRCS := Core/Startup/startup_stm32g431rbtx.s

INCLUDES := -ICore/Inc \
            -IDrivers/STM32G4xx_HAL_Driver/Inc \
            -IDrivers/STM32G4xx_HAL_Driver/Inc/Legacy \
            -I$(RTOS)/include \
            -I$(RTOS)/CMSIS_RTOS_V2 \
            -I$(RTOS)/portable/GCC/ARM_CM4F \
            -IDrivers/BSP/STM32G4xx_Nucleo \
            -IDrivers/CMSIS/Device/ST/STM32G4xx/Include \
            -IDrivers/CMSIS/Include

MCU := -mcpu=cortex-m4 -mthumb -mfpu=fpv4-sp-d16 -mfloat-abi=hard
DEFS := -DDEBUG -DUSE_NUCLEO_64 -DUSE_HAL_DRIVER -DSTM32G431xx $(EXTRA_DEFS)
CFLAGS := $(MCU) $(DEFS) $(INCLUDES) -std=gnu11 $(OPT) -g3 \
          -ffunction-sections -fdata-sections -Wall -fstack-usage \
          --specs=nano.specs -MMD -MP
ASFLAGS := $(MCU) -x assembler-with-cpp -g3
LDFLAGS := $(MCU) -TSTM32G431RBTX_FLASH.ld --specs=nosys.specs \
           --specs=nano.specs -Wl,--gc-sections -static \
           -Wl,-Map=$(BUILD)/$(PROJECT).map \
           -Wl,--start-group -lc -lm -Wl,--end-group

OBJS := $(C_SRCS:%.c=$(BUILD)/%.o) $(ASM_SRCS:%.s=$(BUILD)/%.o)

.PHONY: all clean flash size

all: $(BUILD)/$(PROJECT).elf $(BUILD)/$(PROJECT).bin size

$(BUILD)/%.o: %.c
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -c $< -o $@

$(BUILD)/%.o: %.s
	@mkdir -p $(dir $@)
	$(CC) $(ASFLAGS) -c $< -o $@

$(BUILD)/$(PROJECT).elf: $(OBJS) STM32G431RBTX_FLASH.ld
	$(CC) $(OBJS) $(LDFLAGS) -o $@

$(BUILD)/$(PROJECT).bin: $(BUILD)/$(PROJECT).elf
	$(OBJCOPY) -O binary $< $@

size: $(BUILD)/$(PROJECT).elf
	$(SIZE) $<

flash: $(BUILD)/$(PROJECT).elf
	$(PROGRAMMER) -c port=SWD -w $< -v -rst

clean:
	$(RM) -r $(BUILD)

-include $(OBJS:.o=.d)

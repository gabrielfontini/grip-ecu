# Command-line build of the traction-control ECU (see ../stm32g431.mk).
# STM32CubeIDE ignores this file and keeps using its own Debug/ makefiles.
PROJECT := traction_ecu

# make WHEEL_SRC=hil: fallback without the CAN link (wheel speeds from the
# HIL plant frame 0x01, no TSC1 on the bus). Separate build directory so the
# two variants never mix object files.
ifeq ($(WHEEL_SRC),hil)
EXTRA_DEFS += -DECU_WHEEL_SOURCE_HIL=1
BUILD ?= build_hil
endif

# make TEST=overrun: E9, deliberate deadline miss (tTractionCtrl keeps the CPU
# for 120 ms every 2 s). Never flash it for the other tests.
ifeq ($(TEST),overrun)
EXTRA_DEFS += -DECU_TEST_OVERRUN=1
BUILD ?= build_overrun
endif

# make OPT=-O2: optimised build to compare C with the -O0 (Debug) default.
ifeq ($(OPT),-O2)
BUILD ?= build_O2
endif

include ../stm32g431.mk

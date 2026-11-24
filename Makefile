# Atalhos do projeto. Requer arm-none-eabi-gcc no PATH para o firmware
# (vem com o STM32CubeIDE/STM32CubeCLT) e Python 3.10+ para a planta.

.PHONY: all test firmware firmware-hil smoke-test flash flash-hil flash-smoke plant plant-test clean m1 m2 rta

all: test firmware smoke-test

test: plant-test
	$(MAKE) -C tests test
	python3 -m unittest tests/test_rta.py

firmware:
	$(MAKE) -C firmware/traction_ecu

smoke-test:
	$(MAKE) -C firmware/can_smoke_test

flash:
	$(MAKE) -C firmware/traction_ecu flash

# Plano B sem barramento CAN: velocidades e comando pela VCP (0x01/0x81).
firmware-hil:
	$(MAKE) -C firmware/traction_ecu WHEEL_SRC=hil

flash-hil:
	$(MAKE) -C firmware/traction_ecu WHEEL_SRC=hil flash

flash-smoke:
	$(MAKE) -C firmware/can_smoke_test flash

# M1: diagramas (modelo/svg), RTA (analise/) e docs/M1_Modelagem_e_Analise.pdf
m1:
	python3 docs/m1/build.py

# M2: medições dos ensaios de docs/m2/config.json → docs/M2_Integracao_e_Medicoes.pdf
m2:
	python3 docs/m2/build.py

rta:
	python3 analise/rta.py

plant:
	cd planta && python3 run_dashboard.py

plant-test:
	cd planta && python3 -m unittest discover -s backend/tests -t . -v

clean:
	$(MAKE) -C tests clean
	$(MAKE) -C firmware/traction_ecu clean
	$(MAKE) -C firmware/traction_ecu WHEEL_SRC=hil clean
	$(MAKE) -C firmware/can_smoke_test clean

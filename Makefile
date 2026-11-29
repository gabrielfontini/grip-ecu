# Atalhos do projeto. Requer arm-none-eabi-gcc no PATH para o firmware
# (vem com o STM32CubeIDE/STM32CubeCLT) e Python 3.10+ para a planta.

.PHONY: all test firmware firmware-hil firmware-O2 firmware-overrun smoke-test flash flash-hil flash-smoke plant plant-test clean m1 m2 m3 rta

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

# M3: build otimizado (comparação de C) e E9 (prazo perdido proposital)
firmware-O2:
	$(MAKE) -C firmware/traction_ecu OPT=-O2

firmware-overrun:
	$(MAKE) -C firmware/traction_ecu TEST=overrun

flash-smoke:
	$(MAKE) -C firmware/can_smoke_test flash

# M1: diagramas (modelo/svg), RTA (analise/) e docs/M1_Modelagem_e_Analise.pdf
m1:
	python3 docs/m1/build.py

# M2: medições dos ensaios de docs/m2/config.json → docs/M2_Integracao_e_Medicoes.pdf
m2:
	python3 docs/m2/build.py

# M3: relatório final no modelo do professor (docs/m3/config.json → ensaios)
#   pip install -r docs/m3/requirements.txt   (python-docx, cairosvg, openpyxl)
m3:
	python3 analise/planilha_oficial.py $$(python3 -c "import json;print(json.load(open('docs/m3/config.json'))['ensaios']['E8'])")
	python3 docs/m3/build.py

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
	$(MAKE) -C firmware/traction_ecu OPT=-O2 clean
	$(MAKE) -C firmware/traction_ecu TEST=overrun clean
	$(MAKE) -C firmware/can_smoke_test clean

# Parâmetros da planta e fontes

Todos os valores estão em SI no código (`backend/dynamics.py`). A coluna
"tipo" separa constantes físicas/normas, valores de literatura e hipóteses do
modelo ajustadas para a bancada — estas últimas devem ser apresentadas como
tal no relatório.

## Constantes e ambiente

| Símbolo | Valor | Tipo | Fonte |
|---|---:|---|---|
| g | 9,80665 m/s² | norma | gravidade padrão (3ª CGPM, 1901) |
| ρ_ar | 1,225 kg/m³ | norma | atmosfera padrão ISO 2533, nível do mar, 15 °C |
| f_r | 0,014 | literatura | Gillespie, *Fundamentals of Vehicle Dynamics*, SAE 1992, cap. 4: 0,010–0,015 para pneu radial em asfalto/concreto |
| T_amb | 25 °C | hipótese | bancada |

## Aderência pneu–pista

| Condição | μ usado | Faixa de literatura | Fonte |
|---|---:|---|---|
| seco (launch) | 1,02–1,05 | 0,8–1,0 (pneu de rua); maior para slick | Wong, *Theory of Ground Vehicles*, 4ª ed., tab. 1.4 |
| molhado (wet exit) | 0,58–0,62 | 0,5–0,7 | Wong, tab. 1.4 |
| gelo / evento esporádico | 0,18–0,20 | 0,1–0,2 | Wong, tab. 1.4 |
| split-μ | 0,9 esquerda / 0,3 direita | combinação dos anteriores | — |

Limiares do controlador: entra com slip 12 %, sai com 8 %. A força
longitudinal máxima ocorre tipicamente entre 10 % e 20 % de escorregamento
(Pacejka, *Tire and Vehicle Dynamics*, 3ª ed., cap. 1), então o controle
mantém o pneu logo abaixo do pico. Definição de slip igual na planta e na ECU:
`s = (v_roda − v_veículo) / max(v_veículo, 1 m/s)`.

## Perfis de veículo

| Parâmetro | Formula | GT3 | Rally AWD | Tipo / fonte |
|---|---:|---:|---:|---|
| massa [kg] | 800 | 1 285 | 1 230 | F1: massa mínima 798 kg (FIA F1 Technical Regulations 2024, art. 4); GT3: faixa típica de BoP 1 250–1 300 kg; Rally2: massa mínima 1 230 kg (FIA Anexo J, art. 261) |
| potência máx. [kW] | 745 | 430 | 280 | ordem de grandeza da categoria; Rally AWD acima de um Rally2 (≈ 215 kW) por escolha didática |
| torque máx. [N·m] | 780 | 650 | 520 | hipótese |
| relação total | 13 | 13 | 13 | hipótese (marcha única equivalente) |
| v máx. [km/h] | 345 | 285 | 205 | ordem de grandeza da categoria |
| entre-eixos [m] | 3,60 | 2,65 | 2,53 | F1: limite de 3 600 mm (FIA 2022+); demais típicos |
| bitola [m] | 2,00 | 1,72 | 1,62 | F1: largura total máx. 2 000 mm |
| C_d·A [m²] | 0,82 | 0,92 | 0,78 | ordem de grandeza; hipótese |
| downforce [N/(m/s)²] | 3,2 | 1,25 | 0,32 | equivale a ½ρC_LA; hipótese |
| raio da roda [m] | 0,36 | 0,34 | 0,33 | F1 2022+: pneu de 720 mm de diâmetro (Pirelli); demais típicos |
| tração | traseira | traseira | integral | — |

## Modelo térmico do pneu (falha física)

Massa térmica concentrada da camada superficial da banda de rodagem:

```text
C · dT/dt = η · μ · N · |v_escorregamento| − h · (T − T_amb)
```

| Símbolo | Valor | Tipo | Fonte / justificativa |
|---|---:|---|---|
| c_borracha | 1,9 kJ/(kg·K) | literatura | calor específico da borracha natural ≈ 1,9–2,0 kJ/(kg·K) (Engineering ToolBox, *Specific Heat of Solids*) |
| m_superfície | 0,5 kg | hipótese | só a camada superficial aquece rápido → C = 950 J/K |
| η | 0,5 | hipótese | fração da potência de escorregamento que fica na banda |
| h | 60 W/K | hipótese ajustada | com o controle ativo o pneu estabiliza em ~90–120 °C |
| T_falha | 140 °C | literatura (aprox.) | janelas de operação de slicks ficam por volta de 90–130 °C conforme o composto (material técnico da Pirelli Motorsport); acima disso há bolhas (*blistering*) e queda de aderência |
| T_recupera | 110 °C | hipótese | histerese para sair do estado de falha |
| perda de μ | −30 % | hipótese | efeito do superaquecimento |

Resultado de referência (`python3 -m unittest`, cenário *wet exit*, 15 s com
acelerador a 100 %): com o controle de tração o pneu chega a ≈ 95 °C;
sem limite de torque passa de 140 °C em ~10 s e o carro termina a 174 km/h em vez de 207 km/h.

## Atuação e rede

| Item | Valor | Fonte |
|---|---|---|
| TSC1 | PGN 0, modo 11 = limite de velocidade/torque, torque 1 %/bit, offset −125 % | SAE J1939-71 |
| HRW | PGN 65134, SPN 1592–1595, 1/256 km/h por bit | SAE J1939-71 |
| EBC2 | PGN 65215, SPN 904 (eixo dianteiro) e 905–908 (relativas, 1/16 km/h, offset −7,8125) | SAE J1939-71 |
| EEC1 | PGN 61444, SPN 512/513 (1 %/bit, offset −125 %) e 190 (0,125 rpm/bit) | SAE J1939-71 |
| bitrate | 500 kbit/s | SAE J1939-14 |

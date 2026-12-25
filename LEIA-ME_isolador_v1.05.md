# Isolador óptico de porta paralela e serial – v1.05

**Situação:** esquemas simulados e placas com os componentes posicionados, ainda sem trilhas. O roteamento é feito pelo autor. Nada foi montado nem testado em hardware.

## O que foi pedido
- Duas placas separadas: paralela (DB25) e serial (DB9 RS-232 completa).
- Paralela: bit-bang (gravadores, JTAG, CNC), impressora Centronics e dados bidirecionais (PS/2, EPP).
- Passivos SMD 0805; optoacopladores PTH soldados à mão. Os demais CIs também ficaram em DIP.

## Como funciona
Cada sinal passa por: buffer (74HCT541) → resistor de 470 Ω e LED do optoacoplador → saída do optoacoplador com pull-up de 1 kΩ → buffer (74HCT541) → cabo. O HCPL-2630 tem dois 6N137 (10 MBd) num DIP8. O sinal sai com a mesma polaridade que entrou.

Na serial, o MAX232 converte os níveis RS-232 em TTL antes dos optoacopladores e reconverte depois.

Os dois lados não têm nenhuma ligação elétrica entre si: cada um tem seus 5 V e seu terra.

## LEDs indicadores
Um LED por sinal em cada lado, **aceso quando o sinal está ativo**.

| Paralela: sinais | Aceso com o pino em |
|---|---|
| D0-D7, BUSY, PE, SELECT | nível alto |
| nSTROBE, nAUTOFD, nINIT, nSELIN, nACK, nERROR | nível baixo |

Vale o nível no conector, não o bit do registrador do PC (alguns são invertidos pelo próprio PC). Sem nada ligado, os pull-ups deixam as linhas em nível alto: os LEDs de dados, BUSY, PE e SELECT ficam acesos.

Na **serial**, todos acendem com tensão positiva no DB9: controle afirmado (RTS, CTS, DTR, DSR, DCD, RI) e, em TXD/RXD, bits de start e zeros. Em repouso ficam apagados e piscam com dados (em rajadas curtas o piscar pode ser fraco). Os LEDs mostram o sinal já convertido em TTL dentro da placa.

Corrente de cada LED: cerca de 2 mA (resistor de 1k5). Use LEDs difusos de boa eficiência.

## Placas
Os componentes estão posicionados e **não há nenhuma trilha**: o roteamento é seu.

| Placa | Tamanho | Componentes (com 4 furos M3) |
|---|---|---|
| Paralela | 128 × 184 mm | 231 |
| Serial | 140 × 112 mm | 109 |

- Lado PC à esquerda, lado isolado à direita, optoacopladores em coluna no meio.
- Barreira de isolação: área de regra de 4,8 mm, nas duas faces, que proíbe trilhas, vias e plano de cobre. Não a apague ao rotear. GND_PC e GND_DEV nunca se ligam.
- LEDs em coluna de cada lado, com o nome do sinal na serigrafia, na mesma ordem nos dois lados.
- Não há planos de terra desenhados.
- Conectores de 90° para PCB. A moldura dos conectores DB sai para fora da borda da placa.

## JP1 (só na paralela): direção dos dados
Use um jumper só. Sem jumper, a direção fica indefinida.

| Posição | Modo | Quando os dados voltam para o PC |
|---|---|---|
| 1-2 | SPP / impressora / bit-bang de saída | nunca |
| 3-4 | EPP | nWrite alto e um strobe (dados ou endereço) baixo |
| 5-6 | ECP ou bidirecional por software | nINIT (pino 16) baixo |
| 7-8 | programa próprio | nSELIN (pino 17) baixo |
| 9-10 | programa próprio | nAUTOFD (pino 14) baixo |

## Alimentação
- Lado PC: conector USB-B (só os 5 V são usados).
- Lado aparelho: borne de 5 V, vindo do aparelho ou de uma fonte separada.
- Consumo estimado (não medido): até uns 300 mA por lado na paralela; menos na serial.

## Limitações
- Isolamento **funcional** (laços de terra, proteção do PC na bancada). Não é proteção certificada contra rede elétrica.
- O modo bidirecional PS/2 puro escolhe a direção por um registrador interno do PC, que não aparece em nenhum pino. O programa precisa também mexer no sinal escolhido no JP1.
- ECP com DMA e FIFO em alta velocidade: não garantido.
- EPP fica mais lento pelo atraso dos optoacopladores (ainda não medido em placa).
- Linhas de controle e status têm sentido fixo: programas que leem as linhas de controle como entrada não funcionam.
- Lado aparelho trabalha em 5 V; não ligar direto em alvo de 3,3 V que não tolere 5 V.
- Na serial, o MAX232 é especificado até 120 kbit/s.

## Lista de componentes
| Item | Paralela | Serial |
|---|---|---|
| HCPL-2630 (DIP8) | 14 | 5 |
| 74HCT541 (DIP20) | 10 | 2 |
| LED 3 mm PTH | 34 | 16 |
| Resistor 1k5 0805 (LEDs) | 34 | 16 |
| 74HCT00 (DIP14) | 1 | – |
| MAX232 (DIP16) | – | 6 |
| Resistor 470 Ω 0805 | 26 | 8 |
| Resistor 1 kΩ 0805 | 26 | 8 |
| Resistor 4k7 0805 | 4 | – |
| Resistor 10 kΩ 0805 | 21 | – |
| Resistor 100 Ω 0805 | 25 | – |
| Capacitor 100 nF 0805 | 25 | 14 |
| Capacitor 1 µF 0805 | – | 24 |
| Capacitor 10 µF 0805 | 2 | 2 |
| Conectores | DB25 macho e fêmea, USB-B, borne 2 vias, barra 2x5 | DB9 fêmea e macho, USB-B, borne 2 vias |

Cabos: retos (não usar null modem).

## Verificação feita
Símbolos e footprints das bibliotecas do KiCad 10.0.8. ERC: nenhum erro e nenhum aviso. DRC: paridade com o esquema sem diferenças; os erros são só as ligações ainda não roteadas, e há 4 avisos de serigrafia cortada na borda (conector USB). A netlist da v1.05 tem os mesmos componentes e as mesmas ligações da v1.04.

Simulação lógica a partir da netlist exportada pelo KiCad: 1280 casos na paralela (5 posições do JP1) e 256 na serial, sem erros, conferindo também cada LED. Não testa tempos, correntes nem hardware.

## Arquivos
- `paralela/` e `serial/`: projeto KiCad (esquema e placa) e PDF do esquema.
- `docs/`: imagens das placas.
- `ferramentas/`: geradores dos esquemas e das placas, e verificador (os geradores rodam em Linux com KiCad 7; depois deles, rodar `Ferramentas/bin/kicad_libs10.py` para usar as bibliotecas do KiCad 10). Depois de editar o esquema à mão no KiCad, não rodar o gerador por cima.

## Conectores
- DB9 e DB25 de 90°: footprints `EdgePinOffset7.70mm / MountingHolesOffset9.12mm`.

## Mudanças da v1.05
- Símbolos e footprints trocados pelos das bibliotecas do KiCad 10. Posições e ligações iguais. A blindagem do USB passou do pino 5 para `SH`.

## Mudanças da v1.04
- Placas criadas, só com o posicionamento, sem trilhas.

## Mudanças da v1.03
- LEDs de 3 mm em todos os sinais, nos dois lados, acesos com o sinal ativo.
- Mais dois 74HCT541 na paralela, para os LEDs de dados. Na serial não entrou nenhum CI.

## Mudanças da v1.02
- Retirados dois símbolos PWR_FLAG sobrando no lado PC (erro de ERC).
- Nomes de símbolos e footprints DB9/DB25 ajustados para o KiCad 10.

# Isolador óptico de porta paralela e serial – v1.02

**Situação:** esquemas prontos para revisão. Placa (só posicionamento, sem roteamento) e GitHub aguardam a aprovação. O roteamento é feito pelo autor.

## O que foi pedido
- Duas placas separadas: paralela (DB25) e serial (DB9 RS-232 completa).
- Paralela: bit-bang (gravadores, JTAG, CNC), impressora Centronics e dados bidirecionais (PS/2, EPP).
- Passivos SMD 0805; optoacopladores PTH soldados à mão. Os demais CIs também ficaram em DIP.

## Como funciona
Cada sinal passa por: buffer (74HCT541) → resistor de 470 Ω e LED do optoacoplador → saída do optoacoplador com pull-up de 1 kΩ → buffer (74HCT541) → cabo. O HCPL-2630 tem dois 6N137 (10 MBd) num DIP8. O sinal sai com a mesma polaridade que entrou.

Na serial, o MAX232 converte os níveis RS-232 em TTL antes dos optoacopladores e reconverte depois.

Os dois lados não têm nenhuma ligação elétrica entre si: cada um tem seus 5 V e seu terra.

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
| 74HCT541 (DIP20) | 8 | 2 |
| 74HCT00 (DIP14) | 1 | – |
| MAX232 (DIP16) | – | 6 |
| Resistor 470 Ω 0805 | 26 | 8 |
| Resistor 1 kΩ 0805 | 26 | 8 |
| Resistor 4k7 0805 | 4 | – |
| Resistor 10 kΩ 0805 | 21 | – |
| Resistor 100 Ω 0805 | 25 | – |
| Capacitor 100 nF 0805 | 23 | 14 |
| Capacitor 1 µF 0805 | – | 24 |
| Capacitor 10 µF 0805 | 2 | 2 |
| Conectores | DB25 macho e fêmea, USB-B, borne 2 vias, barra 2x5 | DB9 fêmea e macho, USB-B, borne 2 vias |

Cabos: retos (não usar null modem).

## Verificação feita
Simulação lógica a partir da netlist exportada pelo KiCad: 1280 casos na paralela (5 posições do JP1) e 256 na serial, sem erros. Não testa tempos, correntes nem hardware.

## Arquivos
- `paralela/` e `serial/`: projeto KiCad, esquema e PDF.
- `ferramentas/`: gerador dos esquemas e verificador (rodam em Linux com KiCad 7). Depois de editar o esquema à mão no KiCad, não rodar o gerador por cima.

## Conferir antes de desenhar a placa
- Footprints DB9 e DB25: escolhidos `EdgePinOffset7.70mm / MountingHolesOffset9.12mm`. Medir o conector que você tem e trocar se for outro.

## Mudanças da v1.02
- Retirados dois símbolos PWR_FLAG sobrando no lado PC (erro de ERC).
- Nomes de símbolos e footprints DB9/DB25 ajustados para o KiCad 10.

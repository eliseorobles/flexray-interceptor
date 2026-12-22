# Manufacturing

The files in [`hardware/fab/`](../hardware/fab) are made for JLCPCB, but the Gerber files work anywhere. **No board has been ordered from them yet.** If you are the first, order the smallest quantity.

| File | Contents |
| --- | --- |
| `v1.2_gerbers.zip` | Gerber and drill files |
| `v1.2_bom_jlcpcb.csv` | 52 lines with LCSC part numbers |
| `v1.2_cpl_jlcpcb.csv` | Position and rotation of 149 parts |
| `v1.2.step` | The bare board, for an enclosure |

`python3 scripts/gen_fab.py` makes all of them again from the KiCad files.

## Board settings

| Setting | Value |
| --- | --- |
| Size, layers, thickness | 100 x 100 mm, 4 layers, 1.6 mm |
| Stackup | JLC04161H-7628, **selected by hand**: the files do not contain it |
| Copper | 1 oz outer, 0.5 oz inner |
| Smallest track, clearance, drill | 0.12 mm, 0.15 mm, 0.3 mm |
| Vias | tented or plugged |

## Assembly settings

- Top side only, with "confirm parts placement" switched on.
- Through-hole parts to include: J1, J2, J3, J6, J7 and the two Pico sockets.
- The Pico 2 W is not part of the order. Buy it with pin headers (Pico 2 WH), or solder them on.
- Do not accept substitutes for U1 (LMR51635**X**F, 400 kHz) or the fuses (slow blow).
- Test points, jumpers and mounting holes are not assembled.

## Check the placement preview

JLCPCB's part library is not always oriented like KiCad's. `gen_fab.py` holds rotation corrections, but **the current version has not been checked in the preview.** Go through every row before you pay. The view is from the top, with the Pico's USB port at the top edge.

| Ref | Part (LCSC) | Look for | Pad is on the | Net on that pad | x, y mm |
| --- | --- | --- | --- | --- | --- |
| C1 | 220uF 50V (C242073) | electrolytic: minus (marked side) | bottom | GND | 30.4, 91.0 |
| D1 | SMBJ24A (C123819) | TVS: cathode (band) | right | VIN_A | 16.2, 60.6 |
| D2 | SS510 (100V 5A) (C123944) | Schottky: cathode (band) | right | 12V_SYS | 28.4, 57.0 |
| D3 | SMBJ24A (C123819) | TVS: cathode (band) | right | VIN_B | 16.2, 82.6 |
| D4 | SS510 (100V 5A) (C123944) | Schottky: cathode (band) | right | 12V_SYS | 19.5, 88.4 |
| D6 | B5819W (C8598) | Schottky: cathode (band) | left | VSYS | 86.6, 62.2 |
| D7 | DESD1CAN2SOQ-7 (C508188) | DESD1CAN2SOQ: common pin 3 | right | GND | 15.9, 14.5 |
| D8 | DESD1CAN2SOQ-7 (C508188) | DESD1CAN2SOQ: common pin 3 | right | GND | 15.9, 10.9 |
| D9 | DESD1CAN2SOQ-7 (C508188) | DESD1CAN2SOQ: common pin 3 | right | GND | 15.9, 32.5 |
| D10 | DESD1CAN2SOQ-7 (C508188) | DESD1CAN2SOQ: common pin 3 | right | GND | 15.9, 28.9 |
| D11 | BAT54 (C7502694) | BAT54W: cathode | left | SNS_A | 62.8, 80.7 |
| D12 | BAT54 (C7502694) | BAT54W: cathode | left | SNS_B | 66.6, 80.7 |
| D13 | BAT54 (C7502694) | BAT54W: cathode | left | SNS_RAIL | 70.4, 80.7 |
| D14 | BAT54 (C7502694) | BAT54W: cathode | left | SNS_5V | 52.1, 83.2 |
| D15 | 1N4148W (C81598) | diode: cathode (band) | right | K1_CLAMP | 36.1, 12.1 |
| D16 | BZT52C12 (C173429) | zener: cathode (band) | right | K1_CLAMP | 36.1, 14.7 |
| D17 | 1N4148W (C81598) | diode: cathode (band) | right | K2_CLAMP | 36.1, 33.1 |
| D18 | BZT52C12 (C173429) | zener: cathode (band) | right | K2_CLAMP | 36.1, 35.6 |
| D20 | 1N4148W (C81598) | diode: cathode (band) | left | IGN | 78.4, 74.3 |
| D21 | BAT54S (C47546) | BAT54S: pin 3 (centre tap) | right | IGN_SENSE | 83.3, 74.8 |
| D22 | BZT52C27 (C173421) | zener: cathode (band) | right | CMP_VCC | 48.0, 67.0 |
| K1 | G6K-2F-Y DC5 (C47190) | relay: pin 1 (coil +) | top-right | 5V | 28.0, 8.6 |
| K2 | G6K-2F-Y DC5 (C47190) | relay: pin 1 (coil +) | top-right | 5V | 28.0, 29.6 |
| LED1 | LED1 GP19 (C2286) | LED: cathode | left | LED1_K | 91.1, 61.8 |
| LED2 | LED2 GP20 (C2286) | LED: cathode | left | LED2_K | 85.8, 64.7 |
| LED3 | green 5V (C2986059) | LED: cathode | left | LED3_K | 48.7, 60.0 |
| LED4 | HWOK (C2286) | LED: cathode | left | LED4_K | 64.0, 62.6 |
| LED5 | RELAY_1 (C2286) | LED: cathode | left | LED5_K | 71.1, 62.6 |
| LED6 | RELAY_2 (C2286) | LED: cathode | left | LED6_K | 67.6, 64.6 |
| Q1 | AO3400A (C20917) | transistor: pin 1 | bottom-left | Q1_G | 31.8, 15.3 |
| Q2 | AO3400A (C20917) | transistor: pin 1 | bottom-left | Q2_G | 31.8, 36.3 |
| Q3 | MMBT3904 (C20526) | transistor: pin 1 | top-left | Q3_B | 78.0, 68.8 |
| Q4 | AO3400A (C20917) | transistor: pin 1 | bottom-left | Q4_G | 33.9, 40.4 |
| U1 | LMR51635XFDDCR (C45262769) | IC: pin 1 (dot) | bottom-left | BUCK_FB | 33.0, 77.6 |
| U3 | TJA1082TT (C2674434) | IC: pin 1 (dot) | top-left | 3V3 | 51.9, 13.3 |
| U4 | TJA1082TT (C2674434) | IC: pin 1 (dot) | top-left | 3V3 | 66.7, 13.3 |
| U5 | TJA1082TT (C2674434) | IC: pin 1 (dot) | top-left | 3V3 | 51.9, 34.3 |
| U6 | TJA1082TT (C2674434) | IC: pin 1 (dot) | top-left | 3V3 | 66.7, 34.3 |
| U7 | TPS3430WDRCR (C2870545) | IC: pin 1 (dot) | top-left | 3V3 | 52.7, 52.2 |
| U8 | LM2901 (C7932) | IC: pin 1 (dot) | top-left | B_OK | 54.2, 70.5 |
| U9 | LM4040-2.5 (C111866) | LM4040: pin 1 (cathode) | top-left | VREF | 60.5, 67.6 |
| U10 | 74LVC1G11 (C22046) | IC: pin 1 (dot) | top-left | WDO | 78.1, 62.7 |
| U11 | 74LVC08 (C468253) | IC: pin 1 (dot) | top-left | BGE_REQ | 66.2, 54.6 |

Also check these by eye:

- J1, J2, J3 and J6 open toward the **left** edge.
- J5 opens toward the **bottom** edge and is flush with it.
- J7 has pin 1 at the square pad.
- The two Pico sockets are 17.78 mm apart.

`python3 scripts/placement_table.py` prints the table again after a layout change.

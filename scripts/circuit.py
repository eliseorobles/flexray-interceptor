"""Board v1.2: the circuit as data. Single source for the schematic, the PCB and the checks.

Read docs/design.md first. Each part: reference, symbol (KiCad library id, or "custom:<name>"),
value, footprint, LCSC number ("" = not chosen yet), and pin -> net. Multi-unit symbols list
their pins for all units in one dict. Nets that start with "NC_" are deliberately unconnected.

"v1" in the notes is the original Pico 2 board by CzokNorris that this design starts from. Pin assignments of KiCad
library symbols were read from the KiCad 9 libraries. Status: drawn and routed, not built or tested.
"""

R0603 = "Resistor_SMD:R_0603_1608Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0402, R0402 = "Capacitor_SMD:C_0402_1005Metric", "Resistor_SMD:R_0402_1005Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
C1206 = "Capacitor_SMD:C_1206_3216Metric"
SOT23 = "Package_TO_SOT_SMD:SOT-23"
LED0603 = "LED_SMD:LED_0603_1608Metric"
TP = "TestPoint:TestPoint_Pad_D1.5mm"

PARTS = []
BLOCK = "?"


def block(name):
    global BLOCK
    BLOCK = name


def part(ref, symbol, value, footprint, pins, lcsc="", note=""):
    PARTS.append(dict(ref=ref, symbol=symbol, value=value, footprint=footprint,
                      pins={str(k): v for k, v in pins.items()}, lcsc=lcsc, note=note, block=BLOCK))


def R(ref, value, a, b, lcsc="", fp=R0603, note=""):
    part(ref, "Device:R", value, fp, {1: a, 2: b}, lcsc, note)


def C(ref, value, a, b, lcsc="", fp=C0603, note=""):
    part(ref, "Device:C", value, fp, {1: a, 2: b}, lcsc, note)


def TPt(ref, net):
    part(ref, "Connector:TestPoint", net, TP, {1: net})


# ---------------------------------------------------------------- 1. power input
block("Power input")
part("J2", "Connector_Generic:Conn_01x04", "Micro-Fit 1x4 PWR A + K-CAN",
     "Connector_Molex:Molex_Micro-Fit_3.0_43650-0400_1x04_P3.00mm_Horizontal",
     {1: "GND", 2: "VIN_A_RAW", 3: "KCAN_L", 4: "KCAN_H"}, "C277684")
part("J6", "Connector_Generic:Conn_01x03", "Micro-Fit 1x3 PWR B + IGN",
     "Connector_Molex:Molex_Micro-Fit_3.0_43650-0300_1x03_P3.00mm_Horizontal",
     {1: "GND", 2: "VIN_B_RAW", 3: "IGN_IN"}, "C503478",
     "three ways on purpose: the four-way J2 plug does not fit here")
for side, f, tvs, d, bleed in (("A", "F1", "D1", "D2", "R1"), ("B", "F2", "D3", "D4", "R2")):
    part(f, "Device:Fuse", "3A slow-blow 32V 1206", "Fuse:Fuse_1206_3216Metric",
         {1: f"VIN_{side}_RAW", 2: f"VIN_{side}"}, "", "Bourns SF-1206S300-2, slow blow (LCSC number from the table below)")
    part(tvs, "Device:D_TVS", "SMBJ33CA", "Diode_SMD:D_SMB", {1: f"VIN_{side}", 2: "GND"}, "",
         "bidirectional: does not conduct at a 35 V suppressed load dump, nor with the battery reversed. Clamps at up to 53.3 V: U1 63 V, D2/D4 100 V")
    part(d, "Device:D_Schottky", "SS510 (100V 5A)", "Diode_SMD:D_SMC", {1: "12V_SYS", 2: f"VIN_{side}"}, "")
    R(bleed, "4.7k", f"VIN_{side}", "GND", fp="Resistor_SMD:R_1206_3216Metric", note="bleed: diode leakage must not fake a present input; 0.14 W at a 26 V jump start, so 1206 (0.25 W)")
part("C1", "Device:C_Polarized", "220uF 50V", "Capacitor_SMD:CP_Elec_10x10.5",
     {1: "12V_SYS", 2: "GND"}, "C242073")
C("C2", "1uF 50V", "12V_SYS", "CMID1", fp=C0805)
C("C3", "1uF 50V", "CMID1", "GND", fp=C0805)
C("C4", "100nF 50V", "12V_SYS", "CMID2")
C("C5", "100nF 50V", "CMID2", "GND")

# ---------------------------------------------------------------- 2. 5 V buck (LMR51635XF)
# Synchronous: no external diode, so the hot loop is only the input capacitors and the chip. Datasheet TI SLUSF64B. "XF" = 400 kHz, forced PWM. Soft start (4 ms) and compensation are internal.
block("5 V buck")
part("U1", "custom:LMR51635", "LMR51635XFDDCR", "Package_TO_SOT_SMD:TSOT-23-6",
     {1: "BUCK_FB", 2: "BUCK_EN", 3: "12V_SYS", 4: "GND", 5: "BUCK_SW", 6: "BUCK_BOOT"}, "C45262769",
     "EN from the divider R88/R89, pulled low by the over-voltage comparator U14")
R("R88", "100k 1%", "12V_SYS", "BUCK_EN", note="EN = 0.333 x VIN: on above 4.05 V at the latest; 17.8 V at a 53.3 V clamp, below U14's 36 V limit (EN straight from 12 V would exceed it)")
R("R89", "49.9k 1%", "BUCK_EN", "GND")
C("C40", "1nF C0G", "BUCK_EN", "GND", note="right at U1 pin 2: EN is a 33 k node next to the switch node")
C("C6", "10uF 50V", "12V_SYS", "GND", "C13585", C1206)
C("C7", "10uF 50V", "12V_SYS", "GND", "C13585", C1206)
C("C8", "100nF 50V", "12V_SYS", "GND")
C("C9", "100nF", "BUCK_BOOT", "BUCK_SW", note="CBOOT 0.1 uF (datasheet)")
R("R4", "84.5k 0.1%", "5V", "BUCK_FB", note="RFBT; the datasheet allows 10 k to 100 k")
R("R5", "16k 0.1%", "BUCK_FB", "GND", note="RFBB, 0.8 V x (1 + 84.5/16) = 5.03 V; 4.95-5.10 V with every tolerance (transceiver VCC 4.75-5.25 V). One set with R55-R57, R90, R91: check.py five_volt_margins()")
part("L1", "Device:L", "10uH Isat>=3A", "Inductor_SMD:L_Bourns_SRN6045TA", {1: "BUCK_SW", 2: "5V"}, "",
     "ripple about 0.8 A p-p at 14 V in; saturates at 4.6 A, below the 6 A peak limit: only matters with a shorted output")
for _c in ("C11", "C12", "C14", "C15", "C16"):
    C(_c, "22uF 25V", "5V", "GND", "C12891", C1206, note="5 x 22 uF: about 75 uF after DC bias (assumed 15 uF each); table 8-2 wants 2 x 33 uF after derating")
part("LED3", "Device:LED", "green 5V", LED0603, {1: "LED3_K", 2: "5V"})
R("R6", "2.2k", "LED3_K", "GND")

# ---------------------------------------------------------------- 3. Pico 2 W
block("Pico")
part("U2", "MCU_Module:RaspberryPi_Pico", "Pico 2 W (socketed)", "Module:RaspberryPi_Pico_Common_THT", {
    1: "CAN_TXD", 2: "CAN_RXD", 3: "GND", 4: "BGE_REQ", 5: "STBN", 6: "FR2_TXD", 7: "FR2_TXEN",
    8: "GND", 9: "FR2_RXD", 10: "WD_SET1_RB", 11: "FR3_RXD", 12: "FR3_TXEN", 13: "GND", 14: "FR3_TXD",
    15: "A_OK", 16: "B_OK", 17: "HWOK_RB", 18: "GND", 19: "IGN_SENSE", 20: "WDI", 21: "FR4_TXD",
    22: "RELAY_REQ_1", 23: "GND", 24: "RELAY_REQ_2", 25: "COIL_SENSE", 26: "LED2_A", 27: "FR4_RXD",
    28: "GND", 29: "FR4_TXEN", 30: "RUN", 31: "FR1_RXD", 32: "FR1_TXEN", 33: "GND", 34: "FR1_TXD",
    35: "NC_ADC_VREF", 36: "3V3", 37: "NC_3V3_EN", 38: "GND", 39: "VSYS", 40: "NC_VBUS"},
    "", "two 1x20 female headers; GPIO as v1 / pico-flexray")
part("D6", "Device:D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", {1: "VSYS", 2: "5V"}, "",
     "5 V to VSYS, as v1 (USB and board can both feed the Pico)")
part("LED2", "Device:LED", "LED2 GP20", LED0603, {1: "LED2_K", 2: "LED2_A"})
R("R8", "1k", "LED2_K", "GND")
C("C13", "10uF", "3V3", "GND", fp=C0805)

# ---------------------------------------------------------------- 4. FlexRay transceivers
block("FlexRay")
# Each link's transmitters are enabled only together with its own relay request: BGE pin on RELAY_n, not on
# the common BGE. A link that is not split can no longer be driven by mistake.
SIDES = (  # ref, firmware channel, bus net prefix, ESD ref
    ("U3", "FR1", "CAR1", "D7"), ("U4", "FR2", "MOD1", "D8"),
    ("U5", "FR3", "CAR2", "D9"), ("U6", "FR4", "MOD2", "D10"))
n = 50
for ref, ch, bus, esd in SIDES:
    part(ref, "custom:NCV7383", "NCV7383DB0R2G", "Package_SO:TSSOP-14_4.4x5mm_P0.65mm", {
        1: "3V3", 2: f"{ch}_TXD", 3: f"{ch}_TXEN", 4: f"{ch}_RXD", 5: f"RELAY_{bus[3]}", 6: "STBN",
        7: f"NC_{ref}_SCK", 8: f"NC_{ref}_SDO", 9: f"NC_{ref}_CSN", 10: f"NC_{ref}_ERRN",
        11: "GND", 12: f"{bus}_M", 13: f"{bus}_P", 14: "5V"}, "C904660",
        "SPI pins open: latched mode by default (datasheet); ERRN unused as v1")
    C(f"C{n}", "100nF", "5V", "GND", note=f"{ref} VCC")
    C(f"C{n+1}", "4.7uF", "5V", "GND", "C19666", note=f"{ref} VCC bulk")
    C(f"C{n+2}", "100nF", "3V3", "GND", note=f"{ref} VIO")
    R(f"R{20 + (n - 50) // 3}", "10k", f"{ch}_TXEN", "3V3", note="TXEN high = transmitter off while the Pico pin floats")
    part(esd, "custom:DESD1FLEX2SOQ", "ESD2CAN24DBZRQ1", SOT23,
         {1: f"{bus}_P", 2: f"{bus}_M", 3: "GND"}, "", "pins 1/2 lines, 3 ground (TI SLVSFW5D table 4-1); 3 pF typical, 5 pF max per line")
    n += 3

# ---------------------------------------------------------------- 5. supervision
block("Supervision")
part("U7", "Power_Supervisor:TPS3430WDRC", "TPS3430WDRCR", "Package_SON:VSON-10-1EP_3x3mm_P0.5mm_EP1.65x2.4mm", {
    1: "3V3", 2: "WD_CWD", 3: "3V3", 4: "NC_WD_CRST", 5: "GND", 6: "WD_SET1", 7: "WDI",
    8: "WDO", 9: "NC_WD_NC", 10: "3V3", 11: "GND"}, "C2870545",
    "SET0=1; SET1 high with 5 V (window 1/2), low without 5 V (watchdog off); CRST open = 200 ms")
C("C30", "1nF C0G", "WD_CWD", "GND", note="tWDU about 132 ms typ")
C("C31", "100nF", "3V3", "GND")
R("R30", "1k", "5V", "WD_SET1", note="low values on purpose: SET1 VIL is only 0.25 V, and on USB-only power the 5 V net is fed by D6's reverse leakage; 1.6 mA from 5 V")
R("R31", "2.2k", "WD_SET1", "GND", note="3.44 V with 5 V present (VIH 0.8 V); with 5 V missing the net needs about 160 uA of leakage to reach 0.25 V")
R("R35", "4.7k", "WD_SET1", "WD_SET1_RB", note="GP7 reads SET1: an open R30 would silently disable the watchdog; 4.7k keeps the total pull-down below 8.2k (RP2350 erratum E9)")
R("R64", "100k", "WDI", "GND", note="WDI must not float (datasheet)")
R("R32", "10k", "WDO", "3V3", note="WDO pull-up")
part("JP1", "Jumper:SolderJumper_2_Bridged", "WDO->RUN", "Jumper:SolderJumper-2_P1.3mm_Bridged_RoundedPad1.0x1.5mm",
     {1: "WDO", 2: "RUN"}, "", "closed: watchdog resets the Pico. Open only for unmodified firmware with JP2")

part("U8", "Comparator:LM2901", "LM2901B", "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm", {
    # unit 1: input A, unit 2: input B, unit 3: rail, unit 4: 5 V, unit 5: power
    2: "A_OK", 4: "VREF", 5: "SNS_A",
    1: "B_OK", 6: "VREF", 7: "SNS_B",
    13: "RAIL_OK", 10: "VREF", 11: "SNS_RAIL",
    14: "V5_OK", 8: "VREF", 9: "SNS_5V",
    3: "CMP_VCC", 12: "GND"}, "", "open-collector; + input = sense, - input = VREF. B version: 5.5 mV offset over temperature instead of 15 mV")
R("R33", "680 0.5W", "12V_SYS", "CMP_VCC", fp="Resistor_SMD:R_0805_2012Metric",
  note="limits the zener current when the TVS clamps (LM2901 abs max 36 V, SMBJ33CA clamps up to 53.3 V)")
part("D22", "Device:D_Zener", "BZT52C27", "Diode_SMD:D_SOD-123", {1: "CMP_VCC", 2: "GND"}, "",
     "27 V (25.1-28.9 V over tolerance): keeps the LM2901 supply below its 36 V abs max when the TVS clamps (about 16 mA, 0.45 W during a 35 V load dump; about 55 mA, 1.5 W for a millisecond pulse at 53 V); no conduction at a 24-26 V jump start")
C("C32", "100nF 50V", "CMP_VCC", "GND")
part("U9", "custom:LM4040_SOT23", "LM4040-2.5", SOT23, {1: "VREF", 2: "GND", 3: "GND"}, "", "pin 3 tied to the anode, as the datasheet recommends near switching noise (SNOS633N)")
R("R34", "10k", "CMP_VCC", "VREF", note="about 0.5-1.2 mA over 9-16 V (R33 drops 1.5-3.3 V)")
for i, (sense, src, out, rt, rb, rh, pull, cl) in enumerate((
        ("SNS_A", "VIN_A", "A_OK", "30k 1%", "10k 1%", "200k", "3V3", "D11"),
        ("SNS_B", "VIN_B", "B_OK", "30k 1%", "10k 1%", "200k", "3V3", "D12"),
        ("SNS_RAIL", "12V_SYS", "RAIL_OK", "30k 1%", "10k 1%", "200k", "PU5", "D13"),
        ("SNS_5V", "5V", "V5_OK", "15k 0.1%", "16k 0.1%", "2M 1%", "PU5", "D14"))):
    base = 40 + 5 * i
    R(f"R{base}", rt, src, sense, note="threshold about 10.4 V rising / 9.9 V falling" if i < 3 else "threshold about 4.86 V rising / 4.84 V falling")
    R(f"R{base+1}", rb, sense, "GND")
    R(f"R{base+2}", rh, out, sense, note="hysteresis")
    if pull == "3V3":
        R(f"R{base+3}", "10k", out, "3V3")
    else:  # pulled up from 5 V through a divider: low whenever 5 V is missing
        R(f"R{base+3}", "10k", "5V", out)
        R(f"R{base+4}", "20k", out, "GND")
    C(f"C{35 + i}", "100nF", sense, "GND", note="filter: no HWOK drop on short spikes")
    # D13 and D14 stay empty: their leakage when hot would shift the thresholds that decide HWOK, and these two rails never
    # go negative (behind D2/D4, and behind the converter). D11 and D12 see a reversed battery and are needed.
    part(cl, "Device:D_Schottky", "BAT54" if i < 2 else "not fitted", "Diode_SMD:D_SOD-323", {1: sense, 2: "GND"}, "",
         "keeps the comparator input above -0.3 V" if i < 2 else "leave empty")
part("JP2", "Connector_Generic:Conn_01x02", "LISTEN", "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
     {1: "RAIL_OK", 2: "GND"}, "C492401", "cap fitted: HWOK forced low, board can only listen. A header, so no soldering is needed")

# Over-voltage cut-off on 5 V: an open R4 or a shorted FB would otherwise drive 5 V towards 12 V.
# One output switches the converter off, the other forces RAIL_OK low (bypass).
# Supply: from CMP_VCC through D27, so that U14 is awake BEFORE 5 V rises. An LM2903 pulls its outputs low
# while its supply is too low or both inputs are above range (TI SNOAA35F 6.8, 6.10); fed from 5 V alone it would hold
# the converter off for ever. D28 from 5 V keeps it alive when CMP_VCC is lost (R33 open, C32 or D22 shorted): VREF is
# gone then, and U14 shuts the board down instead of letting every monitor report "OK".
# R93/D26 pull OV_REF down while EN is held low, so the converter restarts only after 5 V has fallen to about 2.4 V.
part("U14", "Comparator:LM2903", "LM2903", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", {
    3: "OV_REF", 2: "SNS_OV", 1: "RAIL_OK",
    5: "OV_REF", 6: "SNS_OV", 7: "BUCK_EN",  # not RAIL_OK: pin 8 beside it carries about 9 V, too much for U10
    8: "OV_VCC", 4: "GND"}, "", "open-collector; - inputs = 5 V divided, + inputs = 2.5 V reference")
part("D27", "Device:D", "1N4148W", "Diode_SMD:D_SOD-123", {1: "OV_VCC", 2: "CMP_VCC"}, "", "U14 supply before 5 V is up")
part("D28", "Device:D", "1N4148W", "Diode_SMD:D_SOD-123", {1: "OV_VCC", 2: "5V"}, "", "U14 supply if CMP_VCC is lost")
# two in series, as C2-C5: one shorted capacitor here would pull CMP_VCC down through D27 and silence every monitor
C("C41", "100nF 50V", "OV_VCC", "OV_MID", fp=C0402, note="U14 supply, up to 29 V")
C("C44", "100nF 50V", "OV_MID", "GND", fp=C0402)
R("R90", "16.9k 0.1%", "5V", "SNS_OV", note="trips at 5.32 V nominal, 5.21-5.42 V over tolerance; normal 5 V is at most 5.10 V, limit of the transceivers and the Pico 5.5 V")
R("R91", "15k 0.1%", "SNS_OV", "GND")
C("C42", "100pF C0G", "SNS_OV", "GND", note="0.8 us only: every microsecond of delay costs about 0.05-0.1 V of overshoot")
R("R92", "10k 1%", "VREF", "OV_REF")
C("C45", "1nF 50V", "OV_REF", "GND", fp=C0402, note="keeps spikes off the reference: a false trip would stop the converter")
R("R93", "2.2k", "OV_REF", "OV_HOLD")
part("D26", "Device:D", "1N4148W", "Diode_SMD:D_SOD-123", {1: "BUCK_EN", 2: "OV_HOLD"}, "", "conducts only while U14 holds EN low")

part("U10", "74xGxx:74LVC1G11", "74LVC1G11", "Package_TO_SOT_SMD:SOT-23-6",
     {1: "WDO", 3: "RAIL_OK", 6: "V5_OK", 4: "HWOK", 5: "3V3", 2: "GND"}, "")
C("C33", "100nF", "3V3", "GND")
R("R60", "1k", "HWOK", "HWOK_RB")
R("R94", "4.7k", "HWOK", "GND", note="right at U11 pin 2. HWOK has a pull-down at every gate that listens to it (R94, R98, R99): one broken track or via, or an open joint at U10, must read \"not OK\", also with the leakage of the Pico pin (erratum E9)")
part("U11", "74xx:74LS08", "74LVC08", "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm", {
    1: "HWOK", 2: "BGE_RQ", 3: "BGE",  # HWOK away from the output: a solder bridge must not latch it
    4: "RELAY_RQ_1", 5: "BGE", 6: "RELAY_1",
    9: "RELAY_RQ_2", 10: "BGE", 8: "RELAY_2",
    12: "HWOK_L", 13: "HWOK_L", 11: "HWOK_LED",
    14: "3V3", 7: "GND"}, "", "74LVC08 (3.3 V); symbol from 74LS08, same pinout")
C("C34", "100nF", "3V3", "GND")
# 1 k between the Pico and the gates: a solder bridge between HWOK and a request pin is then won by U10, so a
# lost HWOK still releases the relays. Level at the gates 3.3 V x 4.7 / 5.7 = 2.7 V (needs 2.0 V).
R("R95", "1k", "BGE_REQ", "BGE_RQ")
R("R96", "1k", "RELAY_REQ_1", "RELAY_RQ_1")
R("R97", "1k", "RELAY_REQ_2", "RELAY_RQ_2")
R("R61", "4.7k", "BGE_RQ", "GND", note="strong pull-down (RP2350 erratum E9)")
R("R100", "10k", "HWOK", "HWOK_L", fp=R0402, note="no solder bridge at the LED gate can hold HWOK up: U10 wins against 10 k")
part("LED4", "Device:LED", "HWOK", LED0603, {1: "LED4_K", 2: "HWOK_LED"})
R("R65", "1k", "LED4_K", "GND")
for i, net in ((5, "RELAY_1"), (6, "RELAY_2")):
    part(f"LED{i}", "Device:LED", net, LED0603, {1: f"LED{i}_K", 2: net})
    R(f"R{61 + i}", "1k", f"LED{i}_K", "GND")
R("R62", "4.7k", "RELAY_RQ_1", "GND")
R("R63", "4.7k", "RELAY_RQ_2", "GND")
for i, net in enumerate(("12V_SYS", "5V", "3V3", "HWOK", "WDI", "WDO", "BGE", "RELAY_1", "RELAY_2", "GND")):
    TPt(f"TP{10 + i}", net)

# ---------------------------------------------------------------- 6. bypass relays
block("Relays")
# Relay:G6K-2 symbol: 1/8 coil (1 = +), 3 COM1, 2 NC1, 4 NO1, 6 COM2, 7 NC2, 5 NO2.
# Two switches per coil, one on each side. Above: Q4/Q5 (P-channel), on only while RELAY_REQ_n AND HWOK, made
# by U12/U13. Below: Q1/Q2, on only while RELAY_n = RELAY_REQ_n AND BGE, made by U11. So no single short of a transistor
# or of a coil wire to ground or 5 V holds a link split once its request or HWOK is gone.
# U12/U13 have open-drain outputs: without supply or without their ground pin they cannot pull the gate low.
for link, k, q, qh, uh, rg, ch, ds, rh in ((1, "K1", "Q1", "Q4", "U12", "R78", "C39", "D24", "R98"),
                                             (2, "K2", "Q2", "Q5", "U13", "R79", "C43", "D25", "R99")):
    car, mod = f"CAR{link}", f"MOD{link}"
    part(k, "Relay:G6K-2", "G6K-2F-Y DC5", "Relay_SMD:Relay_DPDT_Omron_G6K-2F-Y", {
        1: f"{k}_HI", 8: f"{k}_COIL",
        3: f"{car}_P", 2: f"{mod}_P", 4: f"{k}_T1",
        6: f"{mod}_M", 7: f"{car}_M", 5: f"{k}_T2"}, "C2982926",
        "unpowered: CAR-MOD joined; powered: split, each side terminated")
    R(f"R{66 + 4*link}", "100 1%", f"{k}_T1", f"{car}_M", note="car-side termination when split")
    R(f"R{67 + 4*link}", "100 1%", f"{k}_T2", f"{mod}_P", note="module-side termination when split")
    part(q, "Transistor_FET:AO3400A", "AO3400A", SOT23, {1: f"{q}_G", 2: "GND", 3: f"{k}_COIL"}, "C20917")
    R(f"R{68 + 4*link}", "100", f"RELAY_{link}", f"{q}_G")
    R(f"R{69 + 4*link}", "100k", f"{q}_G", "GND")
    part(f"D{14 + 2*link - 1}", "Device:D", "1N4148W", "Diode_SMD:D_SOD-123", {1: f"{k}_CLAMP", 2: f"{k}_COIL"}, "")
    part(f"D{14 + 2*link}", "Device:D_Zener", "BZT52C12", "Diode_SMD:D_SOD-123", {1: f"{k}_CLAMP", 2: f"{k}_HI"}, "",
         "across the coil: 12 V + 0.7 V, fast release whichever switch opens first")
    part(qh, "Transistor_FET:AO3401A", "AO3401A", SOT23, {1: f"{qh}_G", 2: "5V", 3: f"{k}_HI"}, "C15127", "high-side switch of the coil")
    R(rg, "10k", f"{qh}_G", "5V", note="off unless the gate chip pulls down")
    part(uh, "74xGxx:74LVC1G38", "74LVC1G38", "Package_TO_SOT_SMD:SOT-23-5",
         {1: f"RELAY_RQ_{link}", 2: "HWOK", 3: "GND", 4: f"{qh}_G", 5: "3V3"}, "", "NAND, open drain: low (switch on) only while both inputs are high")
    C(ch, "100nF", "3V3", "GND", note=f"{uh} supply")
    R(rh, "10k", "HWOK", "GND", note=f"right at {uh} pin 2, see R94")
    part(ds, "Device:D", "1N4148W", "Diode_SMD:D_SOD-123", {1: "COIL_OR", 2: f"{k}_HI"}, "", "read-back; also blocks the negative coil spike")
# GPIO 19 reads whether any coil has its upper switch on (was LED1). About 3.0 V when on; pull-down below 8.2 k (E9).
R("R86", "2.2k", "COIL_OR", "COIL_SENSE")
R("R87", "4.7k", "COIL_SENSE", "GND")

# ---------------------------------------------------------------- 7. connectors, comma port, ignition
block("Connectors")
part("J1", "Connector_Generic:Conn_02x02_Top_Bottom", "Micro-Fit 2x2 LINK1",
     "Connector_Molex:Molex_Micro-Fit_3.0_43045-0400_2x02_P3.00mm_Horizontal",
     {1: "MOD1_M", 2: "MOD1_P", 3: "CAR1_M", 4: "CAR1_P"}, "C122413")
part("J3", "Connector_Generic:Conn_02x03_Top_Bottom", "Micro-Fit 2x3 LINK2+AUX",
     "Connector_Molex:Molex_Micro-Fit_3.0_43045-0600_2x03_P3.00mm_Horizontal",
     {1: "AUX_L", 2: "MOD2_M", 3: "MOD2_P", 4: "AUX_H", 5: "CAR2_M", 6: "CAR2_P"}, "C127367")
part("J5", "custom:USB_C_24", "OBD-C (NOT USB)", "Connector_USB:USB_C_Receptacle_Molex_105450-0101", {
    "A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "S1": "GND",
    "A4": "COMMA_12V", "A9": "COMMA_12V", "B4": "NC_J5_B4", "B9": "NC_J5_B9",
    "A2": "KCAN_H", "A3": "KCAN_L", "A11": "CAN1_H", "A10": "CAN1_L",
    "B2": "NC_J5_B2", "B3": "NC_J5_B3", "B11": "NC_J5_B11", "B10": "NC_J5_B10",
    "A5": "NC_J5_CC1", "B5": "NC_J5_CC2", "A6": "NC_J5_A6", "A7": "NC_J5_A7", "B6": "NC_J5_B6", "B7": "NC_J5_B7",
    "A8": "SBU1", "B8": "SBU2"}, "C134092", "CAN0 = K-CAN on A2/A3. CAN1 (A11/A10) = our own CAN link to the comma. B2/B3 (CAN2) stay open on purpose: the comma may forward CAN2 to CAN0, a bus of the car. B11/B10 (CAN3, OBD) cannot be reached without tracks in the keep-out area under the shell. VBUS only on A4/A9: a plug ties all its VBUS pins, so two contacts carry it in either orientation (about 2.5 A); B4/B9 open so SBU2 (B8) can escape between the pad rows.")
part("D23", "Device:D_Zener", "SMBJ24A", "Diode_SMD:D_SMB", {1: "COMMA_12V", 2: "GND"}, "",
     "clamp for the comma behind F3: D1/D3 let 35 V through, and the comma's input limit is not known")
part("F3", "Device:Fuse", "2A slow-blow 63V 1206", "Fuse:Fuse_1206_3216Metric", {1: "12V_SYS", 2: "COMMA_12V"},
     "", "own fuse for the comma feed, right at J5; smaller than F1 and F2 so that it goes first")
R("R80", "330 0.25W", "SBU1", "GND", note="orientation for the panda; 100 ohm (v1, and about what comma asks for) took 0.25 W when the panda drives SBU1 to 5 V for its relay")
part("D20", "Device:D", "BAV21W", "Diode_SMD:D_SOD-123", {1: "IGN", 2: "IGN_IN"}, "", "200 V: negative pulses on an ignition wire exceed the 75 V of a 1N4148W")
R("R81", "10k", "IGN", "Q3_B", note="v1 used 100 ohm here (overloaded)")
R("R82", "10k", "Q3_B", "GND")
part("Q3", "Transistor_BJT:MMBT3904", "MMBT3904", SOT23, {1: "Q3_B", 2: "GND", 3: "Q3_C"}, "")
R("R83", "1k", "Q3_C", "SBU2", note="ignition on = SBU2 low, as v1")
R("R84", "10k", "IGN", "IGN_SENSE", note="9 V in = 2.7 V, above the RP2350 input-high level")
R("R85", "4.7k", "IGN_SENSE", "GND", note="RP2350 erratum E9: pull-down below 8.2k with ignition off")
part("D21", "Diode:BAT54S", "BAT54S", SOT23, {1: "GND", 2: "3V3", 3: "IGN_SENSE"}, "", "clamp to 0..3.3 V")
# CAN link to the comma (draft 6): classic CAN, the controller is software in the Pico (can2040). Panda bus 1 is on CAN1
# (A11/A10) as long as the software leaves obd_can_routing off, which is the default.
part("U15", "Interface_CAN_LIN:TJA1051T-3", "TCAN1042VDRQ1", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
     {1: "CAN_TXD", 2: "GND", 3: "5V", 4: "CAN_RXD", 5: "3V3", 6: "CCAN_L", 7: "CCAN_H", 8: "GND"}, "",
     "symbol of the TJA1051T/3, same pins; pin 8 is STB, low = normal mode. Passive without 5 V or 3.3 V; stops by itself when TXD hangs low (1.2-3.8 ms)")
C("C62", "100nF 50V", "5V", "GND", note="at U15 pin 3")
C("C63", "100nF 50V", "3V3", "GND", note="at U15 pin 5")
C("C64", "4.7uF", "5V", "GND", note="bulk for U15: up to 70 mA in steps")
R("R101", "4.7k", "CAN_TXD", "3V3", note="TXD high = silent while the Pico is empty, in reset or in its boot loader")
R("R102", "120 0.25W", "CCAN_H", "CCAN_L", fp="Resistor_SMD:R_1206_3216Metric", note="bus termination at our end; not on a bus of the car")
for _j, _w in (("JP3", "L"), ("JP4", "H")):
    part(_j, "Jumper:SolderJumper_3_Bridged12", "CAN1: comma link", "Jumper:SolderJumper-3_P1.3mm_Bridged12_RoundedPad1.0x1.5mm",
         {1: f"CCAN_{_w}", 2: f"CAN1_{_w}", 3: f"AUX_{_w}"}, "",
         "closed 1-2 in copper: J3's AUX pins are not connected. For a second car CAN bus: cut 1-2 and solder 2-3 on both jumpers")
for i, net in enumerate(("CAR1_P", "CAR1_M", "MOD1_P", "MOD1_M", "CAR2_P", "CAR2_M", "MOD2_P", "MOD2_M")):
    TPt(f"TP{30 + i}", net)

block("Power flags")
# ERC only: tell KiCad these nets are driven (by connectors, the buck and the Pico's VSYS diode).
for i, net in enumerate(("12V_SYS", "5V", "VSYS", "CMP_VCC", "OV_VCC")):
    part(f"#FLG0{i + 1}", "power:PWR_FLAG", net, "", {1: net})

block("Mechanical")
for i in range(1, 5):
    part(f"H{i}", "Mechanical:MountingHole", "M3", "MountingHole:MountingHole_3.2mm_M3", {})
for i in range(1, 4):  # marks for the placement machine, on purpose not symmetrical
    part(f"FID{i}", "Mechanical:Fiducial", "Fiducial", "Fiducial:Fiducial_1mm_Mask2mm", {})
for i in (20, 21):  # ground for a scope probe, beside the bus test points
    TPt(f"TP{i}", "GND")

# Part choices for JLCPCB assembly, all in stock there in December 2026. Key: (value, footprint name).
# The NCV7383DB0R2G was out of stock and the TLE9222PX is no longer made: the TJA1082TT is used instead.
# Its pin table (NXP TJA1082 Rev. 6, 2012-11-28) equals the NCV7383's pin for pin, including the
# pull-ups/downs and SPI mode with SCSN/SCLK open; VCC undervoltage 4.5-4.729 V, so 5.06 V is fine.
# ESD on the bus: TI ESD2CAN24-Q1. Same SOT-23 pins.
RENAME = {"NCV7383DB0R2G": "TJA1082TT"}
LCSC = {
    ("100 1%", "R_0603_1608Metric"): "C22775", ("100", "R_0603_1608Metric"): "C22775",
    ("100k 1%", "R_0603_1608Metric"): "C25803", ("100k", "R_0603_1608Metric"): "C25803",
    ("10k 1%", "R_0603_1608Metric"): "C25804", ("10k", "R_0603_1608Metric"): "C25804",
    ("1k", "R_0603_1608Metric"): "C21190", ("2.2k", "R_0603_1608Metric"): "C4190",
    ("200k", "R_0603_1608Metric"): "C25811", ("20k", "R_0603_1608Metric"): "C4184",
    ("330 0.25W", "R_0603_1608Metric"): "C441918", ("10k", "R_0402_1005Metric"): "C25744",
    ("100nF 50V", "C_0402_1005Metric"): "C307331", ("1nF 50V", "C_0402_1005Metric"): "C1523", ("BAV21W", "D_SOD-123"): "C113947",
    ("2M 1%", "R_0603_1608Metric"): "C22976", ("22k", "R_0603_1608Metric"): "C31850",
    ("30k 1%", "R_0603_1608Metric"): "C22984", ("4.7k", "R_0603_1608Metric"): "C23162",
    ("4.7k", "R_1206_3216Metric"): "C17936", ("680 0.5W", "R_0805_2012Metric"): "C543547", ("49.9k 1%", "R_0603_1608Metric"): "C23184",
    ("84.5k 0.1%", "R_0603_1608Metric"): "C705797", ("16k 0.1%", "R_0603_1608Metric"): "C326732",
    ("15k 0.1%", "R_0603_1608Metric"): "C326733", ("16.9k 0.1%", "R_0603_1608Metric"): "C861156",
    ("LM2903", "SOIC-8_3.9x4.9mm_P1.27mm"): "C7549", ("74LVC1G38", "SOT-23-5"): "C2867613",
    ("100nF 50V", "C_0603_1608Metric"): "C14663", ("100nF", "C_0603_1608Metric"): "C14663",
    ("10nF", "C_0603_1608Metric"): "C1589", ("1nF C0G", "C_0603_1608Metric"): "C163508", ("100pF C0G", "C_0603_1608Metric"): "C14858",
    ("10uF", "C_0805_2012Metric"): "C15850", ("1uF 50V", "C_0805_2012Metric"): "C28323",
    ("4.7uF", "C_0603_1608Metric"): "C19666", ("10uF 50V", "C_1206_3216Metric"): "C13585",
    ("22uF 25V", "C_1206_3216Metric"): "C12891", ("220uF 50V", "CP_Elec_10x10.5"): "C242073",
    # green (Vf about 3 V) only on 5 V; on 3.3 V through 1 k it would be dim, so red there
    ("green 5V", "LED_0603_1608Metric"): "C2986059", ("HWOK", "LED_0603_1608Metric"): "C2286",
    ("LED2 GP20", "LED_0603_1608Metric"): "C2286",
    ("RELAY_1", "LED_0603_1608Metric"): "C2286", ("RELAY_2", "LED_0603_1608Metric"): "C2286",
    ("1N4148W", "D_SOD-123"): "C81598", ("B5819W", "D_SOD-123"): "C8598",
    ("BAT54", "D_SOD-323"): "C7502694", ("BAT54S", "SOT-23"): "C47546",
    ("BZT52C12", "D_SOD-123"): "C173429", ("BZT52C27", "D_SOD-123"): "C173421", ("SMBJ24A", "D_SMB"): "C123819", ("SMBJ33CA", "D_SMB"): "C78420",
    ("SS510 (100V 5A)", "D_SMC"): "C123944",
    ("ESD2CAN24DBZRQ1", "SOT-23"): "C5736151", ("MMBT3904", "SOT-23"): "C20526",
    ("AO3400A", "SOT-23"): "C20917", ("LM4040-2.5", "SOT-23"): "C111866",
    ("LM2901B", "SOIC-14_3.9x8.7mm_P1.27mm"): "C22427890", ("74LVC08", "SOIC-14_3.9x8.7mm_P1.27mm"): "C468253",
    ("74LVC1G11", "SOT-23-6"): "C22046", ("10uH Isat>=3A", "L_Bourns_SRN6045TA"): "C2046332",
    ("2A slow-blow 63V 1206", "Fuse_1206_3216Metric"): "C3158638",  # SF-1206S200-2
    ("3A slow-blow 32V 1206", "Fuse_1206_3216Metric"): "C1972473",  # Bourns SF-1206S300-2, "Slow Blow" in its datasheet;
    # 0437003.WR (C99539) is a fast-acting fuse (Littelfuse 437 datasheet title)
    # C2982926 (same part) is "Standard Only" at JLCPCB; C47190 is accepted in Economic PCBA
    ("G6K-2F-Y DC5", "Relay_DPDT_Omron_G6K-2F-Y"): "C47190",
    ("LMR51635XFDDCR", "TSOT-23-6"): "C45262769",
    ("TJA1082TT", "TSSOP-14_4.4x5mm_P0.65mm"): "C2674434",
    ("TPS3430WDRCR", "VSON-10-1EP_3x3mm_P0.5mm_EP1.65x2.4mm"): "C2870545",
    ("OBD-C (NOT USB)", "USB_C_Receptacle_Molex_105450-0101"): "C134092",
    ("TCAN1042VDRQ1", "SOIC-8_3.9x4.9mm_P1.27mm"): "C485806", ("120 0.25W", "R_1206_3216Metric"): "C17909",
}
for _p in PARTS:
    _p["value"] = RENAME.get(_p["value"], _p["value"])
    _key = (_p["value"], _p["footprint"].split(":")[-1])
    if _key in LCSC:
        _p["lcsc"] = LCSC[_key]


def nets():
    out = {}
    for p in PARTS:
        for pin, net in p["pins"].items():
            out.setdefault(net, []).append((p["ref"], pin))
    return out


if __name__ == "__main__":
    import collections
    ns = nets()
    print(len(PARTS), "parts,", len(ns), "nets")
    for net, members in sorted(ns.items()):
        if len(members) < 2 and not net.startswith("NC_"):
            print("single-pin net:", net, members)
    refs = collections.Counter(p["ref"] for p in PARTS)
    print("duplicate refs:", [r for r, c in refs.items() if c > 1])

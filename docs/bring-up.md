# Bring-up

Test plan for the first boards. **None of it has been carried out yet.** The expected values are calculated.

You need a multimeter and a bench supply with an adjustable current limit. A two-channel oscilloscope is needed from step 5, and for the overvoltage test in step 2.

**Connecting 12 V:** use a plug on J2 (Molex 43645-0400) for input A and on J6 (43645-0300) for input B, pin 1 ground, pin 2 +12 V on both. Pre-crimped leads such as Molex 79758-0012, cut in the middle, need no crimp tool. TP10 is no substitute, because it bypasses the fuse and the diode. Check without power first: ground lead to TP19 about 0 ohm, 12 V lead to TP19 3.6 to 4.35 kohm with the red probe on TP19, and about 0.3 to 0.5 V in diode mode from the 12 V lead (+) to TP10 (-).

**Never connect a computer or a charger to J5.** It looks like USB-C but carries 12 V. "USB" below means the Pico's own port.

## 1. Without power

- [ ] Compare the board with the renders of the [top](images/board_top.png) and the [bottom](images/board_bottom.png). The renders show parts at D13 and D14, but both places must be empty. Look for solder bridges at J5, U7 and the transceivers.
- [ ] No short from `12V_SYS` (TP10), `5V` (TP11) or `3V3` (TP12) to ground (TP19). For a scope probe on the bus, TP20 and TP21 are ground pads close to the FlexRay test points.
- [ ] J2 pins 3 and 4, and J3 pins 1 and 4, are open to all of those. Both ends of R102 (the CAN link to the comma) read above 3 kohm to all of those: U15 gives a finite reading, a solder bridge reads near 0. The CAN pads of J5 sit 0.2 mm from its 12 V and ground pads. Pad A8 (SBU1) of J5 also sits next to 12 V: it must read about 330 ohm to ground and be open to 12 V.
- [ ] J1 pins 1 to 4, and J3 pins 2, 3, 5 and 6, have no short to any of those. A high but finite reading is normal. A solder bridge at a transceiver would load the car's bus even in bypass.
- [ ] J1: pins 1 to 3 and 2 to 4 are connected. Pins 1 to 2 and 3 to 4 are not shorted.
- [ ] J3: pins 2 to 5 and 3 to 6 are connected. Pins 2 to 3 and 5 to 6 are not shorted.
- [ ] Resistors that only matter when something else fails, measured in the empty Pico sockets: pins 4, 22 and 24 to ground 5.7 kohm, pin 17 to ground 3.4 kohm (4.2 or 6 means that one of R94, R98, R99 is missing), pin 25 to ground 4.7 kohm, pin 19 to ground about 4.1 kohm, pins 7, 12, 29 and 32 to pin 36 10 kohm.
- [ ] With a USB-C breakout board in J5: R102 pin 1 to A11 and pin 2 to A10 below 2 ohm. After that, J3 pin 4 to A11 and pin 1 to A10 open.
- [ ] All four shell tabs of J5 are soldered. They get no solder paste.
- [ ] Both ends of every small part are soldered (magnifier).
- [ ] The moulded pin numbers of the plugs match the [pinout](cable.md).

## 2. 12 V without the Pico

Take the Pico out of its sockets. A fault in the converter could otherwise destroy it.

- [ ] Apply 12 V to input A with a 50 mA limit, then raise the limit slowly.
- [ ] `5V` (TP11) reads **4.95 to 5.15 V** (without a load it sits 30 to 60 mV higher than in use). Stop at any other value and look at R4, R5 and U1. If the rail hangs below 1 V, look at U14: its pin 8 must sit 1.5 to 4 V below the 12 V rail before 5 V rises.
- [ ] Every hole of the empty Pico sockets stays below 3.6 V, except pin 39 (VSYS, close to the 5 V rail while the Pico is out). A solder bridge from a 9 V or 12 V pin would otherwise destroy the Pico.
- [ ] Repeat with input B.
- [ ] No relay clicks during this, and J1 pins 1 to 3 and 2 to 4 stay connected. One shorted switch or coil wire is not enough for a click, so a click means at least two faults. Step 6 finds single ones.
- [ ] Overvoltage cut-off: hold a 47 k resistor in parallel with R90. The trip point falls to about 4.6 V, so the 5 V rail must switch off and try again, over and over. On a scope, `RAIL_OK` (JP2 pin 1) must drop at the trip, while 5 V is still above 4 V. Later it is low in any case, because it gets its high level from 5 V. Without the resistor the rail must stay on.

## 3. USB only

Fit the Pico with its USB end toward the top edge of the board, pin 1 at the square pad. Turned round it can be destroyed. Connect only USB.

- [ ] No relay clicks, and `HWOK` (TP13) is low.
- [ ] `5V` stays below about 0.3 V.
- [ ] `WD_SET1` (at R31) stays below 0.25 V, so the watchdog is off.
- [ ] Note the idle level on the FlexRay pins of J1.
- [ ] Flash test firmware that kicks the watchdog and can set each request by itself. The later steps need it.

## 4. Supply monitors

- [ ] **The cap test.** 12 V on, firmware that kicks the watchdog and never requests a relay, no bus connected: LED4 (`HWOK`) is **on without** the cap on JP2 and **off with** it. If LED4 never comes on, the test proves nothing. Low `HWOK` on USB power proves nothing either: it is always low there.
- [ ] With 12 V on input A only, `B_OK` is low. With input B only, `A_OK` is low. Measure on the Pico's pins 15 (`A_OK`) and 16 (`B_OK`). This shows that the comparators really work. Repeat it before every new stage: one failed part (R33, C32, D22, U9 or the supply pin of U8) makes them all report OK.
- [ ] With firmware that kicks the watchdog, `HWOK` (TP13) goes high at about 10.4 V (10.15 to 10.55 V) and drops at about 9.9 V (9.69 to 10.10 V), **measured at TP10**. The supply itself reads about 0.3 to 0.5 V more, because of the input diode.
- [ ] With `HWOK` high, hold 47 k across R56. The 5 V monitor then switches on only at about 5.7 V, so `HWOK` must go low.
- [ ] Lower 12 V to 6, 5 and 4.5 V and bring it back fast. The Pico may restart, but the board must always recover and no relay may click.

## 5. Watchdog

- [ ] Kicks every 96 ms keep `WDO` (TP15) high.
- [ ] Stop the kicks: `WDO` goes low, `HWOK` (TP13) falls with it, the Pico resets **once**, and the board recovers without a reset loop.

## 6. Relays and gates

- [ ] A relay request without `BGE_REQ` raises `COIL_SENSE` (GPIO 19) to about 3 V and moves no relay.
- [ ] While only the relay request is on, the link is still joined: J1 pins 1 to 3 and 2 to 4 below 1 ohm. If not, the lower switch or a coil wire is shorted to ground. Same for link 2.
- [ ] `BGE_REQ` alone moves no relay.
- [ ] Both together split the link. J1 pins 1 to 2 and 3 to 4 then read about 100 ohm (measure with the bus disconnected).
- [ ] Remove 12 V while a link is split, and measure the release time.
- [ ] Stop the kicks while a link is split, and measure the time from the last kick until the contacts have closed.
- [ ] With 12 V on, no request and the supply limited to 150 mA, briefly join drain and source of Q1 (pins 3 and 2), then connect K1 pin 8 to ground, then join drain and source of Q4. The relay must not click in any of the three cases. Same for Q2, K2 and Q5.
- [ ] With test firmware that keeps its requests whatever `HWOK` does: short Q1, split link 1, then put the cap on JP2. The relay must release. Same with Q4 shorted. (Stopping the kicks proves less: it also resets the Pico, which releases the relay by itself.)
- [ ] With the cap on JP2, a relay request alone must leave `COIL_SENSE` low. With `BGE_REQ` and both relay requests on, TP16, TP17 and TP18 must stay below 0.4 V. This finds a lifted `HWOK` pin at U11.
- [ ] With a link split, put the cap on JP2: `HWOK` falls below 0.4 V. Fit the cap after the split, not before: that is the case that matters.
- [ ] Put the cap on JP2: `HWOK` stays low, and no combination of requests moves a relay. Remove the cap afterwards.

## 7. Converter

- [ ] Ramp 12 V up from 0 V in 1 s and in 10 s. The rail must start cleanly every time, and no relay may click.
- [ ] Ripple on `5V`, the start-up curve, and ringing on the switch node (U1 pin 5).
- [ ] Temperature of U1 and L1 after 30 minutes at full load.

## 8. FlexRay on the bench

- [ ] Forward traffic between two nodes, or replay a recording, for several hours without a lost frame.
- [ ] Compare the waveform in bypass with that of a plain wire. Every bit should stay beyond 400 mV, plus or minus, for at least 60 ns (the limits in the TJA1082 datasheet), and the idle bus within about 30 mV of zero.
- [ ] Count the frames lost when a link is split and when it is joined again.
- [ ] Cut the power, hang the firmware and pull a plug while frames are being forwarded.

Continue only as described in [safety.md](safety.md#before-a-link-is-split-in-a-car).

Please share your results, including the bad ones, in an issue.

# Bring-up

Test plan for the first boards. **None of it has been carried out yet.** The expected values are calculated.

You need a multimeter and a bench supply with an adjustable current limit. A two-channel oscilloscope is needed from step 5.

## 1. Without power

- [ ] Compare the board with the renders of the [top](images/board_top.png) and the [bottom](images/board_bottom.png). Look for solder bridges at J5, U7 and the transceivers.
- [ ] No short from `12V_SYS` (TP10), `5V` (TP11) or `3V3` (TP12) to ground (TP19).
- [ ] J2 pins 3 and 4, and J3 pins 1 and 4, are open to all of those. The CAN pads of J5 sit 0.2 mm from its 12 V and ground pads.
- [ ] J1 pins 1 to 4, and J3 pins 2, 3, 5 and 6, have no short to any of those. A high but finite reading is normal. A solder bridge at a transceiver would load the car's bus even in bypass.
- [ ] J1: pins 1 to 3 and 2 to 4 are connected. Pins 1 to 2 and 3 to 4 are not shorted.
- [ ] J3: pins 2 to 5 and 3 to 6 are connected. Pins 2 to 3 and 5 to 6 are not shorted.
- [ ] The moulded pin numbers of the plugs match the [pinout](cable.md).

## 2. 12 V without the Pico

Take the Pico out of its sockets. A fault in the converter could otherwise destroy it.

- [ ] Apply 12 V to input A with a 50 mA limit, then raise the limit slowly.
- [ ] `5V` (TP11) reads **4.87 to 5.14 V**. Stop at any other value and look at R4, R5 and U1.
- [ ] Repeat with input B.

## 3. USB only

Fit the Pico and connect only USB.

- [ ] No relay clicks, and `HWOK` (TP13) is low.
- [ ] `5V` stays below about 0.3 V.
- [ ] `WD_SET1` (at R31) stays below 0.25 V, so the watchdog is off.
- [ ] Note the idle level on the FlexRay pins of J1.
- [ ] Flash test firmware that kicks the watchdog and can set each request by itself. The later steps need it.

## 4. Supply monitors

- [ ] With 12 V on input A only, `B_OK` is low. With input B only, `A_OK` is low. Measure on the Pico's pins 15 (`A_OK`) and 16 (`B_OK`). This shows that the comparators really work.
- [ ] With firmware that kicks the watchdog, `HWOK` (TP13) goes high at about 10.4 V (10.15 to 10.55 V) and drops at about 9.9 V (9.69 to 10.10 V), **measured at TP10**. The supply itself reads about 0.3 to 0.5 V more, because of the input diode.

## 5. Watchdog

- [ ] Kicks every 96 ms keep `WDO` (TP15) high.
- [ ] Stop the kicks: `WDO` goes low, the Pico resets **once**, and the board recovers without a reset loop.

## 6. Relays and gates

- [ ] A relay request without `BGE_REQ` does nothing.
- [ ] `BGE_REQ` alone moves no relay.
- [ ] Both together split the link. J1 pins 1 to 2 and 3 to 4 then read about 100 ohm (measure with the bus disconnected).
- [ ] Remove 12 V while a link is split, and measure the release time.
- [ ] Stop the kicks while a link is split, and measure the time from the last kick until the contacts have closed.
- [ ] With 12 V on and `BGE` (TP16) low, briefly join drain and source of Q1 (pins 3 and 2), then of Q2. The relay must not click. If it does, Q4 is shorted.
- [ ] Bridge JP2: `HWOK` stays low, and no combination of requests moves a relay. Remove the bridge afterwards.

## 7. Converter

- [ ] Ripple on `5V`, the start-up curve, and ringing on the switch node (U1 pin 5).
- [ ] Temperature of U1 and L1 after 30 minutes at full load.

## 8. FlexRay on the bench

- [ ] Forward traffic between two nodes, or replay a recording, for several hours without a lost frame.
- [ ] Compare the waveform in bypass with that of a plain wire.
- [ ] Count the frames lost when a link is split and when it is joined again.
- [ ] Cut the power, hang the firmware and pull a plug while frames are being forwarded.

Continue only as described in [safety.md](safety.md#before-a-link-is-split-in-a-car).

Please share your results, including the bad ones, in an issue.

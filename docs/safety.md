# Safety

This board can sit in a steering related data link. Read this page before you build or connect one.

**Nothing on this page has been proven on hardware.** The behaviour is what the circuit is designed to do. It has been checked by calculation and by the scripts in this repository. There is no formal safety analysis, and the board does not meet any functional safety standard.

## What should happen when something fails

| Fault | Expected result |
| --- | --- |
| Board loses all power | Relays release: car and module joined directly |
| One 12 V input fails | Board keeps running, firmware is told through `A_OK` or `B_OK` |
| The 12 V rail sags below about 9.9 V | `HWOK` drops: transmitters off, relays release |
| Firmware hangs | Watchdog trips, relays release, Pico restarts. **Only with JP1 closed**, see [JP1](firmware.md#jumper-jp1) |
| Pico is reset or removed | Requests are pulled low: bypass |
| One coil switch is shorted, or a coil wire touches ground or 5 V | The switch on the other side of the coil opens as soon as the request or `HWOK` is gone |
| The 5 V converter loses its feedback | Converter off and bypass above about 5.3 V, then a new attempt. A short peak of roughly 6 V remains, see weakness 3 |
| Only USB is connected | No 5 V rail: relays and transmitters stay off |

## Known weaknesses

These are open. Some need firmware, some a change in the next revision.

1. **A hung Pico keeps a link split for up to about 150 ms**, the watchdog time plus the relay release. The RP2350's internal watchdog should catch most hangs much sooner, in 10 to 20 ms.
2. **The board cannot see its own relays.** If a relay fails to switch, the firmware would forward frames while both sides are still joined. It has to prove the relay state from the received traffic ([firmware rule 7](firmware.md#rules)).
3. **The overvoltage cut-off on the 5 V rail limits a fault, it does not make it harmless.** With an open R4 or a shorted feedback pin the rail peaks at about 6 V for some tens of microseconds before the converter stops (calculated), and again at every retry. The limit of the transceivers and the Pico is 5.5 V. A shorted switch inside the converter is not stopped at all.
4. **The supply monitors can fail silently.** With R33 open, C32 or D22 shorted or the reference U9 shorted, every monitor reports "OK". The overvoltage circuit has a second supply from 5 V and should then shut the board down, because it sees no reference. That has not been tested.
5. **There is a gap between the 5 V monitor and the transceivers.** The monitor may trip as low as 4.46 V, while a transceiver may go to standby anywhere between 4.5 and 4.73 V. In between, a split link can be dead with `HWOK` still high.
6. **A stuck request or a stuck `HWOK` is obeyed,** and an open or stuck input of the `HWOK` gate makes one kind of fault invisible. A relay request that is itself stuck high splits its link while the other link is in use. `HWOK` stuck high switches off the supply monitoring.
7. **A welded relay contact holds a link split.** A bypass contact that fails open breaks the link.
8. **Relay release and handover have not been measured.** How many frames are lost, and how a car reacts to that, is unknown. Every split interrupts forwarding for at least 10 ms, two cycles of a 5 ms bus. A node that loses its partner's sync frames may stop sending.
9. **Long surges.** The input clamps stay silent at a 35 V suppressed load dump. An unsuppressed one (79 to 101 V) would destroy them. The comma port has its own 24 V clamp behind F3, which a long 35 V pulse can destroy. All three fuses are equal, so an input fuse may then open first: the board stops and falls back to bypass. The fuses are rated to break only 50 A at 32 V.
10. **A first shorted coil switch does nothing by itself, so it can go unnoticed.** The second one then splits the link. The [start test](firmware.md#rules) finds both kinds, if the firmware runs it.
11. **Temperature.** The Pico 2 W and the relays are rated to 70 °C, and the relays need close to the full 5 V at that temperature.
12. **A bad contact at the Pico's `RUN` pin** has the same effect as an open JP1: after a hang the link splits again in bursts.
13. **A shorted ESD diode or transceiver pin** kills the bus even in bypass. Keep the bypass plug in the car.

## Before a link is split in a car

All of these must be true, with written results:

- [ ] The full [bring-up plan](bring-up.md) has passed on this board
- [ ] JP1 is closed and JP2 is open
- [ ] The firmware follows every [rule](firmware.md#rules), including limits on steering angle and rate
- [ ] The firmware detects a relay that did not switch, tested by disconnecting a coil
- [ ] Loss of power, a hang and a pulled plug have been tried on the bench while frames were being forwarded
- [ ] The board has listened in the car, as described below, without causing any fault message

## Listening in a car

Before the board is connected to a car for the first time:

- [ ] The [bring-up plan](bring-up.md) has passed, including the tests for shorts on the bus and CAN pins
- [ ] The cap is on JP2 (`LISTEN`), and `HWOK` (TP13) stays low with 12 V connected
- [ ] The cable has passed its [continuity test](cable.md#continuity-test)
- [ ] The [bypass plug](cable.md#bypass-plug) is at hand

## Order of work

**Bench, then listening only in a parked car, then tests in a closed area with a driver ready to take over.** Changing a car's steering signals can be illegal on public roads and can void its approval and insurance.

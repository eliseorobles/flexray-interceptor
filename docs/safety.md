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
| One coil driver (Q1 or Q2) is shorted | Q4 opens the coil circuit once `BGE` is low |
| Only USB is connected | No 5 V rail: relays and transmitters stay off |

## Known weaknesses

These are open. Some need firmware, some a change in the next revision.

1. **A hung Pico keeps a link split for up to about 150 ms**, the watchdog time plus the relay release. The RP2350's internal watchdog should catch most hangs much sooner, in 10 to 20 ms.
2. **The board cannot see its own relays.** If a relay fails to switch, the firmware would forward frames while both sides are still joined. It has to prove the relay state from the received traffic ([firmware rule 7](firmware.md#rules)).
3. **There is no overvoltage protection on the 5 V rail.** An open R4 or a shorted feedback pin would drive it toward the input voltage and can destroy the transceivers and the Pico.
4. **The supply monitors can fail silently.** With R33 open, C32 or D22 shorted or the reference U9 shorted, every comparator reports "OK". `HWOK` then depends on the watchdog alone.
5. **There is a gap between the 5 V monitor and the transceivers.** The monitor may trip as low as 4.46 V, while a transceiver may go to standby anywhere between 4.5 and 4.73 V. In between, a split link can be dead with `HWOK` still high.
6. **`BGE` stuck high is a single fault that defeats `HWOK`,** as long as the firmware keeps its relay request. There is no read-back of `BGE`.
7. **A welded relay contact holds a link split.** A bypass contact that fails open breaks the link.
8. **Relay release and handover have not been measured.** How many frames are lost, and how a car reacts to that, is unknown.
9. **Long surges.** A long load dump could destroy the clamp diodes. The fuse should then open. The fuses are rated to break only 50 A at 32 V.
10. **A shorted Q4 goes unnoticed.** The firmware cannot find it, and the protection against a shorted Q1 or Q2 is then gone. Test it on the bench ([step 6](bring-up.md#6-relays-and-gates)).
11. **Temperature.** The Pico 2 W and the relays are rated to 70 °C, and the relays need close to the full 5 V at that temperature.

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
- [ ] JP2 (`LISTEN`) is bridged, and `HWOK` (TP13) stays low with 12 V connected
- [ ] The cable has passed its [continuity test](cable.md#continuity-test)
- [ ] The [bypass plug](cable.md#bypass-plug) is at hand

## Order of work

**Bench, then listening only in a parked car, then tests in a closed area with a driver ready to take over.** Changing a car's steering signals can be illegal on public roads and can void its approval and insurance.

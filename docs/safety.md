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
2. **The board cannot see its own relays.** If a relay fails to switch, or **falls back during a split** (42 of 230 simulated single faults, such as a broken coil wire), the firmware forwards frames while both sides are joined. That destroys the traffic of the whole bus until the firmware stops. No hardware on the board stops it. The firmware has to prove the relay state from the received traffic, and let go at once when frames arrive damaged ([rules 6 and 7](firmware.md#rules)). This has not been tested.
3. **The overvoltage cut-off on the 5 V rail limits a fault, it does not make it harmless.** With an open R4 or a shorted feedback pin the rail peaks at about 5.6 to 6 V and stays above 5.5 V for up to roughly 0.3 ms (calculated), and again at every retry. The limit of the transceivers and the Pico is 5.5 V. A shorted switch inside the converter is not stopped at all.
4. **The supply monitors can fail silently.** With R33 open, C32 or D22 shorted or the reference U9 shorted, every monitor reports "OK". The overvoltage circuit has a second supply from 5 V and should then shut the board down, because it sees no reference. That has not been tested. **It does not help when the supply pin of U8 is open:** then the monitors report "OK" and only the watchdog still works. [Step 4](bring-up.md#4-supply-monitors) finds this, so repeat it before every new stage.
5. **Short dips of the 5 V rail go unseen.** The monitor switches off before a transceiver can drop out (4.78 against 4.73 V, calculated), but its filter hides dips shorter than about 0.3 ms. A transceiver can react faster than that, so a split link can be dead for a moment with `HWOK` still high.
6. **A stuck request or a stuck `HWOK` is obeyed,** and an open or stuck input of the `HWOK` gate makes one kind of fault invisible. A relay request that is itself stuck high splits its link while the other link is in use. `HWOK` stuck high switches off the supply monitoring. A solder bridge between U11 pins 8 and 9 that comes while link 2 is split keeps it split until `BGE_REQ` is dropped as well, so the firmware must always [drop all requests together](firmware.md#rules). The watchdog, the supply monitors and the cap on JP2 release it too.
7. **A welded relay contact holds a link split.** A bypass contact that fails open breaks the link.
8. **Relay release and handover have not been measured.** How many frames are lost, and how a car reacts to that, is unknown. Every split interrupts forwarding for at least 10 ms, two cycles of a 5 ms bus. A node that loses its partner's sync frames may stop sending.
9. **Long surges.** The input clamps stay silent at a 35 V suppressed load dump. An unsuppressed one (79 to 101 V) would destroy them. The comma port has its own 24 V clamp (D23) behind F3, and **a suppressed load dump can already destroy it,** also with nothing plugged into J5: at 35 V it takes about 1.1 A, or 14 J in 0.4 s, if the source has 4 ohm (assumed), and more if it has less. F3 (2 A) does not open at 1.1 A. Only when D23 has failed short should F3 open, before the input fuses (3 A), and the comma port is then dead. The input fuses are rated to break only 50 A at 32 V, F3 50 A at 63 V.
10. **A first shorted coil switch does nothing by itself, so it can go unnoticed.** The second one then splits the link. The [start test](firmware.md#rules) finds both kinds, if the firmware runs it.
11. **Temperature.** The Pico 2 W and the relays are rated to 70 °C, and the relays need close to the full 5 V at that temperature. **Mount the board low and in the shade, never on the dashboard, in the sun or at a heater outlet.** The firmware should read the Pico's temperature and refuse to split a link when it is too hot ([rule 10](firmware.md#rules)).
12. **A bad contact at the Pico's `RUN` pin** has the same effect as an open JP1: after a hang the link splits again in bursts.
13. **A shorted ESD diode or transceiver pin** kills the bus even in bypass. Keep the bypass plug in the car.

## Before a link is split in a car

All of these must be true, with written results:

- [ ] The full [bring-up plan](bring-up.md) has passed on this board
- [ ] JP1 is closed and the cap is off JP2
- [ ] The [termination](design.md#termination-check) of both halves has been measured
- [ ] The firmware follows every [rule](firmware.md#rules), including limits on steering angle and rate
- [ ] The firmware detects a relay that did not switch, tested by disconnecting a coil
- [ ] Loss of power, a hang and a pulled plug have been tried on the bench while frames were being forwarded
- [ ] The board has listened in the car, as described below, without causing any fault message

## Listening in a car

Before the board is connected to a car for the first time:

- [ ] Steps 1 to 4 of the [bring-up plan](bring-up.md) have passed on this board, the cap test included, with the [listening firmware](firmware.md#listening-only)
- [ ] The firmware has all changes of the [listening firmware](firmware.md#listening-only), the one that locks `TXEN` and the text output included
- [ ] On the bench, with that firmware, the cap and FlexRay traffic on J1: `TXEN` of all four transceivers (Pico pins 7, 12, 29 and 32) never goes low. Use a scope or a logic analyzer
- [ ] The cap is on JP2 (`LISTEN`), JP1 is closed, and `HWOK` (TP13) stays low with 12 V connected
- [ ] With 12 V and the cap: TP17 and TP18 below 0.4 V, and less than 0.1 V between J1 pins 3 and 4
- [ ] Only J1 and pins 1 and 2 of J2 are wired. J3 and J5 are covered and J6 is empty. **No comma device:** it is an active node on the car's CAN buses
- [ ] The 12 V wire has its own 3 A fuse at the tap. The fuses on the board do not protect the wire
- [ ] The laptop runs on its battery

**Tap the pair, do not cut it.** J1 pin 3 to FlexRay minus, pin 4 to plus, twisted and as short as possible (aim for 0.3 m or less, our judgement). Unplugging J1 then leaves the car's link whole. If you use an intercept cable instead, the [continuity test](cable.md#continuity-test) must have passed and the [bypass plug](cable.md#bypass-plug) must be at hand.

1. Read and save the fault codes of the car.
2. Disconnect the battery as the maker describes, connect the board, reconnect. Some cars have two batteries.
3. Stay parked. At any new warning unplug J1 and stop.
4. Read the fault codes again and compare.

## Order of work

**Bench, then listening only in a parked car, then tests in a closed area with a driver ready to take over.** Changing a car's steering signals can be illegal on public roads and can void its approval and insurance.

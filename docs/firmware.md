# Firmware

No firmware is included. The board follows the pin map of [`pico-flexray`](https://github.com/dynm/pico-flexray) and its fork [`smnogar/pico-flexray`](https://github.com/smnogar/pico-flexray) (branch `fix-dropouts`), so either is a natural starting point. Neither had a license file when this was written (December 2026), so ask the authors before you redistribute modified versions.

**Unmodified firmware does not work as is.** It never kicks the watchdog, so with 12 V connected the Pico is reset about every 0.3 s. It also drives GPIO 7 as a debug output, which is an input here.

## Pin map

| GPIO | Signal | Direction | Same as `pico-flexray` |
| --- | --- | --- | --- |
| 0, 1 | UART TX, RX (J7) | out, in | no |
| 2 | `BGE_REQ`: request to enable the transmitters | out | yes |
| 3 | `STBN`: transceiver standby, high = awake | out | yes |
| 4, 5, 6 | FR2 TXD, TXEN, RXD (link 1, module side) | out, out, in | yes |
| 7 | `WD_SET1` read-back: high = watchdog active | in | no |
| 8, 9, 10 | FR3 RXD, TXEN, TXD (link 2, car side) | in, out, out | yes |
| 11, 12 | `A_OK`, `B_OK`: 12 V inputs. Only valid while `HWOK` is high: on USB power they falsely read OK | in | no |
| 13 | `HWOK` read-back | in | no |
| 14 | `IGN_SENSE`: ignition | in | no |
| 15 | `WDI`: watchdog kick, falling edge | out | no |
| 16, 22, 21 | FR4 TXD, TXEN, RXD (link 2, module side) | out, out, in | yes |
| 17, 18 | `RELAY_REQ_1`, `RELAY_REQ_2` | out | yes |
| 19 | `COIL_SENSE`: high while an upper coil switch is on | in | no |
| 20 | LED2 | out | yes |
| 26, 27, 28 | FR1 RXD, TXEN, TXD (link 1, car side) | in, out, out | yes |

`check.py` compares this map with the firmware source if you point it to a clone:

```bash
PICO_FLEXRAY_DIR=/path/to/smnogar/pico-flexray python3 scripts/check.py
```

## Rules

1. **Start kicking first.** Make one falling edge on GPIO 15 as the very first action in `main()`, without conditions, then one every 96 ms counted from it. After a watchdog reset the first kick must come within about 116 ms, boot time included. It has no earliest time, so do not wait. Next, set all TXEN high, all requests low and `STBN` high: with `STBN` low the receivers are off, and RXD shows a wake flag instead of the bus. After a reset by the *internal* watchdog the external one keeps counting from the last kick, so a second reset usually follows. It is harmless as long as the board stays in bypass.
2. **Kick only when alive.** Send a kick only if the main loop has reported since the last one. A supply fault should drop the requests, not stop the kicks.
3. **Use the internal watchdog too,** with a timeout of about 10 to 20 ms.
4. **Start in bypass.** Split a link only with `HWOK` stable, both 12 V inputs OK, `WD_SET1` high, the ignition on and the car standing still.
5. **Give the relay time.** Keep the transmitters idle for at least 10 ms after *both* the relay request and `BGE_REQ` are high. The relay does not move before that, so the wait in `pico-flexray` between the two does nothing here.
6. **Let go on any doubt.** Drop all requests when `HWOK` is lost, or when one side of a split link receives nothing valid for more than two FlexRay cycles (start with 15 ms for a 5 ms cycle). Stay in bypass until a restart.
7. **Prove the relay state from the traffic.** Both sides carry the same frames before a request and different ones after it. If not, do not forward, and report a fault.
8. **Test at every start,** with the transmitters idle and the car standing still:
   - With no request, `COIL_SENSE` must be low. High means a shorted Q4 or Q5.
   - Each relay request alone must raise `COIL_SENSE` and leave the link joined. If the link splits, Q1 or Q2 is shorted, a coil wire touches ground, or `BGE` is stuck high.
   - `BGE_REQ` alone must change nothing.

   `HWOK` is normally already high when the firmware starts, because the watchdog waits for its first timeout. That the upper switches obey `HWOK` is tested on the bench ([step 6](bring-up.md#6-relays-and-gates)).
9. **Limit what is injected.** Check angle, rate and freshness of every steering command on the board itself.

## Flashing

Flash with the board on USB power only. With 12 V present, the watchdog resets the Pico out of its bootloader within about 0.3 s. To flash with 12 V connected, JP1 has to be open.

## Jumper JP1

JP1 connects the watchdog to the Pico's reset pin. It is closed by default and **must be closed whenever a link can be split.**

With JP1 open, a hung Pico is not reset and keeps its requests high. `WDO` goes high again after about 0.2 s, so the link is split and the transmitters are enabled again, in bursts, with nobody in control.

- Open JP1 only with the cap on JP2, or with no bus connected.
- Close it with solder afterwards, and repeat the [watchdog test](bring-up.md#5-watchdog).

## Listening only

Put the cap on JP2 (`LISTEN`). `HWOK` then stays low, whatever the firmware does. To run firmware that does not kick the watchdog, also open [JP1](#jumper-jp1).

Before you connect a bus, check with 12 V that `HWOK` (TP13) stays low.

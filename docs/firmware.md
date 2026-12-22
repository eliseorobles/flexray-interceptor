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
| 19, 20 | LED1, LED2 | out | LED2 |
| 26, 27, 28 | FR1 RXD, TXEN, TXD (link 1, car side) | in, out, out | yes |

`check.py` compares this map with the firmware source if you point it to a clone:

```bash
PICO_FLEXRAY_DIR=/path/to/smnogar/pico-flexray python3 scripts/check.py
```

## Rules

1. **Start kicking first.** Kick the watchdog on GPIO 15 every 96 ms, scheduled from chip reset and not from the start of `main()`. After a watchdog reset the first kick must come within about 116 ms, boot time included.
2. **Kick only when alive.** Send a kick only if the main loop has reported since the last one. A supply fault should drop the requests, not stop the kicks.
3. **Use the internal watchdog too,** with a timeout of about 10 to 20 ms.
4. **Start in bypass.** Split a link only with `HWOK` stable, both 12 V inputs OK, `WD_SET1` high, the ignition on and the car standing still.
5. **Give the relay time.** Keep the transmitters idle for at least 10 ms after a relay request.
6. **Let go on any doubt.** Drop all requests when `HWOK` is lost, or when a split link receives nothing valid for a few milliseconds. Stay in bypass until a restart.
7. **Prove the relay state from the traffic.** Both sides carry the same frames before a request and different ones after it. If not, do not forward, and report a fault.
8. **Test at every start,** with the transmitters idle and the car standing still:
   - `BGE_REQ` alone must leave both links joined. This finds a shorted coil driver.
   - A relay request without `BGE_REQ` must also leave them joined. This finds a stuck gate.
9. **Limit what is injected.** Check angle, rate and freshness of every steering command on the board itself.

## Flashing

Flash with the board on USB power only. With 12 V present, the watchdog resets the Pico out of its bootloader within about 0.3 s. To flash with 12 V connected, JP1 has to be open.

## Jumper JP1

JP1 connects the watchdog to the Pico's reset pin. It is closed by default and **must be closed whenever a link can be split.**

With JP1 open, a hung Pico is not reset and keeps its requests high. `WDO` goes high again after about 0.2 s, so the link is split and the transmitters are enabled again, in bursts, with nobody in control.

- Open JP1 only with JP2 bridged, or with no bus connected.
- Close it with solder afterwards, and repeat the [watchdog test](bring-up.md#5-watchdog).

## Listening only

Bridge JP2 (`LISTEN`). `HWOK` then stays low, whatever the firmware does. To run firmware that does not kick the watchdog, also open [JP1](#jumper-jp1).

Before you connect a bus, check with 12 V that `HWOK` (TP13) stays low.

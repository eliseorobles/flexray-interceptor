# Changes and review

Both versions below carry the text "FlexRay v1.2" on the board. Tell them apart by the git tag.

| Tag | State |
| --- | --- |
| [`v1.2-draft2`](https://github.com/erfanatg/flexray-interceptor/tree/v1.2-draft2) | The current design, December 2026. **Please review this one.** |
| [`v1.2-draft1`](https://github.com/erfanatg/flexray-interceptor/tree/v1.2-draft1) | The first published version. **Do not build it:** one shorted coil wire can hold a link split. |

Neither has been built. Everything below is calculation, simulation or a check of the files. Nothing has been measured.

## What a reviewer could look at

Open the [schematic](../hardware/v1.2_schematic.pdf) and `hardware/v1.2.kicad_pcb`. The most useful questions, in this order:

1. **Relay drive** (schematic pages 4, 6 and 7). Can any single fault still hold a link split? The accepted ones are in [safety.md](safety.md#known-weaknesses).
2. **5 V cut-off** (page 3: U14, D26 to D28, R90 to R93; page 2: R88, R89). Does the rail start cleanly from every kind of supply, and is the retry after a trip harmless?
3. **Converter layout** (U1, L1, C6 to C16). Is the enable line, 22 mm from U14 to U1 (37 mm of track on the whole net) with about 33 kohm behind it, quiet enough where it runs?
4. **FlexRay pairs.** Four layers, JLC04161H-7628, not impedance controlled. The pairs on the bottom layer cross 6 to 7 mm of gaps in the ground above them, out of 42 mm.
5. **Handover.** Each split stops forwarding for at least 10 ms. How do real nodes react to that?
6. **Comma port.** Which input voltage does a comma device tolerate? D23 and F3 depend on the answer.
7. **Test plan.** Would the steps in [bring-up.md](bring-up.md) find a bad board, and is any of them harmful?

Please [open an issue](https://github.com/erfanatg/flexray-interceptor/issues/new?template=design_review.md) for each finding. A reference (part, net, page or coordinates) and the evidence help most: a datasheet page, a calculation or a measurement.

Known and accepted for this version, so no need to report: no ESD parts on the CAN lines, small parts with one pad solid in the ground copper, no common-mode chokes, the inductor saturating below the converter's current limit, three equal fuses.

## Draft 2, compared with draft 1

| Problem in draft 1 | Now | Checked by |
| --- | --- | --- |
| All coil switches sat on the ground side. A coil wire touching ground, or a transistor shorted from drain to gate, held a link split | Two switches per coil on opposite sides, each with its own gate chip (Q4, Q5, U12, U13) | `fault_sim.py`: 224 single faults, none holds a relay without a documented reason |
| One enable line for all four transmitters | Enabled per link, together with that link's relay | Exact pin lists in `check.py` |
| Nothing stopped the 5 V rail if the converter lost its feedback | Cut-off above 5.33 V (U14), which also forces bypass | Calculation, and a simplified simulation of start-up, supply dips and a lost feedback. The simulation is not part of this repository |
| `HWOK` floated if one joint opened, and could read as "good" | A pull-down at each gate that uses it, and 1 kohm in the request lines | Every track and via of `HWOK` broken in turn |
| Input clamps conducted during a 35 V load dump and with reversed polarity | SMBJ33CA. The comma port has its own clamp behind F3 | Datasheet values |
| J2 and J6 were the same connector | J6 has three ways. **The cable needs another plug** | `check.py` |
| 11 pF per line from the ESD parts | 3 pF (ESD2CAN24-Q1) | Datasheet values |
| Listen-only needed solder | A pin header with a cap | |
| Rules for firmware that could not be followed: the first watchdog kick, when to raise `STBN`, how long a silent link may last | Corrected in [firmware.md](firmware.md#rules) | Datasheets of the TPS3430, TJA1082 and RP2350 |

The board was placed and routed again. GPIO 19 now reads whether a coil is fed; LED1 is gone. The other pins are unchanged.

A first attempt at the 5 V cut-off was supplied from the rail that it switches off. A comparator of this type pulls its output low while its supply is too low, so the converter would never have started. D27 and D28 are there for this reason. If you change this part, check it from 0 V upwards.

# FlexRay Interceptor

A Raspberry Pi Pico 2 board that sits between two FlexRay nodes in a car, reads the traffic, and can forward or modify frames. **If it loses power, hangs or sees a bad supply, the hardware is designed to fall back to a plain wire.**

![3D render of the assembled board](docs/images/board_3d.png)

*Render from the KiCad files. The connector bodies are simplified placeholders.*

> [!WARNING]
> **Status: designed, not built, not tested.** No prototype has been made, and nothing here has been measured on hardware. The board is meant for research on a bench. It is not a safety product, it is not ASIL rated, and it must not be used to steer a car on public roads.

## The problem

Many cars use FlexRay, a 10 Mbit/s bus, for chassis and driver assistance data. Research on these systems often needs to read that traffic, and sometimes to change it. To change a frame, the bus has to be cut and a device put in between. That makes the device a single point of failure: if it crashes, loses power or hangs, the link is gone.

Existing Pico based boards show that the method works. This design keeps their firmware pin map and concentrates on what happens when something fails.

## How it works

```mermaid
flowchart LR
    CAR[Car side<br/>J1 / J3] --- K{{Relay<br/>normally closed}}
    K --- MOD[Module side<br/>J1 / J3]
    CAR --- T1[Transceiver]
    MOD --- T2[Transceiver]
    T1 <--> PICO[Pico 2 W]
    T2 <--> PICO
    PICO -- requests --> GATE[AND gates]
    PICO -- kick --> WD
    WD[Window watchdog] --> HWOK
    MON[12 V and 5 V monitors] --> HWOK
    HWOK --> GATE
    GATE -- enable --> T1 & T2
    GATE -- coil --> K
```

The firmware can only *ask* for a split link. Separate logic decides:

- `HWOK = watchdog OK AND 12 V OK AND 5 V OK`
- `BGE = firmware request AND HWOK` enables the transmitters
- `RELAY_n = firmware request AND BGE` opens the bypass of link *n*

Without power, the relay contacts join the two sides directly, and the board adds no termination to the bus.

## Which cars?

The board is not tied to one brand. It has two generic FlexRay links, two CAN pass-throughs and an ignition input, so it could fit many cars that use FlexRay. What differs from car to car is outside the board: the connectors, the wires to cut, the frame IDs and the firmware settings.

**It has not been tested in any car.** The documentation includes [one example cable](docs/cable.md#example-bmw-g05-with-sas-module), for a BMW G05.

## Highlights

| Area | Design |
| --- | --- |
| FlexRay | Two independent links, four TJA1082 transceivers, ESD protection at the connectors, pairs routed side by side |
| Fail-safe | Normally closed relay per link, 100 ohm termination only while split, second series switch for both coils |
| Supervision | TPS3430 window watchdog, four voltage comparators, hardware gating independent of the firmware |
| Power | Two separate fused 12 V inputs with surge and reverse polarity protection, synchronous 5 V converter |
| Other buses | Two CAN buses, 12 V and ignition passed to a [comma](https://comma.ai) device on an OBD-C connector |
| Board | 100 x 100 mm, 4 layers, 149 placed parts, BOM and placement files for JLCPCB |

## The board is code

The circuit is one Python file, [`scripts/circuit.py`](scripts/circuit.py). Everything else is generated from it or compared with it:

```mermaid
flowchart LR
    C[circuit.py] --> S[gen_sch.py<br/>schematic]
    C --> P[gen_pcb.py<br/>placement and critical copper]
    P --> R[route.py<br/>Freerouting]
    R --> F[finish.py<br/>stitching and silkscreen]
    F --> G[gen_fab.py<br/>order files]
    S --> K[check.py]
    F --> K
    C --> K
```

`check.py` runs KiCad's ERC and DRC and then more than 30 checks of its own. It verifies, for example, that:

- the netlists of the schematic and the board both match `circuit.py`
- the unpowered relay contacts join P to P and M to M
- transmitters and relays are driven only through the gates, with no other part on those nets
- no load current runs through the converter's sense line

The same checks run on every push, see [`.github/workflows/checks.yml`](.github/workflows/checks.yml).

![Schematic page: watchdog and hardware gating](docs/images/schematic_safety.png)

## Getting started

**Look at it:** open [`hardware/v1.2_schematic.pdf`](hardware/v1.2_schematic.pdf), or `hardware/v1.2.kicad_pro` in KiCad 9.

**Run the checks** (KiCad 9 with its Python module and standard libraries):

```bash
python3 scripts/check.py
```

Or in a container, without installing KiCad:

```bash
docker run --rm --user root -e PYTHONDONTWRITEBYTECODE=1 -v "$PWD":/work -w /work kicad/kicad:9.0.8 python3 scripts/check.py
```

**Change the circuit:** edit `scripts/circuit.py`, then see [CONTRIBUTING.md](CONTRIBUTING.md).

## Documentation

| Document | Contents |
| --- | --- |
| [Design](docs/design.md) | Every block, the values behind it, and the choices that were made |
| [Safety](docs/safety.md) | Fault table, known weaknesses, what must be true before use |
| [Firmware](docs/firmware.md) | Pin map and the rules the firmware has to follow |
| [Cable](docs/cable.md) | Connector pinouts and an example cable |
| [Manufacturing](docs/manufacturing.md) | Order settings and the placement check |
| [Bring-up](docs/bring-up.md) | Test plan for the first boards |

## Limits

- No firmware is included. Existing firmware needs changes first, because it does not kick the watchdog ([details](docs/firmware.md)).
- Converter stability, signal integrity, heat, EMC and surge energy have not been simulated or measured.
- Some single faults can still go unnoticed. They are listed in [Safety](docs/safety.md#known-weaknesses).

## Acknowledgements

- **CzokNorris** designed the original Pico 2 FlexRay board ("v1" in these documents), which this design starts from, and a later board (v3) that inspired the two supply inputs and the independent watchdog.
- **EEVEE** gave feedback on earlier versions of the schematic and the layout, including the ESD placement, the paired routing and the choice of converter.
- **Nitrogen** wrote [`pico-flexray`](https://github.com/dynm/pico-flexray), the firmware project whose pin map this board follows.

## License

Copyright (c) 2026 Erfan. The design starts from CzokNorris's v1 board, used with permission.

- Hardware and documentation (everything outside `scripts/`): [CERN-OHL-P-2.0](LICENSE)
- Scripts (`scripts/`): [MIT](scripts/LICENSE)

Symbols and footprints from the KiCad libraries keep [their own license](https://www.kicad.org/libraries/license/) (CC BY-SA 4.0 with an exception for use in designs).

This is an independent project. It is not affiliated with or endorsed by BMW, comma.ai or any other company named here. Trademarks belong to their owners.

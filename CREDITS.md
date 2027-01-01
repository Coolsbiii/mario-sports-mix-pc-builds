# Credits

This port stands on other people's work:

- **[wii-recomp](https://github.com/Zontex/wii-recomp)** by Zontex — the Wii rebuilt as
  native software: static PowerPC-to-C recompiler + native runtime. GPL-3.0-or-later.
- **[wii-recomp `windows-port` fork](https://github.com/SirWinstonChurchillTheFirst/wii-recomp)**
  by SirWinstonChurchillTheFirst — Windows support and the fixes this game needs, pinned at
  commit `3367ea40770084c8e669f111211444a91cdbfe96`. GPL-3.0-or-later. `scripts/patch-runtime.py`
  adds the `-D_FILE_OFFSET_BITS=64` Windows flag from their later commit `718e4636`
  (a `.wrd` over 2 GB fails `stat()` with EOVERFLOW without it).
- **[mario-sports-mix-native](https://github.com/SirWinstonChurchillTheFirst/mario-sports-mix-native)**
  — the reference MSM port config on the same runtime (PAL build). GPL-3.0-or-later.
- **[Dolphin](https://dolphin-emu.org/)** — hardware behaviour reference for the runtime.
- **[nod](https://github.com/encounter/nod)** — reads the disc image (`nodtool`).
- **[WiiBrew](https://wiibrew.org)**, YAGCD, Hector Martin and others — console docs.

Mario Sports Mix is a trademark of Nintendo. This project is not affiliated with or
endorsed by Nintendo.

## Launcher art

- Mario Sports Mix logo, character art (Mario hockey, Peach volleyball), cover art and
  character icon: Nintendo's official game artwork, shown in the launcher to identify the
  game (via the Super Mario Wiki gallery).
- Controller pictures: official Xbox Series and PlayStation DualShock 4 controller
  renders from PNGimg (https://pngimg.com, CC BY-NC 4.0), and Nintendo's official Switch
  Pro Controller picture (via the Super Mario Wiki), shown beside the controller settings.

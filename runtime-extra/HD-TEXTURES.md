# HD texture packs

Mario Sports Mix's PC port can replace the game's textures with HD PNGs at draw time.

## Install the RMKE01 HD texture pack (1vierock)

1. Download `RMKE01.rar` from the Internet Archive item **rmke-01**:
   https://archive.org/download/rmke-01/RMKE01.rar (about 228 MB).
2. Extract it with 7-Zip or WinRAR.
3. Copy everything inside into `play\mods\textures\` — keep whatever folders the archive
   has (for example `RMKE01\...`); the loader reads every folder under `mods\textures`.
4. Start the game with `Launch.bat` and pick a picture size of 3x or 4x. The HD PNGs are
   used at whatever size the game draws at.

Textures with no matching PNG keep the game's own picture. To see what was replaced, set
the environment variable `WII_RECOMP_TEXTURE_LOG=1` before starting (or run
`Play (debug).bat` after adding `set WII_RECOMP_TEXTURE_LOG=1`): the log then prints one
`textures: replaced <w>x<h> with <file>` line per replaced texture.

To keep a pack somewhere else, point `WII_RECOMP_HD_TEXTURES` at its folder instead of
using `play\mods\textures`.

## How a replacement is named

The loader reads the Dolphin texture pack naming:

    tex1_<width>x<height>[_m]_<hash>[_<palette hash>][_<format>].png

in any folder under `mods\textures`. `<width>` and `<height>` are the game's texture size
in texels, `<hash>` is the 64-bit XXH64 (seed 0) of the texture's stored bytes, written as
16 hex digits, and `_m` marks a texture with mipmaps. A simpler `<width>x<height>_<hash>.png`
is accepted too. The palette hash and format number, when present, are ignored, so the same
pack works for every palette of a texture.

For a texture of your own: the game's texture is found by width, height and that XXH64
hash of its raw GX data; a PNG of any size (1x, 2x, 4x...) with the matching width and
height in its name replaces it, and its own size is used when drawn.

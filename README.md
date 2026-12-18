# Industrial Campus

A content mod for [Citystate Metropolis](https://store.steampowered.com/app/2828020/) that makes industry look like a modern business park: glass office bands over loading docks, with containers stacked on the lot.

![Industrial campus in the game](docs/images/campus_2.jpg)

## What it adds

**Industrial campus.** A new building style for small and large industry (the game's BI and AI families). It has ribbon windows, wide roll-up truck doors along the ground floor, each with a dock canopy and rubber dock bumpers, one staff door per office-style ground block, a coloured band, and flat roofs with skylights and air units.

![Courtyard of a campus building](docs/images/campus_3.jpg)

![Dock canopies over the truck doors](docs/images/campus_docks.jpg)

![Campus roof with the game placing the new solar arrays](docs/images/campus_roof.jpg)

**Office look industry.** The game's own office blocks, now also used for small and large industry.

![Office look industry](docs/images/office_2.jpg)

**Seventeen industrial lot props.** The game places them on industrial lots by itself, the same way schools get school props. Most go on the free part of the lot, away from the parking and the building:

- 20 ft containers, stacked in four ways: 2×2, a column of 3, a pyramid, and 2 high. They use the game's own container paint.
- pallets with boxes
- cable reels
- storage tanks
- a forklift
- a skip bin
- a box truck
- a semi tractor and a 28 ft box trailer parked on its landing legs
- a gatehouse with a boom barrier
- a staff break area: a pergola with picnic tables and planters
- EV chargers, which also go in parking lots
- rooftop solar arrays in two sizes, which go on industrial roofs

![The props](docs/images/props.jpg)

![Modern park additions: rooftop solar, EV chargers, tractor and trailer, gatehouse, pergola, and the campus blocks with dock canopies](docs/images/park_additions.jpg)

These additions follow what new industrial parks are built with: covered dock positions, trailer parking at the truck court, PV-ready roofs, EV charging, a staffed gate, and outdoor amenities for the people who work there.

The new styles join the game's own styles, so new or rebuilt industry picks among all of them. Existing buildings keep their look until they are rebuilt.

The mod is content only, with no code. It was made with the game's official mod tools (`-modtemplate`, `-modbuild`, `-modcheck`, `-modpreview`).

## Install

- **Steam Workshop:** subscribe to [Industrial Campus](https://steamcommunity.com/sharedfiles/filedetails/?id=3858148219).
- **From source:** build it with `tools/build.sh` (below); it writes the mod straight into the game's `Mods` folder.

## Build from source

The repository contains the item definitions, the Blender generators and a build script. It does not contain the game's textures or block meshes: the build exports them from your own copy of the game.

Requirements: the game, [Blender](https://www.blender.org/) 4.x or later (5.x tested), Python 3 and bash (on Windows, use Git Bash).

```bash
GAME="/path/to/Citystate Metropolis(.exe)" \
BLENDER=/path/to/blender \
MODS="/path/to/the/game's/Mods" \
bash tools/build.sh
```

The script runs these steps:

1. Copy `mod/` into `Mods/IndustrialCampus`.
2. Export the templates (the prop atlas and the BI, AI, BO and AO blocks) with the game's `-modtemplate`, using the temporary items in `tools/templates/`.
3. `tools/blender/props.py` builds the props at real size and maps their UVs onto the game's prop atlas.
4. Build the blocks:
   - `tools/blender/campus.py` rebuilds every industrial block as a campus block. Slots, origins and prop anchors are kept, and the facades are mapped onto the industrial template's atlas.
   - `tools/blender/office.py` renames the office template blocks to the industrial slots.
5. Copy the template maps that the styles use (`Source/maps`).
6. Build the packages with `-modbuild` and check them with `-modcheck`.

To render previews, run the game with `-modpreview "<Mods>/IndustrialCampus"`. `tools/blender/sheet.py` combines the preview images into one contact sheet.

## Layout

| Path | What |
|---|---|
| `mod/mod.json`, `mod/preview.png` | mod manifest and Workshop picture |
| `mod/Source/*.json` | the 14 items: 10 props, 2 campus styles, 2 office look styles |
| `tools/build.sh` | full rebuild with the game's tools |
| `tools/blender/` | generators: `props.py`, `campus.py`, `office.py`, `sheet.py` |
| `tools/templates/` | temporary items used only to export the templates |
| `docs/images/` | screenshots and preview sheets |

## License

The code and the item definitions are under the MIT license (see `LICENSE`). Citystate Metropolis, its textures and its meshes belong to their owners. They are not in this repository, and the build reads them from your own installation.

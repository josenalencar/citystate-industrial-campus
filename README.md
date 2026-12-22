# Industrial Campus

A content mod for [Citystate Metropolis](https://store.steampowered.com/app/2828020/) that makes industry look like a modern business park: glass office bands over loading docks, with containers stacked on the lot. Since 1.2 it also adds the logistics buildings a real city has: warehouses, distribution centers, cold storage and parcel centers.

![Industrial campus in the game](docs/images/campus_2.jpg)

## What it adds

**Industrial campus.** A new building style for small and large industry (the game's BI and AI families). It has ribbon windows, wide roll-up truck doors along the ground floor, each with a dock canopy and rubber dock bumpers, one staff door per office-style ground block, a coloured band, and flat roofs with skylights and air units.

![Courtyard of a campus building](docs/images/campus_3.jpg)

![Dock canopies over the truck doors](docs/images/campus_docks.jpg)

![Campus roof with the game placing the new solar arrays](docs/images/campus_roof.jpg)

**Logistics buildings (new in 1.2).** Four more styles, each for small and large industry:

- **Warehouse:** tilt-up concrete walls, a row of dock doors, clerestory windows and roof skylights.
- **Distribution center:** a facade full of dock doors under canopies, with metal cladding.
- **Cold storage:** white insulated panel walls with few openings and condenser units on the roof.
- **Post and parcel center:** brick with tall windows over the sorting floor, and dock doors for the vans.

![The four logistics styles, rendered by the game's own preview tool](docs/images/logistics_catalogue.jpg)

![A warehouse in a city](docs/images/city_logistics_warehouse.jpg)

![A cold store with its condensers](docs/images/city_logistics_cold.jpg)

![A post and parcel center](docs/images/city_logistics_post.jpg)

To get exactly the style you want on a lot (for example only warehouses on a street), use the [Style Picker](https://github.com/josenalencar/citystate-style-picker) mod. Without it the game picks at random among all the styles.

**Office look industry.** The game's own office blocks, now also used for small and large industry.

![Office look industry](docs/images/office_2.jpg)

**Twenty-one industrial lot props.** The game places them on industrial lots by itself, the same way schools get school props. Most go on the free part of the lot, away from the parking and the building:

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
- new in 1.2: a 53 ft reefer trailer with its cooling unit, three delivery vans in marked bays, parcel roll cages, and a yard tractor

![The four logistics props of 1.2](docs/images/logistics_props.jpg)

![The 17 lot props of 1.1, labelled](docs/images/props_catalogue.jpg)

![Modern park additions: rooftop solar, EV chargers, tractor and trailer, gatehouse, pergola, and the campus blocks with dock canopies](docs/images/park_additions.jpg)

These additions follow what new industrial parks are built with: covered dock positions, trailer parking at the truck court, PV-ready roofs, EV charging, a staffed gate, and outdoor amenities for the people who work there.

The new styles join the game's own styles, so new or rebuilt industry picks among all of them. Existing buildings keep their look until they are rebuilt.

The mod is content only, with no code. It was made with the game's official mod tools (`-modtemplate`, `-modbuild`, `-modcheck`, `-modpreview`).

## In a growing city

Screenshots from a city where the player zoned new industry. Nothing was placed by hand: the game picked the campus and office-look styles and filled the lots with the mod's props.

![A long row of truck doors, each under a dock canopy](docs/images/city_docks_row.jpg)

![Campus buildings among the game's own factories](docs/images/city_campus_aerial.jpg)

![Rooftop solar on a campus roof, with stacked containers in the yard](docs/images/city_roof_solar_containers.jpg)

![A campus block beside the game's chimneys and silos](docs/images/city_campus_stacks.jpg)

![Office-look industry with a column of three containers](docs/images/city_office_containers.jpg)

![Office-look industry with a truck at the loading bay](docs/images/city_office_truck.jpg)

## Changes

- **1.2.2:** roof props sit on the roof again (on Advanced Industry they floated up to 5 m above it: the rebuilt roofs kept the original roofs' prop heights; a chimney smoke outlet with no chimney became a small vent). Ground floors vary along the facade: corners and building ends get an office entrance with glass and a sign, long facades get the working bays (dock and staff door, roller shutters with round bollards, docks with grilles), the back of narrow buildings a service wall; wall lights and downspouts on every style. Thanks to the players who reported both.
- **1.2.1:** rebuilt vehicles (semi tractor, box truck, box and reefer trailers, delivery vans, yard tractor, forklift) with real cab shapes, round wheels with rims, framed windows, mirrors and lights; trailer sides no longer show an electrical-cabinet texture.
- **1.2.0:** logistics styles (warehouse, distribution center, cold storage, post and parcel center) for small and large industry, and four logistics props.
- **1.1.0:** modern park additions (rooftop solar, EV chargers, tractor and trailer, gatehouse, staff pergola), dock canopies and bumpers.
- **1.0.0:** first release.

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
| `mod/Source/*.json` | the 33 items: 21 props, 2 campus styles, 8 logistics styles, 2 office look styles |
| `tools/build.sh` | full rebuild with the game's tools |
| `tools/blender/` | generators: `props.py`, `campus.py`, `logistics.py`, `office.py`, `sheet.py` |
| `tools/templates/` | temporary items used only to export the templates |
| `docs/images/` | screenshots and preview sheets |

## License

The code and the item definitions are under the MIT license (see `LICENSE`). Citystate Metropolis, its textures and its meshes belong to their owners. They are not in this repository, and the build reads them from your own installation.

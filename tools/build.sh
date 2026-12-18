#!/bin/bash
# build.sh -- rebuild Industrial Campus from this repository with the game's own mod tools.
#
#   GAME=/path/to/game/executable  BLENDER=/path/to/blender  MODS=/path/to/the/game/Mods  bash tools/build.sh
#
# GAME     the Citystate Metropolis executable (Windows: ".../Citystate Metropolis.exe", run this script from Git Bash)
# BLENDER  Blender 4.x or later (5.x tested)
# MODS     the game's own Mods folder: the game only builds mods that sit there
#          (Windows: %USERPROFILE%/AppData/LocalLow/<company>/Citystate Metropolis/Mods)
#
# Steps: copy mod/ into MODS/IndustrialCampus, export the game's templates (textures and block shapes are the game's
# and stay on your machine), generate the props and the building blocks in Blender, copy the template maps the
# styles use, then build and check the packages. Close the game first.
set -euo pipefail
: "${GAME:?set GAME to the game executable}" "${BLENDER:?set BLENDER to the Blender executable}" "${MODS:?set MODS to the Mods folder of the game}"
R="$(cd "$(dirname "$0")/.." && pwd)"; D="$MODS/IndustrialCampus"; S="$D/Source"; B="$R/tools/blender"
step(){ echo; echo "== $*"; }
tool(){ # tool template|build|check FOLDER : the game's headless mod command, then its report
  rm -f "$2/build-report.json"
  SteamAppId=2828020 "$GAME" -screen-fullscreen 0 -screen-width 1280 -screen-height 720 "-mod$1" "$2" >/dev/null 2>&1 || true
  python3 - "$2/build-report.json" <<'PY'
import json, sys
r = json.load(open(sys.argv[1])); bad = 0
for it in r.get("items", []):
    ok = it.get("ok", it.get("success", True)); bad += not ok
    print(("OK   " if ok else "ERR  ") + it.get("name", "?") + ("" if ok else ": " + str(it.get("error", ""))))
for w in r.get("warnings", []): print("warn", w)
if r.get("error"): print("ERROR", r["error"])
sys.exit(1 if bad or r.get("ok") is False else 0)
PY
}

step "1/6 copy the mod sources"
mkdir -p "$S"; cp "$R/mod/mod.json" "$R/mod/preview.png" "$D/"; cp "$R/mod/Source/"*.json "$S/"

step "2/6 export the game's templates (prop atlas, industrial and office blocks)"
cp "$R/tools/templates/"*.json "$S/"
tool template "$D" || echo "(template export reports errors for the items it does not export: expected)"
rm -f "$S/_prop template.json" "$S/_office template BO.json" "$S/_office template AO.json"
T="$S/Templates"; tpl(){ ls -d "$T/building/$1 Any "* | head -1; }
ATLAS=$(ls "$T"/prop/*/Prop_0_albedo.png | head -1); BI=$(tpl BI); AI=$(tpl AI); BO=$(tpl BO); AO=$(tpl AO)
for x in "$ATLAS" "$BI" "$AI" "$BO" "$AO"; do [ -e "$x" ] || { echo "template export missing: $x"; exit 1; }; done

step "3/6 props (Blender)"
rm -rf "$S/props"; "$BLENDER" -b --factory-startup -P "$B/props.py" -- "$S/props" "$ATLAS" 2>&1 | grep -E '^PROP|Error' || true

step "4/6 building blocks (Blender): campus, logistics and office look"
"$BLENDER" -b --factory-startup -P "$B/campus.py" -- "$BI/$(basename "$BI").glb" "$S/Campus BI.fbx" 2>&1 | grep -E '^CAMPUS|Error' || true
"$BLENDER" -b --factory-startup -P "$B/campus.py" -- "$AI/$(basename "$AI").glb" "$S/Campus AI.fbx" 2>&1 | grep -E '^CAMPUS|Error' || true
for st in warehouse distribution cold post; do for fam in BI AI; do dir=$BI; [ $fam = AI ] && dir=$AI
  "$BLENDER" -b --factory-startup -P "$B/logistics.py" -- $st "$dir/$(basename "$dir").glb" "$S/Logistics $st $fam.fbx" 2>&1 | grep -E '^LOGISTICS|Error' || true; done; done
MAP='{'; for sh in U L H I; do MAP="$MAP\"s0_$sh\":\"s0_$sh\",\"s1_$sh\":\"s1_$sh\",\"s2_$sh\":\"s1_$sh\",\"s3_$sh\":\"s0_$sh\",\"s4_$sh\":\"s2_$sh\",\"s5_$sh\":\"s4_$sh\",\"s6_$sh\":\"s6_$sh\",\"s7_$sh\":\"s7_$sh\","; done; MAP="$MAP\"s6_O\":\"s6_O\",\"s7_O\":\"s7_O\"}"
"$BLENDER" -b --factory-startup -P "$B/office.py" -- "$BO/$(basename "$BO").glb" "$S/Office look BI.fbx" "$MAP" 1.05 2>&1 | grep -E '^OFFICE|Error' || true
"$BLENDER" -b --factory-startup -P "$B/office.py" -- "$AO/$(basename "$AO").glb" "$S/Office look AI.fbx" "$MAP" 1.0 2>&1 | grep -E '^OFFICE|Error' || true

step "5/6 template maps used by the styles"
mkdir -p "$S/maps"
for pair in "BO:$BO" "AO:$AO" "BI:$BI"; do k=${pair%%:*}; dir=${pair#*:}; for m in albedo normal mask tint; do cp "$dir/$m.png" "$S/maps/${k}_$m.png"; done; done

step "6/6 build and check"
tool build "$D"; tool check "$D"
echo; echo "Done: $D (loads at the next city load)"

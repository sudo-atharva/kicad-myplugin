# MyPlugin for KiCad 10

One toolbar button opens a hub with eighteen tools that take care of the tedious parts of PCB design: project folders + git versions (board versions and daughter boards), LCSC / EasyEDA parts by part number, fab-correct DRC, array placement of repeated channels, trace widths from real current, datasheet-style wide copper, power pours and via stitching, a horizontal/vertical autorouter, clean silkscreen, documentation drawings, BOM + pick-and-place, a live KiCad ⇄ FreeCAD link, and Eagle-import cleanup.

![MyPlugin hub](docs/hub.png)

## Tools

| Tool | What it does |
|---|---|
| **Project Manager** | Its own window, also without KiCad (`Project Manager.exe`; the hub offers desktop and Start-menu shortcuts): new / open / recent projects, the board tree (versions, daughter boards), *Open in KiCad*, *Next version*, *New daughter board*, and git: changed files, commit with a note, history with version tags, *Connect to GitHub* (creates a private repo with the [GitHub CLI](https://cli.github.com), or paste a repo address), *Push* (with the version tags), *Pull* (only fast-forward: never merges on its own), and how many commits are not pushed / not here yet. Runs on KiCad's own Python. |
| **Project & Versions** | New project with the standard layout (`01_Source` … `07_FreeCAD`, blank KiCad project, README, `.gitignore`) and a git repo. For an open board: *Save version* commits the project with your note; *Start the next version* tags this one in git (`Main-v1`) and copies it to `01_Source/Main_v2/`; *New daughter board* makes `01_Source/<Name>_v1/` with the main board's outline, holes and connectors on a user layer named **Main board** (same coordinates, so the boards line up when stacked; *Refresh* redraws it after the main board changes); *Show in 3D* exports a daughter board as STEP and puts it on its main board as a 3D model at your standoff height, so the main board's 3D viewer and FreeCAD show the stack; *Boards and history* shows which boards and versions exist and what belongs to what (`project.json`). Only the project's own folder is committed, even inside a bigger repo. Needs [git](https://git-scm.com). |
| **Pad Stretch** | Longer pads, e.g. +0.5 mm for hand soldering: on the selected parts, or in bulk on every part with a reference letter (all R, all C) or one footprint (all R_0603). Pads grow outward from the part's centre (the gap between them stays), SMD by default, centre/thermal pads untouched, the courtyard grows with the pads (0.25 mm around them), live preview. Parts stretched with 1.4.0: run again with 0 mm to fix their courtyard. *Keep* saves each changed footprint once in the project library `<project>-pads` (`libs/`), points the parts to it and updates the schematic's footprint fields (or tells you to use *Tools > Update Schematic from PCB* if the schematic is open). |
| **LCSC / EasyEDA Part** | Type an LCSC number (e.g. `C2040`): footprint, symbol and 3D model from EasyEDA via [easyeda2kicad](https://github.com/uPesy/easyeda2kicad.py) (offered as a one-click install) go into `libs/` next to the board as the project library **EasyEDA**, and the footprint is placed with an `LCSC` field, which BOM + CPL Export puts in the JLCPCB column. |
| **Fab Rules** | Sets Board Setup constraints, the Default netclass and DRC rules to Lion Circuits' published capabilities (MII / Custom / Rush, 1–3 oz). Optionally makes them the default for every new project. |
| **Net Setup** | Enter voltage and current per net → IPC-2221 trace width, clearance, via size and via count. Creates netclasses, adds the sizes to the toolbar dropdowns, and writes `.kicad_dru` rules so DRC flags power traces that are too thin. **Min current** (default 0.5 A) sizes every net for at least that, so unlisted nets never fall back to the thinnest trace. **No vias** (ticked by default from 24 V) makes any via on that net a DRC error. |
| **Array Place** | Place one channel by hand (e.g. an LED and its resistor), select it, run: every other channel wired the same way is found by connectivity (reference numbers don't matter) and laid out like yours. Spacing X/Y and channels per row update the board live; order by reference or by connector pin. Cancel puts everything back. |
| **Power Trace** | Select a pad or trace, enter V/A: the net gets its netclass, existing traces are widened, and the router switches to netclass width. |
| **Copper Path** | Wide copper that behaves like a trace. Route the net normally (click the points it must touch), pick a width (3 mm, 5 mm…) and 45° or round corners: the net's traces on that layer get wrapped in a zone of that width. It keeps clearance to every other net by itself and narrows into pin rows instead of spreading over neighbouring pins. Drag the traces, press **Refresh Copper Paths** (own toolbar button), and the copper re-forms. Good for copying datasheet layouts. |
| **Power Pours** | Copper around regulator pad groups, GND pours, and plane vias for pads a pour would cut off. Skips pours that would create islands and says why. |
| **Via Stitching** | [ViaStitcher](https://github.com/weirdgyn/viastitcher) by Michele Santucci (bundled, MIT): select a zone, fill it with a configurable stitching-via grid. **Preview** places the vias right away; change values and press again, Ok keeps, Cancel removes. |
| **Autoroute H/V** | Freerouting with horizontal-on-top / vertical-on-bottom preference. Uses your netclasses; fanout and neck-down are off, so it never shrinks a trace to make it fit. |
| **Silk Beautify** | Places references cleanly, prints net names next to connector pins, moves values to Fab. When there is no room next to a part, the reference goes to the nearest free spot a little farther out with a thin leader line to its part. Lists anything it still couldn't place. Rerunning replaces its own leaders. |
| **Docs** | Front/back drawings (SVG) and 3D renders (PNG) into the project's `04_Docs/` (or `docs/` next to the board). **Quick** (default): KiCad's own exporter, a few seconds, nothing to install. **Pretty**: [PcbDraw](https://github.com/yaqwsx/PcbDraw) by Jan Mrázek stylized drawings, slow; offers to install PcbDraw if missing. |
| **BOM + CPL Export** | From the board, no schematic step: grouped BOM CSV (JLCPCB columns: Comment, Designator, Footprint, LCSC Part #, + Qty, Manufacturer, MPN), pick-and-place CSV, and a JSON with everything for scripts, into `03_Manufacturing/`. Skips DNP / excluded parts; lists lines without an LCSC/MPN field. |
| **FreeCAD (StepUp)** | Opens the board in FreeCAD with [KiCad StepUp](https://github.com/easyw/kicadStepUpMod) already loaded: no workbench clicking, no file picking. FreeCAD reloads by itself whenever you save in KiCad; its **KiCad Bridge** panel pushes part moves / outline back and makes KiCad reload. Neither app has to be closed. **Enclosure:** *Open enclosure* keeps the case in `<board>_enclosure.FCStd` (in `07_FreeCAD/`) with a copy of the board stack (daughter boards included) that refreshes on every reload, so you model the case around it. *Check fit* lists every part, board edge and daughter board that hits the case (overlap shown in red) or sits closer than your clearance, plus daughter boards hitting main-board parts; click a line to zoom to it; a report is saved as `<board>_enclosure_fit.txt`. *Board outline from selected case face*: click the case's inside floor, the outline is shrunk by the clearance and pushed to Edge.Cuts. *Show case in KiCad 3D view* puts the case on a board-only footprint `ENCLOSURE` (hide it in the 3D viewer with the unspecified-models toggle). |
| **3D Models** | For footprints without a 3D model (typical after an Eagle import), finds the matching KiCad library footprints by pad geometry. A picker shows each package with its top 5 matches and a live 3D preview; choose one, a generated box, skip, or **your own model**: put `.step`/`.wrl` files in `3d_models/` next to the board (or *Browse…*, which copies them there). Stored as `${KIPRJMOD}/3d_models/…`, so the project stays portable. |
| **Eagle → KiCad Symbols** | Replaces imported Eagle schematic symbols with KiCad library symbols, keeping the Eagle pin numbers so the PCB still matches. Nothing is saved unless the netlist is identical. |

Example: LM2596 buck converter placed with Fab Rules + Net Setup applied:

![example](docs/example_lm2596_placement.png)

## Install

**1. Inside KiCad, with automatic updates (recommended).** Once: KiCad → *Plugin and Content Manager* → **Manage…** (next
to the repository list) → **+** → paste

```
https://raw.githubusercontent.com/sudo-atharva/kicad-myplugin/main/pcm/repository.json
```

→ Save → pick **MyPlugin by sudo-atharva** in the repository list → **Install** → *Apply Pending Changes* → restart KiCad.
New versions then show up in the Plugin Manager under *Updates*.

**2. One line in PowerShell** (also updates when you run it again):

```
irm https://raw.githubusercontent.com/sudo-atharva/kicad-myplugin/main/install.ps1 | iex
```

It downloads the latest release into KiCad's plugin folder and offers a desktop / Start-menu shortcut for the
Project Manager. Restart KiCad afterwards.

**3. From the zip.** Download `MyPlugin-<version>.zip` from [Releases](../../releases) → KiCad → *Plugin and Content
Manager* → **Install from File…** → pick the zip → restart KiCad.

After installing: the **MyPlugin** button is in the PCB editor's toolbar. Open it once and press **Project Manager** to
get its desktop shortcut.

Requirements: **KiCad 10.0** with its libraries. Nothing is hard-coded to one PC: KiCad, its libraries, `kicad-cli`, Java and FreeCAD are found through KiCad's own variables, `PATH` and the standard install locations (Windows, macOS, Linux; the Documents folder follows OneDrive/redirection). What a tool needs but the machine lacks is offered as a one-click install into a per-user folder:

| Tool | Needs | If missing |
|---|---|---|
| Autoroute H/V | Java (current, e.g. Temurin 25) + Freerouting | Freerouting: downloaded from its official releases. Java: link to install it. |
| Docs, Pretty mode | PcbDraw | `pip install --user pcbdraw` into KiCad's Python |
| LCSC / EasyEDA Part | easyeda2kicad (+ internet) | `pip install --user easyeda2kicad` into KiCad's Python |
| FreeCAD (StepUp) | FreeCAD 0.21+ (tested 1.1), KiCad StepUp, kicad-python | StepUp downloaded into the FreeCAD user `Mod` folder FreeCAD reads; kicad-python pip-installed. Push/pull also needs *Preferences › Plugins › Enable KiCad API* (off by default). |

Overrides if you keep tools elsewhere: `KICAD_CLI`, `FREEROUTING_JAR`, `FREECAD_EXE`, `JAVA_HOME`.

## Where files go

Nothing is written into the plugin folder. Everything a tool produces goes **next to your board**: `.kicad_dru` rules, Net Setup data, generated 3D boxes, the mapped symbol library. Your own 3D models go in `3d_models/` next to the board. If the board sits in a project laid out like below (*Project & Versions* creates it), docs go to `04_Docs/`, BOM/CPL to `03_Manufacturing/` and FreeCAD files to `07_FreeCAD/`. The shared 3D-model library index is cached in `%LOCALAPPDATA%\MyPlugin\`.

```
Project-Name/
├── project.json       ← boards, versions, daughter boards (written by Project & Versions)
├── 01_Source/         ← KiCad projects: Main_v1/, Main_v2/, Display_v1/ ... (or one project directly here)
├── 02_Datasheets/
├── 03_Manufacturing/  ← BOM + CPL export (per board version: 03_Manufacturing/Main_v2/)
├── 04_Docs/           ← Docs output
├── 05_Testing/
├── 06_Code/
└── 07_FreeCAD/        ← FreeCAD (StepUp) files
```

## Suggested workflow

Project & Versions → Fab Rules → Net Setup → place parts / Array Place → Power Pours / Copper Path → Via Stitching → Autoroute H/V / Power Trace → Silk Beautify → DRC → Docs → BOM + CPL → Save version.

## Extras in `docs/`

- **`KiCad-OneHand-Guide.pdf`**: printable guide: one-hand keyboard layout, MyPlugin workflow, design blocks how-to, Eagle ⇄ KiCad conversion.
- **`onehand.hotkeys`**: the keyboard layout itself (same key = same idea in schematic and PCB: `W` wire/route, `V` global label/via, `D` drag, `F` mirror/flip, `X` delete…). Import via *Preferences › Hotkeys › Import Hotkeys…*.

## Command line

Every tool also runs headless with KiCad's Python, e.g.

```
"C:\Program Files\KiCad\10.0\bin\python.exe" plugins\fab_rules.py board.kicad_pcb --service MII --oz 1
"C:\Program Files\KiCad\10.0\bin\python.exe" plugins\net_setup.py board.kicad_pcb --set "+24V=24:3:1" --set "GND=0:3" --min-amps 0.5
"C:\Program Files\KiCad\10.0\bin\python.exe" plugins\copper_path.py board.kicad_pcb --net VIN --layer F.Cu --width 5 --style 45
"C:\Program Files\KiCad\10.0\bin\python.exe" plugins\copper_path.py board.kicad_pcb --refresh
"C:\Program Files\KiCad\10.0\bin\python.exe" plugins\docs_pcbdraw.py board.kicad_pcb [--pretty]
"C:\Program Files\KiCad\10.0\bin\python.exe" plugins\bom_export.py board.kicad_pcb
"C:\Program Files\KiCad\10.0\bin\python.exe" plugins\array_place.py board.kicad_pcb D1,R1 --pitch 4 --order connector
"C:\Program Files\KiCad\10.0\bin\python.exe" plugins\project_git.py new D:\PCBs MyBoard
"C:\Program Files\KiCad\10.0\bin\python.exe" plugins\project_git.py commit board.kicad_pcb "routed power"
"C:\Program Files\KiCad\10.0\bin\python.exe" plugins\eagle3d.py board.brd
```

Tests: `python tests/test_eagle3d.py` (3D model placement against KiCad's own footprints, all rotations).

## Notes & limits

- Net Setup widths use the IPC-2221 formula (slightly conservative vs IPC-2152); clearance from IPC-2221 table B2.
- Fab Rules numbers come from [Lion Circuits' capabilities page](https://lioncircuits.com/pcb-manufacturing-capabilities); check them against your order.
- Copper Path: one path per net per layer (all of that net's traces on the layer form the skeleton). Copper narrower than 0.6 mm (fingers between pins) is removed.
- Custom rules written by hand in `.kicad_dru` are not passed to Freerouting; netclass values are.
- There is no proper automatic KiCad → Eagle conversion; see the PDF for options.

## Credits & licenses

- MyPlugin: MIT © Atharva Tikle.
- `plugins/viastitcher/`: ViaStitcher © Michele Santucci, MIT (see `plugins/viastitcher/LICENSE`). Only change: it doesn't register its own toolbar button.
- PcbDraw (MIT, Jan Mrázek) and KiCad StepUp (AGPL-3.0, Maurice "easyw") are **not** bundled; they are installed separately and called as external tools.
- Freerouting (GPL-3.0) is not bundled.

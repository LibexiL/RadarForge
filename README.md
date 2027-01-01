<p align="center"><img src="radarforge/assets/radarforge.png" width="96" alt="RadarForge icon"></p>
<h1 align="center">RadarForge</h1>
<p align="center">NEXRAD weather radar for Windows and Linux.</p>

A fast, **NEXRAD weather radar viewer** for **Windows and Linux** – and on your phone with
**[RadarForge for Android](https://github.com/LibexiL/RadarForge-Android)**.
Live and archived Level II / Level III data, 1–6 linked panels, derived products, GRLevelX
placefiles and colour tables, cross sections, a 3-D storm view, warnings, and themes.

**100% free and open source** (MIT licence). No account, no ads, no subscription.

![RadarForge showing the 2013 Moore, OK tornado in two linked panels, reflectivity and velocity, with the Radar page open on the right](docs/screenshot.png)

## Download

**[⬇ Download RadarForge](https://github.com/LibexiL/RadarForge/releases)** – under **Assets** of the newest version:

| Windows 10 / 11 | Linux |
|---|---|
| **`RadarForge-Setup-<version>.exe`** – run it, click through, done. No Python needed, no admin rights. | **`RadarForge-<version>-x86_64.AppImage`** – install `libfuse2` (Ubuntu 24.04 / Mint 22: `libfuse2t64`) once, right-click → Properties → *Allow executing as program* (or `chmod +x`), then double-click. |

Windows may show *"Windows protected your PC"* for a new download: click **More info → Run anyway**.

**On Android?** Get **RadarForge for Android** from its
[Releases page](https://github.com/LibexiL/RadarForge-Android/releases) – live radar with 1, 2 or 4 panels,
loops, warnings, model maps, winter and hurricane layers, and the same themes and colour tables.

**Prefer installing from source?** Download **Source code (zip)**, extract it, and open the folder for your computer:

| Windows 10 / 11 | Linux |
|---|---|
| **[`Windows`](Windows)** folder | **[`Linux`](Linux)** folder |
| [How to install ↓](#install-on-windows) | [How to install ↓](#install-on-linux) |

Each folder also has a short **`HOW TO INSTALL.txt`**. You only need to open your system's folder, but
keep the extracted files together – everything else is the program itself, shared by both systems.

**Contents:** [Features](#features) · [Requirements](#requirements) ·
[Install on Windows](#install-on-windows) · [Install on Linux](#install-on-linux) ·
[Running](#running) · [Updating & uninstalling](#updating--uninstalling) · [Using RadarForge](#using-radarforge) ·
[Troubleshooting](#troubleshooting) · [Development](#development) · [Changelog](CHANGELOG.md) · [License](#license)

---

## Features

* **Live data** straight from NOAA's NEXRAD feed on AWS – the newest volume shows first and draws in
  tilt by tilt while the radar is still scanning; late or missing chunks are skipped and repaired from
  the archive automatically – plus Level III products.
* **Archive data** for any date back to 1991, or open files from your computer (drag & drop works).
* **Models view** (**F6**): Pivotal-Weather-style forecast maps from the **HRRR, HRRR Alaska, NAM 3 km, RAP and GFS** –
  CAPE, CIN, helicity, shear, STP, supercell composite, updraft-helicity tracks, simulated radar, temperature,
  dewpoint, wind barbs, isobars, 500 / 850 / 250 mb charts, precipitation, precipitation type, snowfall and
  freezing rain – one field per panel, stepping or playing through the forecast hours, with model soundings
  a right-click away. Only the fields on screen are downloaded.
* **Winter weather**: precipitation type on the radar (rain / snow / sleet / freezing rain, from the HRRR for
  each scan's hour, and HRRR Alaska on Alaska's radars), the freezing line, NOAA's 24–72 hour snowfall analysis,
  winter storm warnings and advisories shaded on the NWS forecast zones they're issued for, and snow / ice reports
  with snow totals.
* **Hurricanes**: National Hurricane Center storms with forecast cone, track, wind field and coastal warnings;
  hurricane and storm surge warnings; when tropical-storm winds reach you; model "spaghetti" tracks; the
  tropical outlook; buoys; satellite following the storm; replays of any past landfall since 1950 and the
  historic tracks near you.
* **Weather panels**: **Severe**, **Winter** and **Tropical** each have their own side panel with a one-click
  setup, that weather's layers, and buttons that open its model maps (e.g. Severe → *Severe set*: CAPE,
  helicity, shear and STP side by side). **Layers** (**F8**) holds the rest – satellite, overlays, display, map.
* **Always know how fresh the data is**: a status badge shows *scanning now*, or how many minutes old the
  newest live volume is (green, amber, red), and the window title names the radar and mode.
* **1–6 linked panels**: pan, zoom and cursor move together; every panel shows its own product.
* **All the products**: reflectivity, velocity, spectrum width, dual-pol (ZDR, CC, PHI, KDP),
  storm-relative and dealiased velocity, azimuthal shear, divergence, composite reflectivity,
  echo tops, VIL, MESH/POSH, and the official Level III products (see [Products](#products)).
* **Colour tables**: WxVortex reflectivity, Enhanced velocity (mph) and Heatseaker correlation coefficient by
  default (the earlier RadarForge tables are in `radarforge/products/palettes/classic`).
* **All `.pal` colour tables and placefiles work as they are.
  Drop a `.pal` onto a panel to use it; placefiles can be drawn above or below the radar data.
* **Warnings & storm reports** from the NWS (live) and the Iowa Environmental Mesonet (archive),
  with a warning list you can sort, filter and zoom to. The warning types on the map (Tornado, Severe, Flood,
  Winter, Tropical, Other, Watches) switch on and off at the right end of the toolbar. Every warning type and threat level (TOR,
  TORR, TORP, TORE, SVR, SVRC, SVRD, FFW, FFWC, FFWE…) has its own line – colour, width and style –
  with the classic colours by default (green flash flood, yellow severe, red tornado, magenta confirmed /
  PDS tornado; the NWS colours are one click away). Going to a warning switches to the radar nearest it.
  Stepping back through a loop – live or archive – shows the warnings in force at each scan, polygons as they
  were then, and newly issued warnings flash on the map for a few seconds.
* **Storm reports**: NWS local storm reports plus Spotter Network reports for the last 1–24 hours,
  with type filters. Live reports fade as they get older.
* **Storm chasers**: live Spotter Network positions with the direction they're driving. Follow the chasers you
  pick (the **Chasers** tab beside **Storms**): where each one is, how far away, *Go to* and *Keep centred*.
* **SPC**: the day 1, 2 or 3 convective outlook – categorical risk, or the tornado, wind and hail
  probabilities (days 1–2; day 3 has the any-severe probability), with significant-severe areas hatched – and
  mesoscale discussions (click inside one to read it).
* **Satellite**: GOES infrared, visible or water vapour under the radar (live), reprojected onto the map.
* **Lightning**: GOES lightning mapper flashes coloured by age (live and archive), and an NLDN
  lightning-density map.
* **MRMS swaths**: rotation tracks, hail size (MESH) and rainfall totals from NOAA's Multi-Radar
  Multi-Sensor system – for the time shown, so they work with archive cases too.
* **Street cameras**: traffic cameras on the map when zoomed in – click one for its picture or live video (California
  built in; other states' 511 systems and Windy webcams with a free key).
* **Surface observations**: ASOS station plots (temperature, dew point, sky, wind barb); hover for the METAR.
* **Model soundings**: right-click anywhere → Skew-T, hodograph, CAPE, shear, helicity and storm motion
  from the RAP, HRRR, NAM or GFS. One click makes the Bunkers right-mover your storm motion.
* **Storm track cones**: every strong storm gets a cone showing where it's headed over the next hour, with the
  clock time every 15 minutes.
* **Storm track tool**: click a storm and drag its arrow to see when it reaches the towns ahead –
  and you. One click turns the track into the storm motion for SRV.
* **Pen**: draw on the map (the pen on the left toolbar); **Ctrl+Z** undoes the last line.
* **Saved locations with alerts**: my location plus any places you add. For each, choose which
  warnings and watches to be told about, and storm reports or lightning within so many miles; get a
  sound, a desktop notification and/or a pop-up.
* **Storm tools**: automatic flags for rotation, possible tornado debris and hail cores; follow a storm
  as the loop plays; a rotation history chart; a dual-pol guide and a **learn mode** that explains the
  values under the mouse in plain words.
* **Favourite radars**, and **copy the map** to the clipboard to paste anywhere.
* **Export**: loops as **GIF or MP4**, pictures with the colour bars and a title / details bar, and a
  **briefing view** (map + warnings, reports, SPC and storm motion beside it) you can save or copy.
* **Storm cell table** (hail, mesocyclone rank, TVS), a **cursor inspector**, **cross sections** and a
  **3-D storm view** drawn on the graphics card: lit, shadowed surfaces (30 / 50 / 65 dBZ …) or a see-through
  volume, for reflectivity, velocity, SRV, CC, ZDR, KDP, spectrum width or azimuthal shear, with the lowest tilt
  and the map on the floor, a cut plane to look inside, storm numbers (strongest echo, echo tops, VIL), the value
  under the mouse, and the loop played in 3-D. **Realistic** shows what the storm would look like to the eye:
  clouds and rain shafts lit by the sun where it really was at the scan time (or any time of day), over fields
  and section roads with the storm's shadow, haze and lightning, seen from the ground or from the air.
* **Movable panels with drop zones**: drag any tool panel to a new spot, stack panels as tabs, or float them.
* **Themes**: eight built-in themes (including a light one, Graphite, the earlier RadarForge Blue and the original RadarForge Classic), theme files you can
  share, and an editor to make your own.
* **Radar sites on the map**: click any radar to switch to it.

![RadarForge's 3-D storm view: the 30, 50 and 65 dBZ surfaces of the 2013 Moore, OK storm over the lowest tilt](docs/3d-view.jpg)

## Requirements

| | |
|---|---|
| **Operating system** | Windows 10 or 11 (64-bit), or Linux with X11 or Wayland (Fedora/Nobara, Ubuntu, Arch, …) |
| **Python** | 3.10 – 3.14, 64-bit (the installer downloads everything else) |
| **Graphics** | Any GPU with OpenGL 3.3 – NVIDIA, AMD and Intel all qualify. Keep the driver up to date. |
| **Disk / internet** | About 1 GB for the Python packages; an internet connection for live and archive data |

---

## Install on Windows

1. **Install Python** (skip if you already have 3.10 or newer):
   download it from **<https://www.python.org/downloads/>**, run the installer, tick
   **"Add python.exe to PATH"** on the first screen, then click **Install Now**.
2. **[Download RadarForge](https://github.com/LibexiL/RadarForge/releases)** (**Source code (zip)**
   under **Assets** of the newest version), then right-click the ZIP → **Extract All…** → **Extract**.
3. In the extracted folder, open the **`Windows`** folder and **double-click `install.bat`**.
   It sets everything up (a few minutes the first time) and adds **RadarForge** to the Start Menu and
   the desktop.

   > If Windows shows "Windows protected your PC", click **More info → Run anyway** – the script is
   > plain text you can read first.

That's it – start **RadarForge** from the Start Menu or the desktop icon.

| In the `Windows` folder | |
|---|---|
| `install.bat` | install, or update (run it again – settings are kept) |
| `run.bat` | try RadarForge without installing it |
| `uninstall.bat` | remove RadarForge |
| `helpers\` | used by the scripts – no need to open it |

## Install on Linux

1. **Python 3.10+** (most distributions already have it):

   | Distribution | Command |
   |---|---|
   | Fedora / Nobara | `sudo dnf install python3` |
   | Ubuntu / Debian / Mint | `sudo apt install python3 python3-venv` |
   | Arch / Manjaro | `sudo pacman -S python` |

2. **[Download RadarForge](https://github.com/LibexiL/RadarForge/releases)** (**Source code (zip)**
   under **Assets** of the newest version) and extract it.
3. Open a terminal in the extracted **`Linux`** folder (right-click inside it → **Open Terminal Here**)
   and run:

   ```bash
   bash install.sh
   ```

   Prefer git? `git clone https://github.com/LibexiL/RadarForge.git && bash RadarForge/Linux/install.sh`

The installer puts RadarForge in `~/.local/share/radarforge`, adds the `radarforge` command and an
app-menu entry with an icon.

| In the `Linux` folder | |
|---|---|
| `install.sh` | install, or update (run it again – settings are kept) |
| `run.sh` | try RadarForge without installing it |
| `uninstall.sh` | remove RadarForge |

---

## Running

| | Windows | Linux |
|---|---|---|
| **Normal start** | Start Menu or desktop → **RadarForge** | App menu → **RadarForge**, or run `radarforge` |
| **With a console window showing messages** | `%LOCALAPPDATA%\RadarForge\radarforge.bat` | run `radarforge` in a terminal |
| **Without installing** (straight from the download) | double-click `Windows\run.bat` | `bash Linux/run.sh` |

The first start opens live data from **KTLX (Oklahoma City)**; after that it remembers your radar,
panels and layout. Click any radar square on the map (or **Ctrl+R**) to change radar.

### Command-line options

Add these after `radarforge` (Linux), `radarforge.bat` or `run.bat` (Windows):

| Option | What it does |
|---|---|
| `FILE …` | open Level II / Level III files |
| `--site KTLX` | start on this radar |
| `--layout 4` | start with 1–6 panels |
| `--no-live` | don't start live data on launch |
| `--safe-graphics` | plainest OpenGL setup (no antialiasing, no frame reuse) – for driver trouble |
| `--gl-reset` | forget the remembered graphics setup and detect it again (after a driver update) |
| `--x11` / `--software` | Linux only: force XWayland, or software rendering (slow) |
| `--check` | check the optional parts (lightning files, MRMS decoding, alert sounds, MP4 export, soundings), print OK / FAIL and exit |

## Updating & uninstalling

**Update:** RadarForge checks GitHub for a new version about once a day (switch it off in
**Settings → General**). When there is one, an **Update to …** button appears at the bottom right; it
shows what changed and installs the update the same way RadarForge was installed. **Help → Check for
updates…** looks right away. Your settings, themes and layout are always kept.

| Installed with | What **Install** does |
|---|---|
| `RadarForge-Setup-<version>.exe` (Windows) | downloads the new setup; RadarForge closes, the update installs with only a progress window, and RadarForge starts again |
| the AppImage (Linux) | downloads the new AppImage and puts it in place of the old file (same name and place, so shortcuts keep working); then **Restart now** |
| `install.sh` (Linux) | downloads the new version and runs its `install.sh` inside RadarForge, with the output shown; then **Restart now** |
| `install.bat` (Windows) | downloads the new version; RadarForge closes, a window shows `install.bat` updating it, and RadarForge starts again |
| `run.sh` / `run.bat`, or a git checkout | saves the new ZIP to your Downloads folder (git: shows the notes – update with `git pull`) |

Downloads are checked against the size and SHA-256 checksum GitHub lists for each file. Right after a
release the Windows setup and the AppImage take GitHub a few minutes to build; until they're there,
the update waits. **Skip this version** hides that version until a newer one comes out.

By hand, as before: download the new version and run the installer again – `Windows\install.bat`, or
`bash install.sh` in the `Linux` folder (git users: `git pull` first).

**Uninstall:** run `Windows\uninstall.bat`, or `bash uninstall.sh` in the `Linux` folder. It asks
whether to delete your settings and downloaded data too.

### Where things are stored

| | Windows | Linux |
|---|---|---|
| Program (installed) | `%LOCALAPPDATA%\RadarForge\venv` | `~/.local/share/radarforge` |
| Settings, themes, colour tables | `%APPDATA%\RadarForge` | `~/.config/radarforge` |
| Downloaded radar data | `%LOCALAPPDATA%\RadarForge\cache` | `~/.cache/radarforge` |
| Log file | `%LOCALAPPDATA%\RadarForge\cache\radarforge.log` | `~/.cache/radarforge/radarforge.log` |

---

## Using RadarForge

### Basics

| Action | How |
|---|---|
| Pan / zoom / centre | drag · mouse wheel · double-click |
| Map lines over / under the radar | **Layers → Map → Map lines under the radar** (on by default: echoes cover roads, borders and lakes; off: the lines are drawn on top) |
| Warning details | rest the mouse on a warning's, watch's or mesoscale discussion's outline for a summary box (time left, hail / wind / tornado tags, storm motion, storm reports inside); click the outline (the pointer becomes a hand) for its details panel with the full text. Right-click inside it, or a warning on the drawer's **Alerts** page → **Details…**, works too. Storm reports and chasers open their details when clicked; links in them open in your browser |
| Search places | the box at the top right (**Ctrl+F**): towns appear as you type; **Enter** searches OpenStreetMap for towns, roads, addresses and landmarks. Pick one to zoom there (switching radar if it's far) with a marker; **Esc** clears it. Coordinates (35.22, -97.44) work too |
| Change a panel's product or colour table | right-click the panel, or the drawer's **Radar** page |
| Switch radar | click a radar square on the map, the radar button (top left), or **Ctrl+R** |
| Live / archive / files | the data button in the top bar (**Live** / **Archive** / **Files**): its menu switches. **F5** (Radar → Reload live data) restarts the live feed. The badge at the bottom right shows how old the newest live data is |
| Live data from a polling server | **Radar → Live data source**: NOAA on AWS (the default), Iowa State's Level II polling server you add in **Settings → Loop & live** (subscription servers: `https://user:password@server/path/`). Archive data always comes from AWS |
| The drawer | The drawer at the right shows one page at a time; its buttons pick which: **Radar** (products, tilts, colour tables), **Layers**, **Weather**, **Alerts**, **Storms**, **Models**, **More**. Click the button that's on (or **F9**) to fold it away. Every menu is behind **≡** at the top left (**F10**); the tools (pan, cross section, measure, storm track, 3-D, storm motion, smoothing, dealias, trail) are down the left |
| Weather and Layers | The drawer's **Weather** page has a switch for each kind of weather. **Severe**: warnings and watches, storm reports & chasers, SPC, storm tools, severe model maps. **Winter**: precipitation type, winter colours, freezing line, snowfall, winter warnings and reports, winter model maps. **Tropical**: storms, what's drawn, tropical model maps, past storms. Each starts with a **Set up the map for …** button (the presets). **Layers** (**F8**): warnings on/off, radar overlays, satellite & observations, radar display, map. Click a section title to fold it away |
| Models view | **Models** at the top left, or **F6**. Pick the model, run and area on the toolbar and a field in the **Models** panel (or right-click a panel); every panel can show a different field. **← / →** step the forecast hours, **Space** plays them. Right-click → **sounding here** opens the model sounding for that hour |
| Precipitation type | **Layers → Winter → Precipitation type on the radar** (or the Winter preset) puts it in panel 1; it's also the **Precipitation Type Reflectivity** product (Derived) for any panel |
| Hurricanes | **Layers → Tropical**, the Tropical preset, or the drawer's **Weather → Tropical** page: active storms, arrival times at your location (set it first), links to the advisories, past storms to replay and historic tracks near you |
| Smoothing / dealiasing / Σ trail | tool rail switches (left) (also View menu): **S** smoothing, **D** dealiased velocity, **Ctrl+T** max value trail – each panel shows the highest value over the loop up to the frame shown (CC: the lowest), for hail swaths and rotation tracks |
| Frames and loop | **← / →**, **Space** to play, **End** for the latest – or the timeline bar at the bottom. The **fps** and **frames** buttons at its right set the loop speed and length (10 frames unless you pick more, up to 60) |
| Tilts | **↑ / ↓** or the tilt box |
| Number of panels | **1 … 6** (number row or number pad; **Alt+1 … Alt+6** also work), or the layout button on the toolbar (**View → Panel layout**) |
| Cross section | **X**, then drag a line across a storm |
| Distance / bearing | **M**, then drag (or Shift-drag at any time). The line stays until the next one or **Esc** |
| Storm track | **T** (or **Track**), click a storm, drag the yellow arrowhead to where it's going. The status bar lists the towns it reaches and when; right-click for **Use for SRV**, track length and clear |
| Storm reports / chasers / SPC | **Layers** menu (or the **Layers** panel): **Storm reports & chasers**, **Storm Prediction Center** (pick the day 1, 2 or 3 outlook and the product: Risk, Tornado, Wind, Hail or Any severe) |
| Satellite / lightning / MRMS / surface obs | **Layers → Satellite, MRMS & observations → Satellite** (IR, visible, water vapour, opacity), **Lightning** (GLM flashes, last 5–30 min; NLDN density), **MRMS swaths** (rotation tracks, hail size, rainfall; 30 min – 24 h; the status bar says so when there's nothing near the radar), **Surface observations**. Hover any of them for values. **Rotation tracks** and **Hail swath** are also in the **Severe** panel |
| Street cameras | **Layers → Street cameras**: icons appear when zoomed in to about 250 miles across; click one for its live picture. **Camera sources & keys…** adds states' free 511 keys or a Windy key (California needs none) |
| Map colours & fonts | **Settings → Map style**: roads, borders, radar sites, cities, line widths and the city / site / title fonts |
| Model sounding | right-click the map → **Model sounding here…** (or **Tools → Model sounding at the map centre**). Pick the model and forecast hour; **Use right-mover as storm motion** sets SRV |
| My location | right-click the map → **Set my location here**; **Ctrl+L** goes back to it |
| Saved locations & alerts | **Tools → Saved locations & alerts** (**Ctrl+Shift+L**), or right-click the map → **Save this location…**. Per place: tornado / severe / flash flood / other warnings, watches, storm reports within N mi, lightning within N mi; sound, desktop notification, pop-up. Live data only |
| Storm flags | **Tools → Automatic storm flags**: ROT (rotation), TDS? (possible debris), HAIL markers on the lowest tilt; hover one to see why |
| Follow a storm | right-click a storm → **Follow this storm**: the map recentres on it every frame (**Tools → Follow storm** to stop) |
| Rotation history | right-click a storm → **Rotation history for this storm…**: azimuthal shear and rotational velocity through the loaded frames, copyable as CSV |
| Learning radar | **Help → Learn mode** explains the values under the mouse in the Inspector; **Help → Radar & dual-pol guide** is the cheat sheet |
| Favourite radars | **Ctrl+D** adds the current radar; **Radar → Favourite radars**, or ☆ in the radar list |
| 3-D view | **B** (or **3D**), then drag a box around a storm. Drag to rotate, right-drag to move, wheel to zoom, double-click to centre, **R** to reset, **G** to stand on the ground. **Surfaces** / **Volume** / **Realistic** switch the style; hover for the value under the mouse. **⚙** shows the options: levels or threshold, sun & sky (Realistic: sun at the scan time or a time of day, cloud base, visibility, rain shafts, lightning), **Cut open**, height ×, shadows, map and labels. **Follow** plays it along with the loop; **View** has preset angles, **Spin slowly**, **Save image…** and **Copy image** |
| Colour table | drag a `.pal` file onto a panel |
| Storm motion (for SRV) | click **SM …** on the toolbar – it can use the average motion of the tracked storms |
| Placefiles | side panel → **Placefiles** (or **Ctrl+P**): add a URL or file; **On** shows it, **Below** draws it under the radar |
| Side panel | **F9** or **Side panel** (top right) |
| Save / copy a picture | **File → Export**: **Ctrl+S** save, **Ctrl+Shift+S** save with legend and details, **Ctrl+Shift+C** copy |
| Loop as GIF / MP4 | **Ctrl+E** (File → Export → Export loop): choose frames, speed, pause and size |
| Briefing view | **Ctrl+B**: the map with warnings, reports, SPC and storm motion beside it; follows the frame shown; save or copy it |
| All shortcuts | **F1** |

### Side panel

| Tab | What it does |
|---|---|
| **Layers** | the general layers, with buttons for the Severe, Winter and Tropical panels (see above) |
| **Severe** | one-click setup; warnings and watches, storm reports & chasers, SPC, storm tools; severe model maps |
| **Winter** | one-click setup; precipitation type, freezing line, snowfall, winter warnings and reports; winter model maps |
| **Models** | the model, its run, which panel you're changing, and the fields grouped with what each means |
| **Tropical** | one-click setup; active storms with details, arrival times and links; what's drawn; tropical model maps; past storms and historic tracks |
| **Products** | radar and volume info, which panel you're changing, product and tilt buttons, colour table and storm motion |
| **Warnings** | active warnings for the time shown, time left and tags such as RADAR CONFIRMED. The buttons (tornado / severe / flood / other / watches) choose what is shown on the map and in the list. Click to highlight, double-click to go to it (switching to the nearest radar). **Reports** lists storm reports |
| **Storm cells** | Level III cells sorted by threat: position, motion, hail probability and size, mesocyclone rank, TVS. Double-click to centre on a cell |
| **Inspector** | the value of every panel under the mouse, plus pop-up text for anything there |
| **Placefiles** | the placefile manager |

### Menus

Every feature has one home:

| Menu | What's there |
|---|---|
| **File** | open files, the archive, export pictures and loops, settings |
| **View** | panel layout; *Radar display*: smoothing, dealiasing, Σ trail, velocity noise filter, colour tables; *Screen*: colour bars, linked cursor, hover details, theme, map colours, reset view, full screen |
| **Radar** | *Radar*: choose a radar, favourites; *Data*: live data and reload, live data source, past data (archive), open files; *Loop & tilt*: loop length, frames, tilts |
| **Models** | the Models / Radar views, the model, jump to a region, newest run, forecast hours |
| **Layers** | presets; **Severe** (warning types, storm reports & chasers, SPC, storm tools, severe model maps), **Winter**, **Tropical**; then warnings, radar overlays, satellite / MRMS / observations, map; placefiles |
| **Tools** | mouse tools (pan, cross section, measure, track, 3-D, undo / clear drawings), storm analysis (storm motion, flags, follow, rotation history, sounding, cell tables), and my location & saved places |
| **Panels** | show or hide each side and tool panel, lock or reset the layout |
| **Help** | Getting started (a one-page tour, also shown the first time RadarForge starts), shortcuts (**F1**), the radar guide, learn mode, the optional-components check, check for updates, about |

Right-click a radar panel for its product and colour table, and for things to do *at that spot*: a
sounding, rotation history, following the storm, reading an SPC discussion, the nearest radar, or saving
the location.

### Moving panels

Drag a panel by its **tab**. Every place it can go is outlined, and a blue preview shows where it will land:

| Drop on… | Result |
|---|---|
| the top / bottom / left / right part of a panel | splits that panel and puts this one on that side |
| the middle of a panel | adds it there as another tab |
| the outer part of the map | docks it beside the map (e.g. a cross section under the map) |
| the very edge of the window | docks it along that whole edge |
| the middle of the map, or outside the window | floats it as its own window |

**Esc** cancels a drag. The dotted grip at the left of a tab bar moves the whole group.
Each tab bar has a pop-out / dock-back button and a close button. Drag the dividers to resize.
**≡ → Panels → Lock panel layout** prevents accidental moves; **≡ → Panels → Reset panel layout** restores the default.

![Dragging the Alerts panel: the drop zone to the right of the map is highlighted](docs/moving-panels.png)

### Themes

**≡ → View → Theme** switches theme. **Settings → Themes** shows previews and lets you make a new theme
from any other (every interface and map colour and line width, with a live preview), import and
export theme files, or delete your own. Dropping a `.rftheme` file onto the window imports and applies it.

<p>
  <img src="docs/theme-daylight.png" alt="The Daylight theme" width="49%">
  <img src="docs/settings-themes.png" alt="Settings → Themes" width="49%">
</p>

Theme files are small JSON files. Anything left out comes from the default theme; colours are
`#rrggbb` or `#rrggbbaa` (the last two digits are transparency):

```json
{
  "format": "radarforge-theme", "version": 1,
  "name": "Storm Night", "dark": true,
  "ui":  {"window": "#1b1d24", "accent": "#e0662b"},
  "map": {"map_bg": "#000000", "states": "#ffffff", "counties": "#8080809a", "roads": "#d24b4b"},
  "widths": {"states": 2.0, "counties": 1.0}
}
```

A complete example is [docs/example.rftheme](docs/example.rftheme).

### Settings

**File → Settings** (**Ctrl+,**) has: General (units, start-up, mouse, automatic update check), Display (smoothing, dealiasing,
Σ trail, velocity noise filter, colour bars, the 0 °C / −20 °C heights for hail size), Loop & live, Data layers
(satellite channel and opacity, lightning time window, MRMS product and opacity, street camera keys), Alerts &
warnings (sound, volume, my-location alerts, saved places, going to the nearest warning, how long new warnings
flash), Colour tables, Warning colours (a line for each warning type and threat level), Themes, Map style (roads,
borders, radar sites, cities and fonts) and Performance (memory caches and how much memory is in use, graphics
info, log file).

### Products

| Group | Products |
|---|---|
| Base (Level II) | Reflectivity, Velocity, Spectrum Width, Clutter Filter Power Removed |
| Dual-pol (Level II) | ZDR, Correlation Coefficient, Differential Phase, KDP |
| Derived, per tilt | Storm-Relative Velocity, Dealiased Velocity, Azimuthal Shear (rotation), Radial Divergence |
| Volume | Composite Reflectivity, Echo Tops 18/30/50 dBZ, VIL, VIL Density, MESH, POSH |
| Level III, per tilt | Super-res Reflectivity, Velocity, Storm-Relative Velocity, CC, ZDR, KDP, Hydrometeor Class |
| Level III | Digital VIL, Enhanced Echo Tops, Hybrid Hydroclass, Precip Rate, 1-h / 3-h / Storm-Total precip |
| Level III overlays | Storm tracks, Hail, Melting layer |

SAILS / MESO-SAILS repeats of the 0.5° cut are grouped under that tilt (shown as "0.5° ×2"); while a repeat is
coming in, the complete pass before it is shown.

Level III per-tilt products come in slices – N0 (0.5°), NA (0.9°), N1 (1.3°), NB (1.8°), N2 (2.4°), N3 (3.1°)
in the usual storm scan patterns – and a Level III panel shows the slice nearest the chosen tilt (the panel
title names it). Super-res velocity only comes as N0G, NAG and N1G.

### How live mode works

The volume being scanned right now is fetched first, in chunks as the radar produces them, so the newest
tilts appear within seconds; the rest of the loop then comes from the Level II archive, newest first.
A sweep still coming in is drawn over the same tilt of the volume before ("scanning" in the panel title), so
the picture fills in like the beam going round. Tilts the new volume hasn't reached yet show the previous
volume ("prev vol"), and the tilt list always offers every tilt of the last complete volume.
Level III products follow each scan by a few minutes: until the new one arrives, the panel shows the one
before ("earlier volume"). They are checked every 5 seconds while the newest volume is missing one, and
every 15 seconds otherwise.

The live feed sometimes drops a chunk or a volume's end. RadarForge waits 12 seconds for a late chunk,
then carries on without it, and swaps in the complete archive file when NOAA publishes it a few minutes
later. A volume that stops getting chunks is checked after 15 seconds and left as soon as the radar has
started the next one. If live data ever
looks stuck, **F5** (Radar → Reload live data) starts the feed again.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| **"Python was not found"** during install (Windows) | Install Python from python.org and tick **"Add python.exe to PATH"**, then double-click `Windows\install.bat` again. |
| **Black map, frozen window or garbled picture** | Update the graphics driver. RadarForge tests several OpenGL setups by itself and remembers the one that works; `--gl-reset` makes it test again, `--safe-graphics` uses the plainest setup. |
| **Uses a lot of memory** | **Settings → Performance** shows how much RadarForge is using. A 10-frame loop (the default) with 6 panels needs about 1–1.5 GB (more with longer loops). Lower **Rendered image cache** there, or the loop length (**frames** beside the timeline), to use less. |
| **Everything is slow** | **Settings → Performance** shows the OpenGL renderer. *llvmpipe* or *Software* means the GPU driver isn't being used – update it, then start once with `--gl-reset`. |
| **A panel is gone / messy layout** | **Panels** menu to show it again, or **Panels → Reset panel layout**. |
| **Dashed coloured circles that look like range rings** | That's the Level III melting layer (**Layers → Winter → Melting layer**). Real range rings are grey and labelled. |
| **Live data or downloads fail** | Check your internet connection / firewall – RadarForge reads from `unidata-nexrad-level2.s3.amazonaws.com`. Archive files already downloaded and local files still work offline. |
| **Anything else** | Look at the log file (see [Where things are stored](#where-things-are-stored)) or start RadarForge with a console window (see [Running](#running)). If the window ever stops responding for 10 s, the log also records what the program was doing. |

---

## Development

```bash
python -m venv .venv && . .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
python -m radarforge                                   # run from the source
python -m pytest -q tests                              # tests (no network or GPU needed)
python -m pyflakes radarforge tests                    # lint
```

`RADARFORGE_TEST_L2=/path/to/KTLX20130520_201643_V06.gz python -m pytest tests` adds a full Level II
decode + product test. The basemap is rebuilt with `tools/build_maps.py` (needs `pip install -e ".[maps]"`).
Tests run automatically on Windows and Linux for every push (`.github/workflows/tests.yml`).

### Building the installers

`.github/workflows/release.yml` builds `RadarForge-Setup-<version>.exe` and `RadarForge-<version>-x86_64.AppImage`
for every tag like `v1.8.0` and attaches them to that release (or run it by hand from the **Actions** tab).
Locally: `pip install pyinstaller`, `pyinstaller --noconfirm packaging/radarforge.spec`, then
`bash packaging/build_appimage.sh` (Linux) or `iscc /DAppVersion=1.8.0 packaging\radarforge.iss` (Windows).

### Project layout

```
RadarForge/
├── Windows/              everything a Windows user needs
│   ├── install.bat · run.bat · uninstall.bat · HOW TO INSTALL.txt
│   └── helpers/          shortcut maker used by the scripts
├── Linux/                everything a Linux user needs
│   └── install.sh · run.sh · uninstall.sh · HOW TO INSTALL.txt
├── radarforge/           the application itself (Python package, shared by both)
│   ├── app.py            start-up, OpenGL detection, logging
│   ├── memory.py         memory in use (Settings → Performance)
│   ├── config.py         settings and per-OS folders
│   ├── themes.py         themes and theme files
│   ├── gl_setup.py       OpenGL setups to try
│   ├── updater.py        update check and installer (GitHub releases; setup, AppImage, install.sh/.bat)
│   ├── data/             Level II decoder, Level III (MetPy), AWS access, live chunks, radar sites
│   ├── products/         product catalog, colour tables, dealiasing, derived & volume products
│   ├── render/           OpenGL radar view, shaders, basemap
│   ├── features/         placefiles, warnings, storm reports, chasers, SPC, Level III overlays, locations
│   │                     and alerts, satellite, lightning, MRMS (with a small GRIB2 reader), surface obs,
│   │                     model soundings, storm flags / rotation / learn-mode rules
│   ├── tools/            cross section, 3-D view (grid3d.py: radar volume -> 3-D grid; volume3d.py: GPU ray marching)
│   ├── ui/               the main window, split by topic:
│   │   ├── mainwindow.py     data, frames, panels, cursor readout
│   │   ├── main_menus.py     toolbar, menus, shortcuts      main_layers.py    layer switches
│   │   ├── main_storm.py     mouse tools, storm track       main_location.py  favourites, my location, alerts
│   │   ├── main_export.py    + export.py: pictures, loops, briefing view
│   │   ├── main_data.py      satellite, lightning, MRMS, obs, storm flags, following, learn mode
│   │   ├── sounding_dialog.py · storm_tools_ui.py · locations_dialog.py · notify.py · updates.py
│   │   └── panels.py · workspace.py · dialogs.py · settings_dialog.py · icons.py
│   └── assets/           basemap, icons
├── packaging/            Windows installer (PyInstaller + Inno Setup) and Linux AppImage recipes
├── scripts/              Python check shared by the installers
├── tests/                automated tests
├── tools/                developer tools (basemap builder)
├── docs/                 screenshots, example theme
├── CHANGELOG.md · LICENSE · THIRD_PARTY_NOTICES.md
└── pyproject.toml · requirements.txt
```

### Notes and limits

* The derived products (dealiasing, KDP, azimuthal shear, MESH) are RadarForge's own implementations
  of published methods – good for interrogation, but not the NWS algorithms. The Level III versions
  are the official ones.
* MESH/POSH use the 0 °C and −20 °C heights from Settings.
* Watches are shown in live mode; archive mode shows storm-based warnings and storm reports.
* Storm chasers, Spotter Network reports, the SPC outlook / discussions, satellite pictures and surface
  observations are shown with live data. Lightning (GLM) and MRMS swaths follow archive cases too.
* Alerts for saved locations run with live data while RadarForge is open.
* Automatic storm flags are rules of thumb on the lowest tilt (15–150 km from the radar) – hints to look
  closer, not warnings. Model soundings are forecasts, not observations.
* Satellite pictures come from the Iowa Environmental Mesonet's latest GOES images; MRMS and GLM
  lightning come straight from NOAA's buckets on AWS.

## Credits

Radar data: NOAA NEXRAD on AWS (Unidata). Warnings: National Weather Service API and the Iowa
Environmental Mesonet. Storm reports, SPC outlooks and mesoscale discussions: NWS and the Storm Prediction
Center via the Iowa Environmental Mesonet. GOES satellite pictures, surface observations and model
soundings (BUFKIT): Iowa Environmental Mesonet. MRMS and GOES GLM lightning: NOAA Open Data
Dissemination on AWS. Soundings computed with MetPy. Storm chasers and spotter reports: Spotter Network
(non-commercial use). Level III decoding: MetPy. Map data: US Census Bureau, Natural Earth, GeoNames.
Radar site list derived from Supercell Wx. Details and licences: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## License

RadarForge is released under the [MIT License](LICENSE). Data sources and bundled third-party data
keep their own terms – see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## More apps
- [BexHub](https://github.com/LibexiL/ForgeHub): install and update the Windows apps
- [RadarForge for Android](https://github.com/LibexiL/RadarForge-Android): weather radar on your phone
- [SPC Helper](https://github.com/LibexiL/SPCForge): storm outlooks and watches
- [TremorTracker](https://github.com/LibexiL/QuakeForge): earthquake alerts
- [StarGazer](https://github.com/LibexiL/StarForge): what's worth seeing in the sky
- [WetPaint](https://github.com/LibexiL/ThemeForge): one palette for your desktop
- [AndroHome](https://github.com/LibexiL/AndroForge): Android launcher

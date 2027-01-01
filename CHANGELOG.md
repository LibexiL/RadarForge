# Changelog

## 1.34.0 – 2026-12-31

- New look: the default theme is now black and bone with a radar-green accent, and RadarForge has a new icon to match. Radar colours, warning colours and map lines haven't changed.
- The active panel has a light border instead of a blue one, so nothing around the map competes with the radar colours.
- Prefer the old look? It's still there as **RadarForge Blue** (Settings → Themes). If you'd picked another theme,
  nothing changes.
- Themes can set the colour of selected and switched-on items separately from the accent (`"on"`). Theme files without
  it look the same as before.

## 1.33.5 – 2026-12-21

**Winter**

- Precipitation type works in Alaska. It came only from the HRRR model for the lower 48, so on Alaska radars every
  echo showed as rain while the panel still said "HRRR". Alaska radars now use NOAA's HRRR Alaska. Hawaii, Puerto Rico
  and Guam, which no HRRR covers, say it isn't available instead of showing rain. The freezing line uses it too.
- HRRR Alaska is on the Models page as well, with an Alaska region.
- Winter alerts are drawn on the NWS forecast zones they're issued for, not on whole counties, which in Alaska and the
  West can be far bigger. Each zone's outline is fetched once and kept; counties are shown until it arrives.
- More alerts, in the NWS colours: Freeze Watch, Freezing Fog Advisory, Freezing Spray Advisory, Heavy Freezing Spray
  Warning, and avalanche warnings, watches and advisories. They weren't shown before.
- The freezing line no longer draws a false 32 °F line along the edge of the model's data on cold days.
- The snowfall layer updates every hour while live (it loaded once), and says when the radar is outside NOHRSC's
  analysis, which covers the lower 48.
- The readout no longer says "rain" where there's no precipitation-type data.
- The freezing-rain map's description is clearer: it shows the rain as liquid, and the ice that builds up is usually
  less.

**Tropical**

- Storm motion is in mph, as NHC gives it. It was labelled as knots.
- Wind speeds in mph match NHC's advisories (to the nearest 5), with knots alongside.
- Potential tropical cyclones and post-tropical lows are no longer called "tropical storm" just because of their winds.
- Typhoon warnings and watches (Guam) are shown, in the NWS colours.
- The approximate cones in storm replays use NHC's 2026 cone sizes; Central Pacific storms use the Pacific ones.
- Fixed on Windows: storm details, arrival times and forecast-point labels, and the run times on the Models page, use a
  time format that only Linux understands, and failed there.

**Lots of warnings at once**

- Much less lag. New alerts pulse from a picture drawn once (a frame with 60 flashing winter alerts went from about
  340 ms to 5 ms). Outlines are cut to what's on screen (redrawing after a pan, zoomed in, from about 770 ms to 85 ms).
  Moving the mouse over the map is 4 times quicker. Tornado and severe thunderstorm watches are drawn with the other
  area alerts, once, instead of every frame.
- The Alerts panel only rebuilds when the alerts change, and the full list of alerts isn't read again when it's the
  same as a minute ago.
- Watches are drawn as one outline, not as every county inside them.

**Other**

- What RadarForge prints now reaches its log file on Windows too.

## 1.33.4 – 2026-12-20

**No more leftover RadarForge processes, and updates install again.**

- On Windows, RadarForge's background decoders could keep running after RadarForge closed, and pile up over
  days (they show as many "RadarForge" entries in Task Manager). The model and winter-mode decoders were never
  stopped on close, and a check meant to end decoders when RadarForge goes away never worked on Windows. Now
  closing RadarForge stops every decoder, and Windows itself ends them if RadarForge ever exits any other way
  (a crash, or being ended from Task Manager).
- Those leftovers kept RadarForge's files open, so updates failed – through ForgeHub as "the installer exited
  with code 5", and from inside RadarForge, which closed for the update but stayed on the old version. The installer now
  ends any leftover RadarForge process from its folder first, and force-closes a RadarForge that won't close.
- With two copies of RadarForge on one computer (say, an installed one and one run from a download), the newer
  one's daily update check stopped the older one from checking, so the older one never offered its update.
  Each version now checks for itself.
- Update checks no longer rely on GitHub's API alone. It allows 60 requests an hour per internet connection,
  shared by every program on it; when that ran out, or the API answered with an error, the check quietly
  failed. Now RadarForge falls back to GitHub's release page, which that limit doesn't cover.
- A failed update check is now written to the log file.

## 1.33.3 – 2026-12-17

- Hail values the radar didn't work out for a storm now show **—** in the Storms table and the hover text,
  instead of **-999%**.
- Storm track cones and their times are drawn dark on light maps (Daylight and other light themes), so they're
  readable there too. Dark themes look the same as before.
- README: new screenshots of the current layout – the main view, moving a panel, the Daylight theme and
  Settings → Themes.

## 1.33.2 – 2026-12-17

- The grey theme with the black map is now called **Graphite** (same colours). If you were using it, nothing changes.
- README: RadarForge for Android, the newer features (chaser watch list, storm track cones, live camera video,
  the pen) and the current menus and settings pages.
- Tidier source code, with no change to how anything works.

## 1.33.1 – 2026-12-16

**The freezing line really doesn't slow things down now.**

- The real cause: the freezing line and the precipitation type (both on in winter mode) fetched separate model
  grids for the same radar, because the map uses the radar's position from the site list and the scans' files
  give it a few metres away (KTLX's two longitudes round to -97.278 and -97.277). Each grid the freezing line
  fetched then threw away every scan's precipitation-type image, so they were all made and sent to the
  graphics card again – once an hour live, and for every hour of an archive loop. A long loop could even push
  grids it still needed out of the cache and keep going round. Now both use one grid per radar per hour,
  precipitation-type images are made again only when their own hour's grid arrives, and 48 grids are kept
  instead of 12.
- Working out the freezing line from a new grid took about a second of the program's time (and held
  everything else up while it ran); it now takes about 30 ms.

## 1.33.0 – 2026-12-16

**Winter mode is smooth again, and the whole map is quicker.**

- **The freezing line no longer slows the map down.** It used to be drawn from scratch for every scan of the
  loop and every step of a pan – tens of milliseconds each time, more on a high-resolution screen. It's now
  worked out once per model hour (simplified to what the zoom can show), drawn once, and reused: a loop playing
  just stamps it, panning slides it, and zooming stretches it for a moment before drawing it sharp again.
- **The same for the other busy layers:** placefiles (a big one was the slowest thing on the map – about 200 ms
  every time the map was drawn), lightning, surface station plots, storm chasers and storm reports.
- **Lightning** draws nearly three times as fast when it does need drawing (archive loops, where every scan has
  its own flashes).
- **Long loops in big layouts** (say 6 panels × 20 scans) no longer stutter: every scan's images now stay on the
  graphics card and in memory, instead of being made and uploaded again on every pass.
- **The freezing line follows the loop's hour** in archives that span two hours (it stayed on the first hour's
  line for ten minutes), and the precipitation type and the freezing line share one model download (they could
  each start the same one at once).
- **Archive and file loops** no longer ask again for storm reports or earlier warnings on every scan when the
  download fails (offline, or the server is down); they try again after a minute.
- Moving the mouse over a map with lots of reports and chasers is about twice as quick.

In testing with winter mode and busy layers (an 8000-flash lightning outbreak, a 3000-line placefile, 2500
station plots): each loop frame went from about 210 ms to 65 ms of drawing, each panning step from 200 ms to
55 ms, and each zoom step from 145 ms to 50 ms (most of what's left is the radar itself, which a graphics card
draws much faster than the test machine did).

## 1.32.0 – 2026-12-06

**Chasers you follow, faster live loops, and a round of bug fixes.**

- **Chasers I follow** (new tab beside Storms in the side panel, also under Severe → Chasers I follow…): pick the
  storm chasers you want to keep an eye on – type a name (it suggests names from the Spotter Network as you
  type) or click a chaser on the map and press Follow on their card. The list shows where each one is ("8 mi SW
  of Norman"), how far they are from your location and whether they're moving. Go to jumps the map to them;
  Keep centred follows one as they drive. Followed chasers show on the map with a gold ring and name even when
  the Chasers layer is off, and are drawn on top of the others.
- **Faster live loops:** the first part of every scan in the loop now downloads first, then the rest, so the
  whole loop shows up and plays well before the full files are in (in testing: first frame about twice as fast,
  all 8 frames on screen in about 4 s instead of 7 s). The first part is a bit bigger too, so the lowest
  velocity tilt is in it.
- **Precip type** no longer hangs for half a minute when the model server can't be reached (it gives up after a
  few seconds and tries again later), and doesn't try at all for dates before the HRRR existed (mid-2014).
- **Settings, tidied:** Environment's two hail heights are now on the Display page. Alerts became "Alerts &
  warnings" and has going to the nearest warning and how long new warnings flash; Warnings became "Warning
  colours" and is just the line colours and styles.
- **Menus, tidied:** Storm motion moved from Radar → Tilt to Tools (beside the other storm tools); the Melting
  layer moved into the Winter submenu, so the one-item "Radar overlays" submenu is gone; Tools → Mouse tools
  has Undo last drawing and Clear all drawings.

Bugs fixed:

- A damaged or hand-edited settings file (a wrong type, a missing value, a broken list entry) could stop the app
  from starting or crash a panel. Every setting is now checked when it loads, and anything wrong falls back to
  its default.
- Archive → Browse: changing radar or date quickly could show the listing for the earlier choice, and closing the
  window while it was still listing could crash.
- Warnings: a malformed or partial response from the NWS or IEM could stop the warnings list from updating, and
  times without a time zone were read wrong.
- Placefiles with a huge or non-numeric coordinate could stop the whole placefile loading; the bad object is now
  skipped.
- Opening a radar's live loop could count small files twice and race with itself when switching radar.
- Satellite frame times without a time zone, a loop speed setting of 0, Level III text-only products (now a
  clear "no image in this product" message), and short colour codes like #fa0 in themes.
- Opening a file for a scan that's already in the loop now shows the new file; the map kept showing the old one.

Behind the scenes: the biggest code files (the map view, the settings window and the warnings code) are split
into smaller parts, each doing one thing.

## 1.31.0 – 2026-12-05

**A pen, and a tidier Alerts panel.**

- **Pen** in the tool rail on the left (or press N): drag to draw on the map. The arrow beside the button picks
  the colour (yellow, red, white, cyan, pink, green) and width (thin, medium, thick), undoes the last drawing
  (Ctrl+Z) or clears them all. Drawings are pinned to the places you drew them, show in every panel, follow
  the map as you pan and zoom, and are kept until you clear them – also after closing the app. Middle-drag pans
  while the pen is on.
- **Alerts panel docked along the bottom:** the switches (Warnings on the map, Watches, Alert me), "Only in
  view", the count and Refresh now sit in the tab row beside Warnings / Reports, so the list starts right under
  the tabs instead of two rows lower. Docked at the side, they sit in two compact rows above the list, and the
  switches are grouped on the left instead of spread across the width.

## 1.30.1 – 2026-12-05

- Storm track cones are outlines only (no shading), so the radar underneath shows through.

## 1.30.0 – 2026-12-05

**Storm track cones, automatically.**

- Every strong storm (50 dBZ or more) the radar is tracking now gets a cone showing where it's headed over the
  next hour: a widening fan with a centre line, a cross line every quarter hour and the clock time at each, and
  the storm's past track behind it. Weaker cells keep a thin line. They come from the NWS storm cell tracking
  (Level III NST) for each scan, live and in archives, whenever Storm tracks is on (it is by default).
- Click a storm, or its cone's centre line, for its card: speed and heading ("25 mph 43° NE"), how strong it is,
  and the towns in its path with how long until it gets there (or the time, for archive scans).
- The storm track you place by hand is drawn the same way (in yellow), and its arrival times are the towns in
  its cone.

## 1.29.0 – 2026-12-01

**Live video in the camera window.**

- Cameras that stream live video now play it right in the camera window: California (Caltrans) cameras with a
  stream, and 511 cameras whose state publishes video (Georgia, Wisconsin, Louisiana and others). A **Picture**
  button switches to the latest still, and **Live video** switches back; the choice holds while the app runs.
- Cameras with live video have a small red dot on their map icon, and their hover box says "live video".
- Windy webcams with a live stream get a **Watch live on Windy** button, which opens Windy's live player in your
  browser (Windy only offers it as a web page).
- If a stream won't play, the window falls back to the picture and gives the stream's link, so you can try it in
  another player.
- Fixed a test that failed in the first hour or so after midnight UTC.

## 1.28.4 – 2026-11-25

**Precipitation type shows snow where it's snowing.**

- It was taken from the HRRR's analysis for the scan's hour, but at that point the model hasn't made any
  precipitation yet, so its rain / snow / sleet / freezing-rain flags are all off. Everything then fell back to
  "32 °F or colder: snow, otherwise rain", and in a snowstorm at 33-35 °F that painted nearly all of it as rain.
  It now uses the newest HRRR forecast valid at that hour (the run an hour or two earlier), which has the types.
- Where the radar shows precipitation the model doesn't have, the model's nearest type within 60 km is used.
  Beyond that, the wet-bulb temperature (temperature and dewpoint together) decides, so snow falling into
  33-36 °F dry air shows as snow, not rain.

## 1.28.3 – 2026-11-25

**Upkeep: steadier on small computers, quicker to open.**

- The window opens about a third sooner: the image-processing library (SciPy) now loads in the background once the
  window is up, instead of before it.
- On computers with less than 8 GB of memory (like a 4 GB Chromebook), the cache of drawn radar images is sized
  to the memory (about 180 MB on 4 GB instead of 300 MB), so long sessions leave more room for everything else.
  It still always holds the whole loop on screen.
- If the graphics driver can't set up the map, the map says so (and suggests a driver update) instead of failing
  silently on every redraw.
- The build tools are updated ahead of GitHub retiring the old versions, and the tests also run on Python 3.14.
  Checked against the newest PySide6, NumPy, SciPy and Pillow.

## 1.28.2 – 2026-11-15

- **Linux: the AppImage starts on Linux Mint (and other current distributions) again.** It used to carry its own
  copies of system libraries (GLib, libstdc++, OpenGL, X11, fontconfig…); on a system with newer ones the
  graphics driver and GTK pieces loaded into the app found the old copies and it aborted during the OpenGL
  set-up, before the window appeared. Those libraries now come from the system, as AppImages are meant to.
  The AppImage needs `libfuse2` (Mint 21) or `libfuse2t64` (Mint 22) installed, like every AppImage.

## 1.28.1 – 2026-11-13

- **The update window shows what changed again.** The PC releases were published without notes (the Android
  workflow put the changelog in, the PC one never did), so the updater said "(no notes)". Releases now carry
  their changelog section, and for releases that have none the app reads it from the changelog on GitHub.

## 1.28.0 – 2026-11-12

**Archive loops show up in a fraction of the time.**

- **The lowest tilt appears while the files are still downloading.** An archive volume is 10–25 MB and its
  0.5° cuts sit in the first fifth of the file, so RadarForge now downloads the first fifth of *every* file
  first (the first one on its own), decodes the finished sweeps in it and puts the frame on screen, then
  fetches the rest of each file and swaps in the complete volume. On a 20 Mbps connection a 12-volume loop
  used to show its first frame after 12 s and all frames after 41 s; now the first frame is up in about a
  second and every frame is showing by 11 s (higher tilts arrive as the full files come in; the panel says
  "first tilts – the rest of this volume is still downloading" until then).
- The status bar counts both: "lowest tilt ready for 9 of 12 volumes, full files still downloading".
- **Arrow keys everywhere:** ← → step through the scans and ↑ ↓ through the tilts wherever the keyboard
  focus is (a drawer page, the timeline, a button), not only when the map was last clicked. Text boxes,
  number boxes and lists keep the arrows for themselves.

## 1.27.2 – 2026-11-11

**Model downloads: fewer round trips, and the map you're waiting on always comes first.**

- **Connections are opened before you need them:** when you open the Models view (or switch model), a few
  connections to NOAA's bucket are set up straight away, so the first map doesn't wait for DNS, TCP and TLS.
  All model downloads now share one pool of kept-alive connections.
- **Neighbouring pieces come in one request:** a field's inputs that sit next to each other in the file (U and
  V wind, CAPE and CIN, the helicity layers…) are downloaded as one range instead of one request each.
- **The look-ahead never slows you down:** background downloads wait while anything for the screen is in
  flight, run on their own small pool, and are dropped for hours you've already moved past. The hours either
  side are made first, then the next two, then the other fields of the same kind, then the rest of the run
  (a day of steps ahead) at the lowest priority, so playing through a run never waits on the network.
- **The status bar says what a map cost:** "HRRR 12Z hour 3: 6.1 MB in 2.5 s" (or "from the cache"), so you can
  tell a slow connection from a slow app.

## 1.27.1 – 2026-11-11

**Model maps, properly faster.** Measured on real HRRR data this time.

- **The GRIB decoder is 3× faster** (about 140 → 47 ms per HRRR field, checked value for value against ECMWF's
  eccodes on real HRRR messages). It reads each packed value with one lookup instead of five, and undoes the
  spatial differencing in place.
- **Decoding uses all your CPU cores:** model fields decode in separate worker processes (up to 4), so a
  multi-panel layout no longer decodes one field at a time, and the window stays responsive meanwhile. The
  maps on screen always go ahead of the look-ahead. The processes start when you open the Models view.
- **Stepping an hour is instant:** the look-ahead now also *draws* the hours either side for each panel, and
  they're swapped in the moment you step (4 panels: about 1.4 s in 1.26.3, now immediate).
- **Colouring a map is ~10× faster:** one lookup per pixel in a precomputed colour table.

## 1.27.0 – 2026-11-11

**Model maps open and step much faster.**

- **Opening a model is quicker:** the search for its newest runs checks every candidate run at once, instead of
  one after another (up to ten round trips). The run list is also remembered, so the next time you open a model
  its newest known run starts drawing straight away while the list is refreshed.
- **Stepping through the hours is near-instant:** once a map is up, the hours either side are prepared in the
  background, the two after that downloaded, and the index files of the hours around it fetched.
- **Switching fields is quicker:** after a moment on the same hour, the other fields of the same kind (Severe,
  Surface…) for that hour are downloaded in the background.
- **Connections are reused:** model downloads run on long-lived workers that keep their connection to NOAA open,
  instead of opening a new secure connection for every map.
- **Less work per map:** a field's inputs download in parallel (up to 8 at once), and the wind-direction
  correction for each model grid is worked out once instead of for every wind map.

## 1.26.3 – 2026-11-02

- **SPC graphics in the details window.** Click a watch, a mesoscale discussion or an SPC outlook area and its
  official SPC picture shows with the details: the watch graphic (threat, counties, population) and map, the
  discussion's annotated map, the day's outlook map. Click a picture to open its page on the SPC website.
  "Open on the SPC website" now works for watches and outlooks too.
- **Fixed: smeared text in the map's hover boxes on Windows** (seen with some graphics drivers). The box is now
  drawn as a finished picture, so it looks the same everywhere.
- Watches say they're from the Storm Prediction Center instead of "NWS KWNS".

## 1.26.2 – 2026-10-31

**Panels can be dragged out and resized again.**

- **Pop any drawer page out into its own window:** drag its title out of the drawer, or click the new pop-out
  button beside ×. The window can be moved and resized, or docked beside the map by dragging its tab, just like
  the old panels.
- **Close it and it goes back into the drawer.** The layout is remembered: a panel you left out is still out next
  time you start RadarForge.
- The drawer folds away when its page pops out, so the map gets the room.
- **The drawer's edge is a proper grab handle** now (wider, and it lights up under the mouse), so dragging the
  drawer wider or narrower is easy.
- **Windows install.bat / run.bat no longer fail on PCs with a brand-new Python** (such as 3.15): they now pick
  a Python version that every dependency has ready-made downloads for (3.13, 3.12, 3.14, 3.11 or 3.10) when one
  is installed, instead of always the newest.

## 1.26.1 – 2026-10-31

- The automatic code checks on GitHub pass again (unused imports left over from the layout work).
- Otherwise the same as 1.26.0.

## 1.26.0 – 2026-10-31

**A new, map-first layout.** The map gets the window; everything else is in three tidy places.

- **One slim bar along the top** instead of a menu bar and a crowded toolbar.
  - Every menu is behind **≡** at the top left (**F10**), and all their keyboard shortcuts still work.
  - One **data button** shows Live / Archive / Files and switches between them; it replaces the separate Live,
    Archive and Open buttons.
  - The radar, panel layout, tilt, the warning switches and the place search are there too.
- **The tools run down the left of the map:** pan, cross section, measure, storm track and 3-D, then storm
  motion, smoothing, dealias and the Σ trail.
- **The drawer at the right replaces the two stacks of side-panel tabs.** It shows one page at a time, and its
  buttons pick which:
  - **Radar:** products, tilts, colour tables.
  - **Layers**
  - **Weather:** Severe, Winter and Tropical behind one switch.
  - **Alerts:** the warning list, plus warnings / watches on the map and "Alert me".
  - **Storms**
  - **Models**
  - **More:** inspector, placefiles.

  Click the button that's on, the ×, or **F9** to fold the drawer away and give the map the whole window.
  The 3-D and cross-section panels open beside the map, next to the drawer.
- **Buttons fit their words** and wrap like text, instead of stretching into big blocks in fixed columns.
- **Fewer duplicates:** warnings and watches on/off and "Alert me" live on the Alerts page (no longer also
  on Layers). The Severe › Winter › Tropical buttons are gone from Layers; the drawer's Weather button does
  that.
- Getting started, the keyboard help and the README describe the new layout.
- **Fix:** labels in the 3-D view (title, legend, heights, towns) could come out scrambled with some graphics
  drivers. They're now drawn as an image first, like the map's.

## 1.25.2 – 2026-10-31

- **Winter (and other county-shaded) warnings no longer make the app lag.** With a big winter outbreak on the
  map, every redraw used to repaint hundreds of counties, about a third of a second each time: panning,
  zooming and loops all stuttered.
  - The shaded areas are now drawn once into a picture a little larger than the map. Loops and other redraws just
  stamp it, panning slides it, and zooming stretches it until you stop, then redraws it sharp.
  - Outlines carry no more detail than the screen can show.
  - Each warning's merged outline is kept when warnings refresh, instead of being rebuilt every minute.
  - A redraw now takes a few milliseconds instead of about 300.
  - Merged outlines are also cleaner: short stubs of county border no longer show inside an area.

## 1.25.1 – 2026-10-29

- **Warning switches, top right: one click each again, no menu.** A compact strip of coloured dots with short codes
  (TOR, SVR, FFW, WIN, TRO, OTH, WAT). Click one to hide or show that type. Hidden types get a hollow dot and
  struck-through code. Right-click a type for "Only this type", "Show all types" or the Warnings panel. In a
  narrow window just the dots stay.
- **The Warnings panel no longer has its own row of type buttons:** it's just the list.

## 1.25.0 – 2026-10-29

- **More breathing room everywhere.** The interface was squeezed too tight after 1.22:
  - Text is a little larger (10 pt instead of 9 pt).
  - Buttons, chips, fields, menus and tabs have more padding.
  - Panels have proper margins, more space between sections and between rows of buttons, and taller tab bars.
  - The side column is wider by default (about 430 px on a large screen). A side column still at the old width
    widens once, keeping your arrangement.
- **The top bar is calmer:** the seven warning-type buttons are now one **Warnings** button. Its coloured dots
  show which types are on, and its menu switches them. The same buttons are back in the Warnings panel. With
  the room this frees, the toolbar buttons show their names again on wide windows.
- **Fix:** one-time hints (the blue "Got it" bubbles) were hidden behind the map and only a sliver showed at
  the edge. They now float on top and move with the window.

## 1.24.0 – 2026-10-21

### 3-D view
- **No more "needs Level II data" when there's a scan to show.** When the newest frame only has Level III products
  so far (the full scan is still downloading), or the live scan has only a tilt or two, the 3-D view shows the
  nearest complete scan and says so in its status line. When there really is nothing to build from, it says why:
  still downloading, or a TDWR airport radar (Level III only: pick a nearby WSR-88D).
- **Slices:** an upright cross-section (any direction, anywhere across the box) and/or a flat slice at any height,
  showing the data on them, with the rest of the storm faded to a level you choose.
- **Show a tilt** as the cone it really is (the beam rises as it goes out).
- **Colour surfaces by another product:** storm-relative velocity on the reflectivity surfaces shows the rotation,
  CC shows the debris or hail. A second legend shows that product's colours.
- **Column profile:** click the storm to pin a column; a chart of the values up it (with the 18 and 50 dBZ tops)
  appears in the corner. Esc clears it.
- **Cut "Facing you":** an upright cut square on to the camera that follows it round (the north–south and east–west
  cuts looked edge-on from some angles).
- **Save turning video…** (View menu): an MP4 or animated GIF of the storm turning once round.
- **Realistic lighting:** a new Lighting section with presets (Natural, Dramatic, Soft and hazy, Bright, Moonlit
  night) and sliders for exposure, sunlight, sky light, cloud thickness, rain shafts, silver-lining edges, softness,
  ground shadows, moonlight and how often lightning flashes. **Time of day** under Sun moves the sun along its real
  path for the day of the scan.
- **Fixes:**
  - Docking the 3-D panel back after floating it, or reopening it, squeezed it into half of the next panel, and
    the 3-D picture then drew over that panel. It now goes back beside the map at about its old size, and the
    picture never spills out of its column.
  - Closing the panel left the old storm on screen when it opened again.
  - The strongest echo said "at 0 ft". It's now reported at the height the radar measured it.
  - "From the ground" stood under the anvil looking at its underside. It now stands far enough off to see the
    whole storm.
  - Glassy outer surfaces (30 dBZ in dark green) were nearly invisible against the dark background. They're lighter
    with a bright rim, and surfaces are closed where the box walls cut through a storm.
  - The title is readable over a bright sky (Realistic), and in a narrow view the legend no longer covers it.

### Warnings
- **As fast as possible:** tornado, severe thunderstorm, flash flood, extreme wind, marine, snow squall and dust
  storm warnings (and tornado / severe watches) are checked **every 10 seconds** on their own, and also every 15
  seconds in **Iowa State's live feed**, which reads the NWS's own text feed and is often a minute or more ahead of
  the NWS alert service. Whichever has a new warning first puts it on the map (and flashes it). An upgrade there (a
  tornado warning becoming observed) shows at once. Everything else is still checked every minute. Connections are
  kept open between checks. Settings → Warnings → "Fastest warnings" turns the Iowa State feed off.
- A warning covering your location alerts once, whichever feed it showed up in first.

### Radar data
- **Live data is checked every 8 seconds** (was 15; a setting still on the old default moves too). While a scan is
  coming in, the next check is 3 s later (was 4).
- **Finding the live scan is quicker:** RadarForge remembers each radar's place in its numbered scans between runs
  and checks the next few in one go. A full search looks at 16 numbers at a time instead of one after another.
- **The archive list asks only for the last hour or so** instead of the whole day, and the newest scan and the loop
  share one listing.
- Previous scans download six at a time (was four), and the rest start sooner after the first.

## 1.23.0 – 2026-10-21

- **Street cameras show which way they look.** A small cone points out from each camera icon in the direction it
  faces; a camera with several views gets a cone per view.
  - **Solid cones** come from the agency itself: 511 view names like "Looking North", or the direction of travel a
    camera covers ("Northbound", "I-90 EB", California's direction field).
  - **Dashed cones** are a best guess for Windy webcams, which don't report a direction: they're read from the
    title when it says one ("Albany › South-West", "Harbor (SE)", "view to the east"). Street names like
    "North Main St" are never taken as a direction.
  - Hovering a camera and the camera window say which it is: "Faces north", "Eastbound lanes" or "Probably faces
    south (going by its title)".
  - Turn the cones off in Camera sources & keys → "Show which way cameras look".

## 1.22.1 – 2026-10-18

- **Nothing overlaps in the bottom bar any more.** With a larger desktop font, or a long live time, the cursor
  readout used to run over the loop speed and frame count. The loop controls now always keep their room, and the
  readout and messages shorten with "…".
- **Toolbar groups no longer crowd the buttons:** quieter trays sit exactly behind their buttons, with more space
  between groups.
- **Panel tabs:** when there are many tabs in one group, the one you're on keeps its whole name, and the others
  share the rest.
- **Desktops that set their font size in pixels** (some KDE setups) now get the same compact 9 pt interface too.
- **Map panel titles, readouts and messages stay sharp with display scaling** (125 %, 150 %…): before, their
  letters could come out jumbled and overlapping.

## 1.22.0 – 2026-10-17

### A cleaner, slimmer interface
- **New look:** a cool graphite theme with one calm blue accent. The previous look is still there as the
  **RadarForge Classic** theme (Settings → Themes).
- **Softer switches:** a switch that's on is a soft blue tint with blue text, one that's off a faint tile. No more
  walls of solid blue buttons.
- **Slimmer everywhere:**
  - thinner menu bar, toolbar, panel tabs and switches; less padding in fields, lists and menus;
  - a 9 pt interface font on desktops that default to bigger;
  - thin scroll bars, small round slider handles, proper checkboxes and radio buttons, rounded menus and lists.
- **One bar at the bottom:** the loop controls, time, speed and frame count share the bar with the status
  messages. Long messages end in "…", and hovering shows the whole text.
- **Organised toolbar:** the buttons sit in groups on faint trays (data, layout, tilt, mouse tools, storm motion,
  display switches). Radar / Models is a single segmented switch. The warning toggles are small pills.
  - At narrow widths Radar / Models shrink to icons first, so every button still fits at 1280 px.
- **Panel tabs fit:** "Products · Models · Warnings · Storm cells" are no longer cut short. The active tab is
  underlined.
- **Tidier side panels:**
  - section headers in sentence case, e.g. "Warnings (3 on)";
  - explanations moved from paragraphs into tooltips;
  - Severe, Winter, Tropical and Clean share one row;
  - the tropical checkboxes are in one column, so long names aren't cut off.
- The side-panel switch in the menu bar is icon-only. The map's panel titles have rounder corners.

## 1.21.1 – 2026-10-17

- **3-D view: the storm no longer vanishes at some angles.** A cut left on from Surfaces or Volume was cutting the
  realistic picture away. Realistic now never cuts, and its options hide the Cut section.
- **Cut open** in Surfaces and Volume behaves predictably:
  - **Depth** is how far the cut reaches in from your side, and it never removes everything.
  - The cut side only swaps when you rotate past the middle of the box, not every time you cross the cut line.

## 1.21.0 – 2026-10-17

### 3-D view, rebuilt
- **Realistic style (new):** what the storm would look like to your eyes.
  - Clouds where the radar sees echo, reaching a little beyond it (cloud droplets are too small for the radar),
    with billowed edges. Rain shafts fall below the cloud base where the radar shows rain.
  - Lit by the sun where it really was at the scan time and place, worked out from the radar's position. You can
    also pick morning, midday, afternoon, sunset or your own sun.
  - Light scatters through the cloud: sunlit tops, dark bases, silver edges against the sun and warm light at
    sunset.
  - A real sky, and fields with section roads below. The storm casts its shadow on the ground, rain wets it, and
    haze thickens with distance.
  - Lightning flickers in the strongest cores, with a cloud-to-ground stroke now and then. At night it's the
    only light.
  - It opens on the ground, a storm chaser's distance away with the sun behind you (**G** goes back there). Drag
    up into the sky or zoom out for the view from a plane.
  - It starts in true proportions (height × 1). Cloud base, visibility, rain shafts and lightning are adjustable.
- **Shadows** for Surfaces and Volume: the storm shades itself and its inside is darker, so the shape reads at a
  glance. You can turn them off in the options.
- **Storm numbers on the view:** strongest echo and its height (marked in 3-D), echo tops (18 and 50 dBZ) and
  VIL.
- **Hover anywhere** for the value the eye meets there, and the strongest value behind it.
- **Smoother camera:** views glide into place. There's a new **From the ground** view, **Spin slowly** for a
  turntable, and **Copy image**.
- **Cleaner panel:** one bar along the top (Area, product, Surfaces / Volume / Realistic, Follow, View, ⚙).
  The options sit in a column beside the view, in sections: Surfaces or Volume, Sun & sky, Cut open, Scene.
  - The column folds away with ⚙, and starts folded when the panel is narrow.
  - Common surface levels are one click away (▾ next to Levels).
- Labels stay readable over a bright sky. The map and the labels can each be switched off.

## 1.20.2 – 2026-10-16

### New
- **SPC outlook products:** pick the day, then **Risk** (categorical), **Tornado**, **Wind** or **Hail** for days
  1 and 2, or **Any severe** for day 3. Probabilities are drawn in SPC's colours with % labels, and
  significant-severe areas are hatched. Hover a line for what it means. In the **Severe** panel and
  **Layers → Severe → Storm Prediction Center**.
- **Warning toggles in the toolbar:** Tornado, Severe, Flood, Winter, Tropical, Other and Watches sit at the
  right end of the toolbar, each with a dot in its line colour. They shorten (TOR, SVR…) when the window is
  narrower. The Warnings panel no longer spends room on them.

### Fixed
- **Rotation tracks and Hail swath** (Severe panel) are on / off buttons that show which one is on. When MRMS has
  no rotation or hail near the radar, the status bar and the map caption now say so, instead of showing nothing.
- A model whose newest runs can't be found (often the GFS between runs) no longer searches NOAA again and again:
  it tries once a minute and says so in the Models view.
- Settings saved from two places at once could fail ("could not save … settings.tmp").
- A Level II file that can't be decoded now gets its own error, instead of being tried as Level III with
  confusing warnings.
- The toolbar no longer squeezes its buttons when there's room (hidden buttons were being counted).
- Menu paths in messages and dialogs match the reorganised menus (street cameras, location tools, storm tracks).
- Preset messages keep "SPC" and "MRMS" in capitals.

## 1.20.1 – 2026-10-15

- **Severe, Winter and Tropical have their own side panels.** The Layers panel was getting crowded, so each kind
  of weather now has a tab with:
  - a **Set up the map for …** button (the preset);
  - only the switches that weather needs;
  - buttons that open its model maps.
- **Model maps one click away:**
  - **Severe set:** HRRR CAPE, 0–1 km helicity, 0–6 km shear and STP in four panels. There's also a storm-scale
    set and single maps.
  - **Winter set:** precipitation type, snowfall, freezing rain and temperature. There's also a snow set.
  - **Tropical set:** the GFS over the Atlantic.
- **Layers** keeps the layers for any weather: warnings on / off, radar overlays, satellite & observations, radar
  display and the map.
- **Menus match the panels:** the Layers menu groups everything under **Severe**, **Winter** and **Tropical**,
  then the general layers.
- **New default panel arrangement:** Layers / Severe / Winter / Tropical on top, then Products / Models /
  Warnings / Storm cells. The Inspector is in the Panels menu.
- **Getting started** points to the weather panels and the severe model maps.

## 1.20.0 – 2026-10-15

Forecast models, winter weather, hurricanes, and a reorganised layout.

### Models view (new)
- **A second view beside the radar:** the **Radar / Models** switch at the top left, or **F6**. Forecast maps
  from four NOAA models, Pivotal-Weather style:
  - **HRRR** (3 km, hourly, 18–48 h), **NAM 3 km** (60 h), **RAP** (13 km, 21–51 h) and **GFS** (0.25°, 16 days).
  - Only the fields on screen are downloaded from NOAA's buckets on AWS (about 0.5–3 MB each), and kept in the
    cache folder.
- **Fields:**
  - Severe: simulated radar, surface / mixed-layer / most-unstable CAPE, CIN, 0–1 and 0–3 km helicity,
    0–6 km shear (with shear arrows), STP, supercell composite, updraft-helicity tracks, 700–500 mb lapse
    rates, lifted index.
  - Surface: temperature (with the 32 °F line), dewpoint, humidity, 10 m wind barbs, gusts, simulated radar
    with isobars, precipitable water.
  - Upper air: 500 mb heights and wind, 500 mb vorticity, 850 mb temperature and wind, 250 mb jet.
  - Precipitation and winter: total precipitation, precipitation type, snowfall (10:1 and the model's own),
    freezing rain, snow depth.
- **Each panel shows its own field** (keys 1–6 for more panels), all at the same forecast hour.
- The **Models panel** lists the fields by group, with what each one means. Right-click a panel to change its
  field or open a **model sounding** at that spot and hour.
- **← →** step the forecast hours, **Space** plays them; the run and the area (CONUS or a region) are picked
  in the toolbar. The newest run is found automatically.
- The pictures are made for the part of the map you're looking at, so they stay sharp when you zoom in.

### Winter
- **Precipitation type on the radar:** the new **Precipitation Type Reflectivity** product colours the radar's
  own reflectivity by rain, snow, sleet or freezing rain, from the HRRR analysis for each scan's hour (past
  scans too).
- **Freezing line:** the HRRR's 32 °F line at the surface for each scan's hour.
- **Snowfall totals:** NOAA's gridded snowfall analysis (NOHRSC) for the last 24, 48 or 72 hours.
- **Winter storm warnings and advisories:** blizzard, winter storm, ice storm, lake effect snow, winter weather
  and freezing rain, extreme cold, cold weather, freeze and frost. They're issued for whole counties, so they
  are shaded as one area under the storm warnings. A **Winter** filter turns them all on or off.
- **Winter storm reports:** snow, blizzard, sleet and freezing rain have their own type and filter; snow
  reports show their total on the map.
- A **winter reflectivity** colour table that spreads light snow over more colours.

### Tropical
- **Active storms** from the National Hurricane Center: position, strength and movement, the forecast
  **cone and track** (with times and strength at each point), the **wind field** (tropical-storm, 50 kt and
  hurricane force), the past track and the **coastal watches and warnings**.
- **Hurricane, tropical storm and storm surge warnings and watches**, shaded by county.
- **When it reaches you:** the new **Tropical** panel works out the closest approach and when
  tropical-storm-force (and hurricane-force) winds arrive at your location, from the official forecast.
- **Model tracks** ("spaghetti"): the official forecast with the GFS, HAFS, Canadian, UK and others.
- **Tropical outlook:** the areas being watched, with their 2- and 7-day chances.
- **Buoys and coastal stations:** wind, gusts, waves, pressure and water temperature.
- **Satellite on the storm:** the GOES layer can follow a storm with the 1-minute mesoscale view.
- **48- and 72-hour MRMS rainfall** for slow, wet storms.
- **Past storms:** pick any Atlantic or East Pacific storm since 1950 and **replay its landfall** (the archive
  radar nearest it, its best track, and the NHC forecast of the time with an approximate cone), or show its
  whole track. **Historic tracks** shows every storm that passed near you or the map centre, coloured by
  strength.

### Layout
- **Layers panel** (was Quick, still F8): **presets** at the top set the map up for the kind of weather in one
  click – **Severe**, **Winter**, **Tropical** or **Clean** – then every layer, grouped: Warnings, Storm reports
  & chasers, Storm Prediction Center, Winter, Tropical, Radar overlays, Satellite & observations, Radar display
  and Map. Radar controls moved out of it to the toolbar and the Radar menu, where they always were too.
- **Menus match the panels:** the Layers menu has the same groups in the same order, a new **Models** menu, and
  the Location menu's items are now under **Tools → My location & places**.
- **Getting started** rewritten for the new layout; the first visit to the Models view shows a short hint.
- The side panels are arranged again once (Layers, Products and Models on top; Warnings, Tropical, Inspector
  and Storm cells below).

## 1.19.0 – 2026-10-14

New default colour tables, warnings that match each scan's time, classic warning colours, flashing new
warnings, and a friendlier layout for new users.

### Colour tables
- **New defaults:**
  - WxVortex for reflectivity.
  - Enhanced for velocity, in mph.
  - Heatseaker for correlation coefficient.
- Colour tables you loaded yourself are kept. The earlier RadarForge tables are in
  `radarforge/products/palettes/classic` if you want them back.

### Warnings
- **Each scan shows the warnings of its own time.** Stepping back through a loop, live or archive, shows the
  warnings that were in force at that scan, with the polygons as they were then (an update can shrink a
  warning).
  - The newest live scan shows what's in force now.
  - The warnings for the loop's whole span are downloaded once, from Iowa State's warning archive, so
    stepping through is instant. The recent end is refreshed every few minutes.
  - Before, live loops showed today's warnings on every scan, and archive loops downloaded the warnings
    again for each scan.
- **Classic colours by default:**
  - Green flash flood, yellow severe thunderstorm and red tornado.
  - Magenta for a confirmed, PDS or emergency tornado.
  - **Settings → Warnings → NWS colours** switches back. Lines you changed yourself are kept.
- **New warnings flash.** A warning that has just been issued, or upgraded (e.g. a tornado warning becoming
  "observed"), pulses on the map for 8 seconds. **Settings → Warnings** sets how long, or turns it off.

### Easier to find your way around
- **Getting started:** a one-page tour of the basics (Help → Getting started). It opens by itself the first
  time RadarForge runs.
- **Quick panel:**
  - A new **Radar & loop** section at the top: choose a radar, live data, past data, open files, panel
    layout and loop length.
  - Sections are in order of use, and labels are spelled out ("Storm reports", "Severe outlook",
    "Discussions", "Strike density", "Hover details"…).
  - On new installs, the specialist sections (MRMS, cameras, storm tools) start folded.
- **Menus:**
  - **View** is split into *Radar display* (smoothing, dealiasing, trail, velocity filter, colour tables)
    and *Screen* (colour bars, cursor, hover details, theme, map colours).
  - **Radar** is grouped into *Radar*, *Data* and *Loop & tilt*, and gains **Loop length**.
  - "Open archive…" is now **Open past data (archive)…**, and "Pop-up details on hover" is now **Hover
    details**.
- **Side panels on new installs:** Quick and Products on top; Warnings, Inspector and Storm cells below.
  Placefiles opens when you use it (Layers → Placefiles…).

## 1.18.1 – 2026-10-11

- **Fixed: zooming in could turn a mesoscale discussion into a solid grey block** covering the radar. With
  city labels on, the outline was filled with the colour of the city dots drawn just before it. Every map
  layer now starts from a clean slate, so no layer can pick up another's colours.

## 1.18.0 – 2026-10-11

New scans load smoothly in live mode, and Level III panels no longer get stuck on "No Level III … for this
time".

### Level III tilts
- **The right product for every tilt.** Level III comes in slices: N0 (0.5°), NA (0.9°), N1 (1.3°), NB (1.8°),
  N2 (2.4°) and N3 (3.1°). RadarForge only knew N0–N3, so at 0.9° it asked for N1 (really 1.3°), and some
  tilts were never downloaded at all.
- **Changing the tilt now downloads that tilt's Level III.** Before, the download list only changed with the
  layout or a panel's product. After a tilt change, panels could wait forever for a product nobody asked for.
- **Panels pick by the product's own elevation**, so clear-air scan patterns, where N1–N3 sit higher, show the
  nearest tilt too. The header says which slice it is.
- **No more empty Level III panels while a new scan comes in.** A panel shows the previous product, marked
  "(earlier volume)", until the new one arrives. Level III products appear a few minutes after each scan.
- **Level III arrives sooner.**
  - It's checked every 5 seconds while the newest volume is still missing a product on screen, and every 15
    seconds otherwise.
  - Before, the check was tied to the live poll, so with the default settings it only ran every 30 seconds.
  - A product asked for while a check is running is fetched straight after it, not at the next round.

### New scans in live mode
- **The picture fills in like the beam going round.** A sweep still coming in is drawn over the same tilt
  from the volume before, marked "(scanning)". Before, it grew out of an empty panel.
- **Your tilt stays put.** At the start of each volume, panels used to drop to 0.5° (the only tilt scanned so
  far) and jump back later. Now a tilt the radar hasn't reached yet shows the volume before, marked
  "(prev vol)", until it's scanned.
- **Any tilt can be chosen at any time.** The tilt list comes from the last complete volume, so pressing Up
  early in a scan no longer does nothing.
- **SAILS:** while the extra 0.5° pass is coming in, panels keep the complete first pass instead of a half
  circle.
- **New volumes are found sooner.** After a volume ends, RadarForge checks again within seconds for the next
  one, instead of at the next 15-second poll.
- **Feed hiccups recover faster:**
  - A volume whose last chunk never arrives is left after 15 seconds of silence, instead of 90.
  - A chunk that never arrives is skipped after 12 seconds, instead of 30.
  - The complete archive file still replaces those volumes once it's published.

## 1.17.0 – 2026-10-10

Search for places, a hover box for warnings, clickable warning outlines and clickable storm chasers.

### Search places
- **A search box at the top right** (**Ctrl+F**, or **Location → Search places…**).
- **Towns appear as you type**, from the town list built into RadarForge, so this works offline. They show
  their state, so the right Springfield is easy to pick. Typing "Springfield, MO" or "springfield missouri"
  narrows it to one state.
- **Press Enter to search OpenStreetMap** for towns, roads, addresses and landmarks. Results nearer the map
  come first.
- **Picking a result** zooms the map to it, switching to a nearer radar if it's far away. A pink pin marks the
  place, and roads and town limits are outlined. **Esc**, or clearing the box, removes the marker.
- **Coordinates** such as 35.22, -97.44 work too.

### Hover box
- **Rest the mouse on a warning's outline for a moment** (0.4 s) and a box beside it shows:
  - What it is and how long is left.
  - Its tornado, hail and wind tags, and which way the storm is moving.
  - The storm reports inside it, e.g. "2 hail (largest 1.75 in), 1 tornado".
- **RadarForge now draws all hover pop-ups itself**: watches, discussions, storm reports, chasers,
  observations, placefiles and radar sites. The system tooltips used before didn't show over the map on
  some setups.
- Saved and copied images don't include the box.

### Click a warning's outline
- **The pointer becomes a hand** over anything a click opens: warning, watch and discussion outlines, an
  "MD" label, storm reports, chasers, street cameras and radar sites.
- **Clicking a warning's outline** opens its details panel. Clicking inside a warning no longer opens it,
  so clicks while looking at a storm don't pop it up. The shapes that spot sits inside are listed too.
- **Right-clicking inside a warning** still offers **Details: …**.

### Storm chasers
- **Click a chaser** for their details: which way they're driving, when their position was sent, and what
  they share on Spotter Network.
- **Links open in your browser.** This works for links in a chaser's details, and in any warning, report or
  discussion text in the panel.

## 1.16.0 – 2026-10-09

### Map lines under the radar
- **Roads, state and county lines, borders and lakes are now drawn beneath the radar data**, so the echoes
  cover them instead of the lines cutting through the storms.
- City names, radar sites, range rings, warnings and other overlays stay on top.
- **To put the lines back on top:** turn off **Layers → Map → Map lines under the radar**, or the setting in
  **Settings → Display**.

## 1.15.0 – 2026-10-09

Click a warning, watch, mesoscale discussion or storm report on the map to open a details panel.

### Details panel
- **Click inside a warning or watch** to see its details:
  - When it was issued, when it ends and how long is left.
  - Its tags: tornado (radar indicated or observed), hail size, wind gusts and damage threat.
  - Which way the storm is moving and how fast.
  - The counties it covers, and the full warning text with its safety instructions.
- **Archive warnings** show the warning text and its later updates, from Iowa State's warning archive.
- **Click inside a mesoscale discussion, or on its "MD" label,** for the full discussion. **Open on the SPC
  website** is in the panel.
- **Click a storm report** for where and when it happened, who reported it and the full remarks.
- **Overlapping shapes:** when a warning sits inside a watch or a discussion, a list at the top of the panel
  picks between them. The SPC outlook there is listed too.
- **Highlight:** the warning shown is outlined on the map while the panel is open.
- **Buttons:** **Go to it** zooms the map to it, and **Copy text** copies the details.
- **Other ways in:** right-click the map → **Details: …**, or right-click a warning in the **Warnings** side
  panel → **Details…**.
- The panel replaces the old window for reading a mesoscale discussion.

### Hover pop-ups
- **Easier to catch:** the pop-up for a warning, watch or discussion now appears a little further from its
  outline, and on a discussion's "MD" label.
- They now say to click for the details.

## 1.14.0 – 2026-10-09

Radars load faster and more reliably, and a loop is now 10 frames unless you choose more.

### 10 frames by default
- **New default:** choosing a radar loads a 10-frame loop.
  - If your settings still have the old default of 12, they change to 10.
  - A length you picked yourself is kept.
- **Choosing more:**
  - The **frames** button beside the timeline offers 6 to 60 frames, plus **Other number…**.
  - **Settings → Loop & live** takes any number from 1 to 60.
- **Longer loops fill in straight away.** Before, the extra frames waited for the next archive check, up to
  90 seconds later.

### Switching radars
- **The radar you left stops loading.** Its downloads, decoding and Level III stop as soon as you pick
  another radar. Before, they carried on and the new radar's files waited behind them, so clicking
  through a few radars could double the wait.
- **Level III comes in at once.** Its first check used to be skipped while the previous radar's check was
  still running, which left the panel empty for up to 30 seconds. Rarely, the new radar's Level III then
  stopped updating altogether.
- **No more empty panels while the current scan loads.** Level II panels show the newest volume already
  loaded, marked "(prev vol)". Before, they could show "No Level II volume for this frame" for several
  seconds.

### Loading the loop
- **Each volume is decoded as soon as it downloads**, newest first. Before, nothing was decoded until every
  file had arrived, and then one at a time.
- **The newest file downloads first, on its own**, so the first picture comes sooner. The rest then download
  several at a time.
- **Files stream straight to disk** instead of being held in memory as they download.
- **Level III fills the whole loop.** Its files download several at a time, and enough are fetched to reach
  the oldest frame. With SAILS, each volume can have up to four, so the old count only covered the last few
  volumes.
- **In tests** with a simulated 100 Mbit/s connection:
  - A 10-frame loop was ready to play about a quarter sooner after choosing a radar.
  - After clicking through several radars, it was ready in less than half the time.
  - A 30-frame loop was ready about 40% sooner, using a little less memory.

### Steadier
- **The map stays smooth while a loop decodes.** The decoder processes run at a lower priority than the
  app, and one is always kept free for what's on screen.
- **Live catch-up runs in a decoder process.** When a live volume has many new chunks, they are now decoded
  there instead of in the app itself.
- **A stuck or crashed decoder process is restarted.** Before, one slow decode could switch RadarForge to
  slower in-app decoding until it was restarted.
- **Level III lands on the right frame.** While the loop downloads, a product whose own volume hasn't arrived
  yet waits on a frame of its own. Before, it could land on an older frame and stay there.
- **Each volume is decoded once.** A second request for a volume that took over two minutes used to start a
  second decode of the same file.
- **Long loops use less memory.** A long loop kept up to 40 decoded volumes in memory, whatever the volume
  cache was set to. Loops of more than 40 frames also decoded volumes again while playing.
- **The loop no longer pauses on frames with a missing product.** A frame without one of the panels'
  products (often Level III) made the loop wait on it every time round.
- **Fixed rare glitches while frames arrive:** a brief "no data", or a jump in the timeline, when the frame
  list was read while a frame was being added.

## 1.13.0 – 2026-10-07

### Live data from polling servers
- **Radar → Live data source** picks where live Level II comes from:
  - NOAA on AWS, as before and still the default.
  - Iowa State's free Level II polling server.
  - Any GR2Analyst-style polling server you add (the address GR2Analyst calls the polling URL).
- **Settings → Loop & live** lists the servers, with **Add**, **Edit**, **Remove** and **Test**. **Test**
  lists the current radar's volumes on that server.
  - A subscription server takes your user name and password in the address
    (`https://user:password@server/path/`). Lists and messages show it as `***`.
- **How it fetches:** RadarForge reads the server's `dir.list`, loads the loop from it, and then downloads
  only the new part of the volume being scanned (a byte-range request, as the servers ask).
- **Where it says so:** the live badge names the server.
- **If the server fails:** when it can't be reached or has nothing for the radar, live data comes from AWS
  instead.
- Archive data and Level III still come from AWS.

## 1.12.0 – 2026-10-07

A new 3-D storm view, and Level III velocity (N0G) that shows up in live mode.

### 3-D view, rebuilt
- **Drawn on the graphics card by ray marching**: every pixel walks through the storm front to back, so
  see-through layers always blend in the right order. The old view drew its see-through shells in the
  wrong order, which made the green mush.
- **Two styles:**
  - **Surfaces:** lit surfaces at the levels you choose. The innermost is solid and the outer ones are glassy.
  - **Volume:** a see-through cloud in the colour table's colours, denser where values stand out.
- **Products:** reflectivity, dealiased velocity, storm-relative velocity, CC, ZDR, KDP, spectrum width
  and azimuthal shear.
  - Dual-pol products are hidden where reflectivity is weak, because there they are only noise.
  - Other products get a faint 30 dBZ reflectivity outline, so you can see where in the storm they are:
    for example the debris column (low CC) inside the Moore storm.
- **A better grid underneath:**
  - Each tilt is sampled smoothly, and points between beams are interpolated in height, the way you'd
    read a stack of tilts.
  - Above the highest beam, the radar's cone of silence is left empty instead of being made up.
  - A 40 km box builds in a fraction of a second.
- **The scene around it:**
  - The lowest tilt and the map (states, counties, roads, towns) on the floor.
  - A height scale in kft or km.
  - A compass and a colour legend.
- **Cut plane** (north–south, east–west or at a height): the half facing you is cut away, and the cut face
  shows the data.
- **Follow loop**: the 3-D view shows the frame on the map and plays along with the loop. Frames are kept
  (up to 160 MB), so the second time round the 3-D loop is smooth.
- Vertical exaggeration, box height, grid detail, preset angles (from above, south, west ...), double-click
  to centre, **R** to reset, and **Save image…**.
- On a slow graphics card it draws at a lower resolution while you rotate it, and sharpens when you stop.
- **Panel layout:**
  - The 3-D panel opens beside the map at about half its width, instead of as a thin strip under it.
  - Its controls wrap onto more lines when the panel is narrow, so none are cut off.

### Level III
- **N0G (and other Level III) no longer goes missing in live mode.**
  - A new live volume has no N0G for its first minute or two, and RadarForge only checked Level III once a
    minute. So the newest frame, the one you're usually looking at, was empty for much of every volume.
  - Now a new frame keeps the previous volume's product until its own arrives. The panel says
    "(earlier volume)" while it does.
  - Level III is checked every 20 seconds, and each check lists only files newer than the last one it
    saw, so it's cheaper than before.
- A Level III download or decode that fails is tried again (up to 3 times) instead of being skipped for good.

## 1.11.1 – 2026-10-05

Much less memory. In live mode RadarForge used to keep growing: a 12-frame, 6-panel live loop passed
4 GB within minutes and kept climbing. It now stays at about 1–1.5 GB.

### Memory
- **Decoded radar volumes are kept compressed** in memory: 3.5–7× smaller (a volume takes about
  6–12 MB instead of about 40 MB). Only the sweeps being worked on are unpacked, which takes a few
  milliseconds.
- **Live mode no longer piles up old data.** Each live update made new panel images and a new tilt list,
  and the old ones stayed. Those kept up to 64 earlier volumes alive. Earlier revisions are now let go
  as soon as a newer one arrives, and so are frames that have left the loop.
- **The rendered image cache counts everything it holds.** It stored a second copy of each image for
  the graphics card without counting it, so its 600 MB limit really meant about 1 GB. That copy is now
  dropped once the image is on the graphics card. The default limit is 300 MB (an unchanged 600 MB
  setting moves to 300 MB), but never less than the loop on screen needs.
- **Decoder processes are much smaller:** about 70 MB each instead of about 230 MB. Only one of them
  loads MetPy, the library the Level III products need, and they give memory back after each volume.
  There are at most 3 of them for Level II.
- The live feed no longer keeps every radial of the volume being scanned once its sweeps are complete.
- Dealiased velocity is kept at half the size.
- On Linux, freed memory is handed back to the system after loading and every minute while idle. Fewer
  per-thread memory pools are used.
- **Settings → Performance** shows how much memory RadarForge and its decoder processes are using.

## 1.11.0 – 2026-10-05

RadarForge now keeps itself up to date, and the panel layouts are one key away.

> Updating to 1.11.0 itself is still done by hand (1.10.0 has no updater). From 1.11.0 on, new versions
> install from inside RadarForge.

### New
- **Automatic updates.** About once a day RadarForge asks GitHub whether a newer version is out. If
  there is one, an **Update to …** button appears at the bottom right. It opens the release notes of
  every version since yours and installs the update the way RadarForge was installed:
  - **Windows installer:** downloads the new setup. RadarForge closes, the update installs with only a
    progress window, and RadarForge starts again.
  - **AppImage:** downloads the new AppImage and puts it in place of the old file. The name and place
    stay the same, so shortcuts and menu entries keep working. Then **Restart now**.
  - **install.sh (Linux):** runs the new version's installer and shows its output. It finishes even if
    RadarForge is closed meanwhile. Then **Restart now**.
  - **install.bat (Windows):** RadarForge closes, a window shows the installer updating it, and
    RadarForge starts again.
  - **run.sh / run.bat:** saves the new ZIP to Downloads. A git checkout shows the notes only.
- **Help → Check for updates…** looks right away. **Skip this version** hides an update until a newer
  one comes out.
- **Settings → General → Updates** switches the daily check off.
- Every download is checked against the size and SHA-256 checksum GitHub lists for it. Only files
  from RadarForge's own GitHub releases are accepted, and only files carrying the new version number.
- Right after a release, GitHub needs a few minutes to build the Windows setup and the AppImage.
  RadarForge waits for them and checks again an hour later.
- **Number keys 1 … 6 set the number of panels**, on the number row or the number pad. Alt+1 … Alt+6
  still work. View → Panel layout shows each key. Typing numbers into a text box is unaffected.

### Installers
- The Windows setup removes the previous version's program libraries before copying the new ones, so
  nothing left over from an older version can clash.
- Started by the updater, the setup first waits for RadarForge to finish closing, closes anything
  still using its files, and starts RadarForge again when it's done.
- `install.bat` doesn't wait for a key press at the end when the updater runs it. It still waits when
  something went wrong.

## 1.10.0 – 2026-10-04

A tidy-up of the whole program: everything has one obvious home, the common switches are one click away,
and it loops, opens settings and closes faster.

> The first start after updating puts the side panels in the new default arrangement, once.
> **Panels → Reset panel layout** does the same at any time.

### New
- **Quick panel** (**F8**, or **Quick** at the top right): every on/off switch in one place as one-click
  buttons, in sections that fold away:
  - Display: smoothing, dealias, Σ trail, colour bars, linked cursor, pop-ups, velocity filter.
  - Warnings & outlooks: warnings, watches, reports (1–24 h), SPC outlook (day 1–3), SPC MDs, chasers.
  - Radar overlays: storm tracks, hail, melting layer, storm flags, range rings.
  - Satellite & lightning (channel, opacity slider, flash window), MRMS swaths (product, opacity).
  - Observations & cameras, map layers, storm tools, location alerts.
  - Each section title says how many of its switches are on. The buttons and the menus always agree.
  - It rearranges into fewer columns when the panel is narrow, so nothing is cut off.
- **Data age badge** at the bottom right: *LIVE scanning now*, or how many minutes old the newest live
  volume is (green, then amber, then red), *ARCHIVE* with the date, or *FILES*. The window title names
  the radar and the mode.
- **Loop buttons** beside the timeline: **fps** and **frames** set the loop speed and length in one click.
- **Layout button**: one toolbar button with all six panel layouts.
- **Tilt ▲ / ▼ buttons** either side of the tilt box.
- **Help → Check optional components…** shows whether lightning files, MRMS decoding, alert sounds,
  MP4 export and model soundings all work on this computer.
- **View → Reset view (Home)** and **Radar → Tilt → Lowest tilt**.
- Settings: new **Data layers** page (satellite channel and opacity, lightning window, MRMS product and
  opacity, camera keys) and **Alerts** page (sound, volume, my-location alerts, saved places).
  Dealiasing and the Σ trail are on the Display page. Every page has a short description.

### Reorganised
- **Menus**, one home per topic:
  - **File**: data in and pictures out.
  - **View**: how the radar is drawn.
  - **Radar**: which radar and when.
  - **Layers**: everything drawn on the map, in three captioned groups (warnings & outlooks, weather data,
    radar & map).
  - **Tools**: mouse tools and storm analysis.
  - **Location**, **Panels**, **Help**.
- Menus have icons, and on/off items always show their tick.
- **Right-click menu**: the panel's product and colour table first, then what you can do at that spot
  (sounding, rotation history, follow the storm, SPC discussion, nearest radar), then location.
- **Side panels**: Quick, Products and Placefiles on top; Warnings, Storm cells and Inspector below.
  The old Layers tab became the Quick panel.
- Resizing the window resizes the map; the side panels keep their width.
- The shortcuts list (**F1**) has Display and Window sections.

### Faster and steadier
- Settings opens about ten times faster.
- Lightning and street cameras draw much faster when there are thousands of them.
- Loops play without stutter: RadarForge keeps the whole loop decoded when the computer has the memory.
- Closing RadarForge is instant, even with downloads still running.
- Fixed live data sometimes switching to slow decoding for the rest of the session after the download
  cache was tidied mid-download. Cache writes now retry.
- Closing a sounding or rotation history window while it was still downloading could crash. Fixed.
- Cross sections and the 3-D view no longer pause the window while they work out beam heights.
- Network problems are explained in plain words (for example "no connection to api.weather.gov")
  instead of long error dumps.

## 1.9.3 – 2026-10-04

Includes everything from 1.9.1 and 1.9.2.

### Live data: steadier and faster
- The newest volume appears first, within a second or two; the rest of the loop fills in newest first.
- A chunk that never arrives no longer stalls the feed. It's skipped after 30 s, and the volume is
  swapped for the complete archive file when NOAA publishes it, so you don't have to switch radars to fix it.
- A volume that never finishes, or a radar that restarts its numbering, is noticed within about 90 s
  (it used to take 15 minutes).
- Holes in the loop are filled from the archive every 90 s.
- Chunks download in parallel on their own thread, failed downloads retry, and switching radars stops
  the old downloads straight away.
- **Radar → Reload live data (F5)** restarts the feed for the current radar.
- The download cache is kept under 3 GB.

### New
- **Toolbar switches** (also in the View menu):
  - **Smoothing (S)**
  - **Dealias velocity (D)** – unfolds Level II velocity and SRV, and Level III velocity and SRV.
  - **Σ Max value trail (Ctrl+T)** – each panel shows the most extreme value over the loop up to the
    frame shown: hail swaths, rotation tracks, strongest winds. On CC it shows the lowest value, which traces debris.
- **Street cameras** (Layers → Street cameras): traffic camera icons appear when you zoom in. Click
  one for its live picture.
  - California works out of the box.
  - NY, GA, ID, AK, LA, UT, WI, AZ, NV, CT, FL and Windy Webcams (worldwide) need a free key,
    added in Camera sources & keys.
- **Map style** (Settings → Map style):
  - Colours and widths for roads and borders, plus colours for radar sites and cities.
  - Fonts for city labels, radar site labels and panel titles.

### Fixed
- Archive Level III for older dates: falls back to N0Q / N0U when N0B / N0G don't exist.
- Archive loops: Level III no longer creates extra frames without radar data, so every frame has base
  reflectivity and velocity.
- The toolbar fits narrow windows: the words beside the icons are dropped first, so no buttons get hidden.

### Changed
- Warnings panel: **Only in view** is now off by default, and RadarForge remembers your choice.
- Removed the Level III mesocyclone circles and TVS triangles from the map. The Storm cells table
  still lists both.

## 1.9.0 – 2026-10-03

* **Satellite** (Layers → Satellite): GOES-East / West infrared, visible or water vapour under the radar,
  reprojected onto the map, with colour-enhanced IR and an opacity choice. Live data (the Iowa
  Environmental Mesonet's latest CONUS images).
* **Lightning** (Layers → Lightning):
  * GOES lightning mapper (GLM) flashes from NOAA's AWS buckets, coloured by age, for the last 5–30
    minutes. Works with archive cases too. Hover for counts.
  * An NLDN cloud-to-ground lightning-density map (via MRMS).
* **MRMS swaths** (Layers → MRMS swaths): rotation tracks (30 min – 24 h), hail size (MESH, 1–24 h)
  and rainfall (1–24 h) from NOAA's Multi-Radar Multi-Sensor system. Shown for the time on screen, so
  archive cases get them too. Hover for the value. (RadarForge reads the GRIB2 files itself.)
* **Surface observations** (Layers → Surface observations): ASOS station plots – temperature, dew
  point, sky cover and wind barb – decluttered by zoom. Hover for the full report and METAR.
* **SPC day 2 and day 3 outlooks** (Layers → Storm Prediction Center).
* **Model soundings**: right-click the map → **Model sounding here…** for a Skew-T, hodograph and the
  usual numbers (CAPE/CIN, LCL, freezing level, lapse rate, PWAT, 0–1/3/6 km shear, 0–1/3 km helicity,
  Bunkers storm motion, STP) from the RAP, HRRR, NAM or GFS, any forecast hour.
  **Use right-mover as storm motion** sets SRV and the track tool.
* **Saved locations with alert rules** (Location → Saved locations & alerts, Ctrl+Shift+L):
  * Add places by name, coordinates, the map centre or right-click → **Save this location…**.
    "My location" is the first entry (your 1.7 alert setting carries over).
  * Per place: tornado / severe / flash flood / other warnings, watches, storm reports within N miles,
    lightning within N miles.
  * Per place: an alert **sound** (chime, siren or beeps, with volume), a **desktop notification**
    and/or a pop-up. Each warning alerts once, and again when it's upgraded; lightning at most every
    30 minutes.
* **Storm tools**:
  * **Automatic storm flags** (Tools): ROT for rotation, TDS? for a low-CC debris signature beside
    strong rotation, HAIL for hail cores – each explains why when you hover it.
  * **Follow a storm**: right-click → **Follow this storm** keeps it centred as the loop plays (it
    tracks the strongest echo and learns the storm's motion).
  * **Rotation history**: azimuthal shear and rotational velocity of one storm through the loaded
    frames, as a chart and a table you can copy as CSV.
  * **Radar & dual-pol guide** and **Learn mode** (Help): the Inspector explains in plain words what
    the values under the mouse mean.
* Small captions in each panel's corner say which data layers are on and how old they are.
* New dependency: `h5py` (reads the GLM files). The installers include it. `radarforge --check` tests the
  optional parts (lightning files, MRMS decoding, alert sounds, MP4 export, soundings).

## 1.8.0 – 2026-10-02

* **Installers**: a Windows installer (`RadarForge-Setup-1.8.0.exe` – no Python, no admin rights) and a
  Linux **AppImage**, built automatically for every release. The source zip and its install scripts still work.
* **Export** (File → Export):
  * **Loop as GIF or MP4** (Ctrl+E): pick the frames, speed, pause on the last frame and size; every
    panel and overlay is recorded as shown.
  * **Save image with legend and details** (Ctrl+Shift+S): colour bars plus a title bar (radar, UTC and
    local time) and a details bar (products, storm motion, warnings).
  * **Briefing view** (Ctrl+B): the map with warnings in view, storm reports, the SPC outlook, storm
    motion and storm-track arrivals beside it. It follows the frame shown; save or copy it.
* **Menus reorganised**: File (data in, pictures out), View, Radar (with favourites), **Layers**
  (everything drawn on the map, grouped: warnings & reports, chasers, SPC, Level III, map), Tools,
  **Location**, Panels, Help.
* The main window's code is split into topic files (menus, layers, storm tools, location, export).
* Fixed: a saved picture could show the map from just before the last change.

## 1.7.0 – 2026-10-01

* **Storm track tool** (**T**, or **Track** on the toolbar):
  * Click a storm, then drag the yellow arrowhead to where it's going. Tick marks show the clock
    times along the way.
  * The status bar lists the towns it reaches and when, and your arrival time if you've set your
    location.
  * Right-click for **Use for SRV storm motion**, a 30–120 minute track, reset or clear.
* **Measure** lines now stay on the map until the next measurement or **Esc**.
* **Storm chasers** (Map → Storm chasers): live Spotter Network positions, updated every minute.
  * Arrows show which way each chaser is driving; the colour shows how fresh the position is.
  * Show everyone or only active reporters, with or without names. Hover for details.
* **SPC day 1 outlook and mesoscale discussions** (Map menu): risk areas with labels.
  * Hover inside an outlook area for its category and the tornado, wind and hail chances there.
  * Right-click a discussion to read its full text.
* **Storm reports**:
  * Choose 1–24 hours, and which types to show (tornado, hail, wind, flood, other), from the Map
    menu or the Reports tab.
  * Spotter Network reports are added to the NWS ones.
  * Live reports fade with age. New letters: T, FC (funnel), WC (wall cloud), H, W, G, F.
* **My location**: right-click the map → **Set my location here**, and **Ctrl+L** goes back to it.
  When a new tornado, severe thunderstorm or flash flood warning covers it, RadarForge pops it up
  and flashes the taskbar. You're alerted once per warning, and again if it's upgraded.
* **Favourite radars**: **Ctrl+D**, **Radar → Favourite radars**, and ☆ in the radar list.
* **Copy image** (**Ctrl+Shift+C**) puts the map on the clipboard.
* Hovering a warning or watch shows its text only on its **outline**, not anywhere inside it, so it
  no longer covers the storm you're looking at. SPC outlines work the same way.

## 1.6.0 – 2026-10-01

* **Warning lines** (Settings → Warnings): every warning type and threat level has its own line –
  colour, width and style (solid, black centre line or double). Codes: TOR, TORR (reported),
  TORP (PDS), TORE (emergency); SVR, SVRC (considerable), SVRD (destructive); FFW, FFWC, FFWE;
  SMW, SQW, EWW, DSW, SPS and the watches (TOA, SVA). The level comes from each warning's NWS
  impact tags (live and archive).
* Defaults use the NWS colours with the threat levels told apart by line style; the **Classic
  colours** preset gives green flash flood, yellow severe and magenta reported / PDS / emergency
  tornado.
* Double-clicking a warning in the Warnings panel switches to the radar nearest it before zooming
  in (can be turned off in Settings → Warnings).
* The Warnings list and hover text show the threat level and its code.

## 1.5.0 – 2026-10-01

* Warning outlines use the **National Weather Service hazard colours** by default (flash flood
  warnings are now dark red, special marine orange, extreme wind dark orange).
* **Settings → Warnings**: choose your own colour for each warning and watch type, or reset to the
  NWS colours.
* Hovering the map only shows warnings and watches that are switched on. Watches no longer pop up
  their text when they're hidden.
* The Warnings panel's buttons (Tornado, Severe, Flood, Other, Watches) now control the map as
  well as the list, and are remembered. Watches is the same switch as Map → Watches.

## 1.4.0 – 2026-09-30

* **Windows 10 / 11 support**: `install.bat`, `run.bat` and `uninstall.bat`, Start Menu and desktop
  shortcuts, and settings / downloads in the usual Windows folders (`%APPDATA%`, `%LOCALAPPDATA%`).
* The download has a **`Windows`** and a **`Linux`** folder with that system's install, run and
  uninstall scripts and a short `HOW TO INSTALL.txt`. Starting a script from inside the ZIP (without
  extracting it) now explains what to do instead of failing.
* Text on the map uses the system font on every platform.
* Repository tidied for GitHub: clear install instructions, changelog, licence, and automatic tests on
  Windows and Linux.

## 1.3.3

* The radar map and the 3-D view now draw in their own OpenGL windows instead of through Qt's widget
  compositor. Fixes a black map, a frozen window, or a mirrored copy of the window after resizing
  with some NVIDIA drivers.
* The map redraws correctly when the window gets smaller; Esc cancels a panel drag.

## 1.3.2

* Removed a Qt message hook that could freeze the window with some drivers.
* Everything the program prints goes to a log file; if the window stops responding for 10 s the log
  also records what every thread was doing.
* `--safe-graphics` option and a *Reuse the drawn map* setting for driver trouble.
* The 3-D view's OpenGL context is only created when the 3-D panel is first opened.

## 1.3.1

* OpenGL is set up before the application starts, which NVIDIA's X11 driver needs (fixed a black map).
* If the driver reports that it can't show the picture, RadarForge restarts itself with the next
  OpenGL setup (platform × context type) and remembers the one that works.

## 1.3.0

* **Panels snap into place**: drag a tab and big drop zones show where it will go (split a panel, add
  as a tab, dock beside the map or along a window edge, or float it). Layout is saved.
* **Themes**: six built-in themes, theme files (`.rftheme`) to import / export / drag onto the
  window, and an editor for your own.
* **Tidier interface**: grouped toolbar with drawn icons, a timeline bar for frames, reorganised menus,
  side-panel sections, and a Settings window with categories.
* **Faster**: moving the mouse no longer redraws the whole map; map labels and overlays are drawn once
  per layout instead of once per panel; Level III decoding moved to background processes.

## 1.2.0

* **Side panel** (F9): products and tilts, warning manager, storm-cell table, cursor inspector,
  placefile manager and map layers.
* Panels can be moved, stacked, resized and floated.
* Automatic OpenGL detection (no more `--x11` needed on Wayland + NVIDIA).

## 1.1.0

* Much smoother while downloading (radar files are decoded in separate processes).
* Clean, readable velocity: a noise filter and fold-aware smoothing.
* Cross-section line disappears when the cross section is closed; range rings clarified.
* Placefiles can be drawn above or below the radar data.
* 3-D view of a box you drag around a storm; drag-and-drop colour tables; radar sites on the map.

## 1.0.0

* First release: live and archive NEXRAD Level II / III, 1–6 linked panels, derived products,
  GRLevelX placefiles and colour tables, NWS warnings, cross sections and a 3-D view.

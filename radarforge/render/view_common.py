"""What the map view and its parts (glview.py, map_tools.py, map_chrome.py, map_hover.py) share."""

ND = -60000.0
RFV = 60000.0

# default map colours (a theme can override them, see themes.py)
DEFAULT_COLORS = {
    "map_bg": (8, 8, 12), "map_gap": (31, 31, 36), "panel_border": (70, 70, 80),
    "active_border": (90, 140, 220), "halo": (0, 0, 0, 220),
    "city_text": (225, 225, 225), "city_dot": (230, 230, 230),
    "site_text": (205, 230, 210), "site_88d": (40, 150, 90), "site_tdwr": (150, 110, 200),
    "site_current": (255, 215, 0), "rings": (200, 200, 215, 150),
    "label_bg": (0, 0, 0, 185), "label_text": (240, 240, 245), "cursor": (255, 255, 255, 230),
}
LEGEND_H = 32
HOVER_DELAY_MS = 400             # how long the mouse rests on something before its hover box shows
HOVER_MAX_W = 360                # widest the hover box gets (px) before its text wraps

LAYOUTS = {
    1: [(0, 0, 1, 1)],
    2: [(0, 0, .5, 1), (.5, 0, .5, 1)],
    3: [(0, 0, 1 / 3, 1), (1 / 3, 0, 1 / 3, 1), (2 / 3, 0, 1 / 3, 1)],
    4: [(0, 0, .5, .5), (.5, 0, .5, .5), (0, .5, .5, .5), (.5, .5, .5, .5)],
    5: [(0, 0, 1 / 3, .5), (1 / 3, 0, 1 / 3, .5), (2 / 3, 0, 1 / 3, .5), (0, .5, .5, .5), (.5, .5, .5, .5)],
    6: [(0, 0, 1 / 3, .5), (1 / 3, 0, 1 / 3, .5), (2 / 3, 0, 1 / 3, .5),
        (0, .5, 1 / 3, .5), (1 / 3, .5, 1 / 3, .5), (2 / 3, .5, 1 / 3, .5)],
}

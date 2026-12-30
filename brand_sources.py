"""What a brand checkout's sources say: the mark in src/mark.svg with its colours, and the colours and
themes in src/palette.toml. Each is held to what the scripts here can write."""

import re
import tomllib
import xml.etree.ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG)

MARK = "src/mark.svg"
PALETTE = "src/palette.toml"

HEX_COLOUR = re.compile(r"#[0-9a-fA-F]{6}")
LOWERCASE_NAME = re.compile(r"[a-z]+")

# The colours the palette may name besides the mark's.
PLATFORM_COLOURS = ("white", "black", "text", "yellow", "orange", "red", "grey")
# The colours a theme may name: those that are the same in light and dark mode.
FIXED_COLOURS = ("blue", "cyan", "ink", "white", "black")
# What a theme colours, for each appearance it has; the parts that may be left to the platform.
THEME_PARTS = ("background", "sidebar", "text", "accent", "on_accent")
SURFACES = ("background", "sidebar", "text")
APPEARANCES = ("light", "dark")


def mark(brand):
    root = ET.parse(brand / MARK).getroot()
    if root.get("viewBox") != "0 0 64 64":
        raise SystemExit(f"{MARK}: the viewBox must be 0 0 64 64")
    return root


def tile(root):
    found = root.find(f"{{{SVG}}}rect[@id='tile']")
    if found is None:
        raise SystemExit(f"{MARK}: no <rect id=\"tile\">")
    return found


def hex_colour(value, where):
    if value is None or HEX_COLOUR.fullmatch(value) is None:
        raise SystemExit(f"{MARK}: {where} must be a #rrggbb colour, not {value!r}")
    return value


def mark_colours(root):
    """The mark's colours: its edge gradient runs from cyan to blue, on an ink tile."""
    gradient = root.find(f".//{{{SVG}}}linearGradient[@id='edge']")
    if gradient is None:
        raise SystemExit(f"{MARK}: no <linearGradient id=\"edge\">")
    stops = gradient.findall(f"{{{SVG}}}stop")
    if len(stops) != 2:
        raise SystemExit(f"{MARK}: the edge gradient must have exactly two stops, not {len(stops)}")
    cyan, blue = (hex_colour(stop.get("stop-color"), "each edge stop's stop-color") for stop in stops)
    ink = hex_colour(tile(root).get("fill"), "the tile's fill")
    return {"blue": blue, "cyan": cyan, "ink": ink}


def exactly(value, keys, where):
    if not isinstance(value, dict) or set(value) != set(keys):
        found = ", ".join(value) if isinstance(value, dict) else repr(value)
        raise SystemExit(f"{PALETTE}: {where} must have exactly {', '.join(keys)}, not {found}")
    return value


def named(value, allowed, where):
    if value not in allowed:
        raise SystemExit(f"{PALETTE}: {where} must be one of {', '.join(allowed)}, not {value!r}")
    return value


def entries(value, where):
    """A table of named entries: motivations or states, each named in lowercase letters."""
    if not isinstance(value, dict) or not value:
        raise SystemExit(f"{PALETTE}: {where} must be a table with at least one entry")
    for key in value:
        if LOWERCASE_NAME.fullmatch(key) is None:
            raise SystemExit(f"{PALETTE}: {where} names {key!r}, which must be lowercase letters")
    return value


def themes(found):
    """The themes: each titled, with a light scheme, a dark one or both, each colouring every part
    with a fixed colour, its own #rrggbb, or, for a surface left to the platform in every
    appearance, platform; and naming a source, where its values come from, only when it writes
    values of its own."""
    for name, theme in entries(found, "[themes]").items():
        where = f"[themes.{name}]"
        appearances = [appearance for appearance in APPEARANCES if appearance in theme]
        if not appearances or set(theme) - {"title", "source", *APPEARANCES} or not isinstance(theme.get("title"), str):
            raise SystemExit(f"{PALETTE}: {where} must have a title, a light or dark scheme or both, and a source only")
        writes_values = False
        for appearance in appearances:
            for part, colour in exactly(theme[appearance], THEME_PARTS, f"{where}.{appearance}").items():
                if isinstance(colour, str) and HEX_COLOUR.fullmatch(colour):
                    writes_values = True
                else:
                    allowed = ("platform", *FIXED_COLOURS) if part in SURFACES else FIXED_COLOURS
                    named(colour, allowed, f"{where}.{appearance} {part}")
        for part in SURFACES:
            if len({theme[appearance][part] == "platform" for appearance in appearances}) > 1:
                raise SystemExit(f"{PALETTE}: {where} leaves {part} to the platform in every appearance or in none")
        if "source" in theme and not writes_values:
            raise SystemExit(f"{PALETTE}: {where} names a source but writes no #rrggbb colours of its own")
    return found


def palette(brand, of_mark):
    """src/palette.toml, every colour in it the mark's or one of PLATFORM_COLOURS."""
    with (brand / PALETTE).open("rb") as file:
        found = tomllib.load(file)
    exactly(found, ("motivations", "status", "themes"), "the palette")
    every = [*of_mark, *PLATFORM_COLOURS]
    themes(found["themes"])
    for motivation, colours in entries(found["motivations"], "[motivations]").items():
        for surface, colour in exactly(colours, ("app", "picture"), f"[motivations.{motivation}]").items():
            named(colour, every, f"[motivations.{motivation}] {surface}")
    for state, colour in entries(found["status"], "[status]").items():
        named(colour, every, f"[status] {state}")
    return found

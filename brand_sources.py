"""What a brand checkout's sources say: the mark in src/mark.svg with its two colours, and the apps'
colours and themes in src/palette.toml. Each is held to what the scripts here can write."""

import re
import tomllib
import xml.etree.ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG)

MARK = "src/mark.svg"
PALETTE = "src/palette.toml"

HEX_COLOUR = re.compile(r"#[0-9a-fA-F]{6}")
LOWERCASE_NAME = re.compile(r"[a-z]+")

# The mark's colours: its tile's, and the one it draws every line in.
MARK_COLOURS = ("tile", "line")
# White and black, which are the same in light and dark mode, as SVG states them.
SVG_COLOURS = {"white": "#ffffff", "black": "#000000"}
# The colours the palette may name besides its own.
PLATFORM_COLOURS = (*SVG_COLOURS, "text", "yellow", "orange", "red", "grey")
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


def drawn(root):
    """The paths that draw the mark's lines on its tile."""
    found = [element for element in root if element.tag != f"{{{SVG}}}title" and element.get("id") != "tile"]
    for element in found:
        if element.tag != f"{{{SVG}}}path":
            raise SystemExit(f"{MARK}: the mark draws with <path> only, not <{element.tag.removeprefix(f'{{{SVG}}}')}>")
    if not found:
        raise SystemExit(f"{MARK}: the mark draws nothing on its tile")
    return found


def hex_colour(value, where):
    if not isinstance(value, str) or HEX_COLOUR.fullmatch(value) is None:
        raise SystemExit(f"{where} must be a #rrggbb colour, not {value!r}")
    return value


def mark_colours(root):
    """MARK_COLOURS, each with its #rrggbb. The mark's lines differ in opacity, never in colour."""
    of_tile = hex_colour(tile(root).get("fill"), f"{MARK}: the tile's fill")
    lines = {hex_colour(path.get("stroke"), f"{MARK}: each <path>'s stroke") for path in drawn(root)}
    if len(lines) != 1:
        raise SystemExit(f"{MARK}: every <path> must have the same stroke, not {' and '.join(sorted(lines))}")
    return dict(zip(MARK_COLOURS, (of_tile, *lines), strict=True))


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


def own_colours(found):
    """The palette's own colours: each with a name no other colour has, and its #rrggbb."""
    for name, value in entries(found, "[colours]").items():
        if name in (*MARK_COLOURS, *PLATFORM_COLOURS):
            raise SystemExit(f"{PALETTE}: [colours] names {name!r}, which is the mark's or the platform's")
        hex_colour(value, f"{PALETTE}: [colours] {name}")
    return found


def wordmark(found):
    """The wordmark's gradient in each appearance, from its first letter to its last: each end one of
    the mark's colours or its own #rrggbb."""
    for appearance, ends in exactly(found, APPEARANCES, "[wordmark]").items():
        for end, colour in exactly(ends, ("start", "end"), f"[wordmark] {appearance}").items():
            if colour not in MARK_COLOURS:
                hex_colour(colour, f"{PALETTE}: [wordmark] {appearance} {end}, when not {' or '.join(MARK_COLOURS)},")
    return found


def themes(found, fixed):
    """The themes: each titled, with a light scheme, a dark one or both, each colouring every part
    with a fixed colour, the same in light and dark mode, its own #rrggbb, or, for a surface left to
    the platform in every appearance, platform; and naming a source, where its values come from, only when it writes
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
                    allowed = ("platform", *fixed) if part in SURFACES else fixed
                    named(colour, allowed, f"{where}.{appearance} {part}")
        for part in SURFACES:
            if len({theme[appearance][part] == "platform" for appearance in appearances}) > 1:
                raise SystemExit(f"{PALETTE}: {where} leaves {part} to the platform in every appearance or in none")
        if "source" in theme and not writes_values:
            raise SystemExit(f"{PALETTE}: {where} names a source but writes no #rrggbb colours of its own")
    return found


def palette(brand):
    """src/palette.toml, every colour it names one of its own or of PLATFORM_COLOURS."""
    with (brand / PALETTE).open("rb") as file:
        found = tomllib.load(file)
    exactly(found, ("colours", "wordmark", "motivations", "status", "themes"), "the palette")
    own = own_colours(found["colours"])
    wordmark(found["wordmark"])
    every = (*own, *PLATFORM_COLOURS)
    themes(found["themes"], (*own, *SVG_COLOURS))
    for motivation, colours in entries(found["motivations"], "[motivations]").items():
        for surface, colour in exactly(colours, ("app", "picture"), f"[motivations.{motivation}]").items():
            named(colour, every, f"[motivations.{motivation}] {surface}")
    for state, colour in entries(found["status"], "[status]").items():
        named(colour, every, f"[status] {state}")
    return found

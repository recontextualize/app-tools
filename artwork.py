"""Writes every picture made from a brand checkout's src/: the app icons, the mark alone for a menu bar,
and each app's installer background.

    python3 artwork.py <brand checkout>

Run by generate.sh inside its pinned container, which supplies rsvg-convert, and fontconfig seeing
the checkout's fonts/ and nothing else. It owns app-icon/, menu-bar/ and installer-background/ whole:
each is emptied and written again, so an output nobody writes any more disappears with them.
"""

import pathlib
import re
import shutil
import string
import struct
import subprocess
import sys
import tempfile
import tomllib
import xml.etree.ElementTree as ET
import zlib
from xml.sax.saxutils import escape

from brand_sources import HEX_COLOUR, LOWERCASE_NAME, MARK, SVG, mark, mark_colours, palette

INSTALLER = "src/installer-background.svg"
APPS = "src/apps.toml"

PATH_TOKEN = re.compile(r"[A-Za-z]|-?(?:\d+\.?\d*|\.\d+)")

# What each element of the mark's drawing may say: a line drawn with round ends and corners, so
# that it reaches half its width past its points and no further, or a filled circle.
LINE_ATTRIBUTES = {"d", "fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin"}
CIRCLE_ATTRIBUTES = {"cx", "cy", "r", "fill"}

APP_ICON_SIZE = 1024
# Apple's macOS icon grid: the tile is 824 of the 1024 canvas, centred.
APP_TILE_SIZE = 824
APP_ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)
# Each ICNS slot and the pixel size of its image, in the encoding Apple's iconutil gives it: ARGB
# (icns_argb) for 16 and 32 px at 1x, and a PNG for every other. macOS can draw a PNG of either of those
# two, in icp4 or icp5, as noise.
ICNS_ARGB_SLOTS = (("ic04", 16), ("ic05", 32))
ICNS_PNG_SLOTS = (
    ("ic11", 32), ("ic12", 64), ("ic07", 128), ("ic13", 256), ("ic08", 256),
    ("ic14", 512), ("ic09", 512), ("ic10", 1024),
)
# The colour types cairo writes a PNG in, RGB and RGBA, and each one's bytes to the pixel.
PNG_PIXEL_BYTES = {2: 3, 6: 4}

# White and black as SVG states them: with the mark's colours, those the installer background names.
SVG_COLOURS = {"white": "#ffffff", "black": "#000000"}
# Each weight a text may ask for, and the name a font gives its instance of that weight.
WEIGHT_STYLES = {
    "100": "Thin", "200": "ExtraLight", "300": "Light", "400": "Regular", "500": "Medium",
    "600": "SemiBold", "700": "Bold", "800": "ExtraBold", "900": "Black",
}
# The installer background's scales: 1x, at 72 pixels to the inch, and 2x, at 144, for a Retina screen.
INSTALLER_SCALES = (1, 2)


def number(value, where):
    try:
        return float(value)
    except (TypeError, ValueError):
        raise SystemExit(f"{MARK}: {where} must be a number, not {value!r}") from None


def strokes(d):
    """A line's d as its strokes, each the points it runs through. It may use M, L, H and V."""
    tokens = PATH_TOKEN.findall(d)
    if "".join(tokens) != re.sub(r"[\s,]+", "", d):
        raise SystemExit(f"{MARK}: a <path> d of {d!r} has something other than commands and numbers")
    found, command, point = [], None, None
    tokens.reverse()

    def coordinate():
        if not tokens or tokens[-1].isalpha():
            raise SystemExit(f"{MARK}: a <path> d of {d!r} ends its {command} early")
        return float(tokens.pop())

    while tokens:
        if tokens[-1].isalpha():
            command = tokens.pop()
            if command not in "MLHV":
                raise SystemExit(f"{MARK}: a <path> d may use M, L, H and V only, not {command}")
        elif command is None:
            raise SystemExit(f"{MARK}: a <path> d of {d!r} starts with a number")
        if command == "M":
            point = (coordinate(), coordinate())
            found.append([point])
            command = "L"
            continue
        if point is None:
            raise SystemExit(f"{MARK}: a <path> d of {d!r} draws before its first M")
        if command == "L":
            point = (coordinate(), coordinate())
        elif command == "H":
            point = (coordinate(), point[1])
        else:
            point = (point[0], coordinate())
        found[-1].append(point)
    return found


def drawn(root):
    """The elements that draw what is on the mark's tile."""
    return [element for element in root
            if element.tag not in (f"{{{SVG}}}title", f"{{{SVG}}}defs") and element.get("id") != "tile"]


def drawing(root):
    """What the mark draws on its tile: its lines, each with the strokes it runs through and its
    width, and its circles, each with its centre and radius."""
    lines, circles = [], []
    for element in drawn(root):
        kind = element.tag.removeprefix(f"{{{SVG}}}")
        if kind == "path":
            if set(element.attrib) != LINE_ATTRIBUTES or element.get("fill") != "none" \
                    or element.get("stroke-linecap") != "round" or element.get("stroke-linejoin") != "round":
                raise SystemExit(
                    f"{MARK}: each <path> has {', '.join(sorted(LINE_ATTRIBUTES))} only,"
                    " with fill none and round ends and corners")
            lines.append((strokes(element.get("d")), number(element.get("stroke-width"), "a <path> stroke-width")))
        elif kind == "circle":
            if set(element.attrib) != CIRCLE_ATTRIBUTES or element.get("fill") == "none":
                raise SystemExit(f"{MARK}: each <circle> has {', '.join(sorted(CIRCLE_ATTRIBUTES))} only, and a fill")
            circles.append(tuple(number(element.get(name), f"a <circle> {name}") for name in ("cx", "cy", "r")))
        else:
            raise SystemExit(f"{MARK}: the mark draws with <path> and <circle> only, not <{kind}>")
    if not lines and not circles:
        raise SystemExit(f"{MARK}: the mark draws nothing on its tile")
    return lines, circles


def bounds(lines, circles):
    """The square, centred on the drawing, that its widest side just fits."""
    edges = [
        (x - width / 2, y - width / 2, x + width / 2, y + width / 2)
        for line, width in lines for stroke in line for x, y in stroke
    ] + [(x - r, y - r, x + r, y + r) for x, y, r in circles]
    left, top = min(edge[0] for edge in edges), min(edge[1] for edge in edges)
    right, bottom = max(edge[2] for edge in edges), max(edge[3] for edge in edges)
    side = max(right - left, bottom - top)
    return (left + right - side) / 2, (top + bottom - side) / 2, side


def mark_alone(root):
    """What the mark draws on its tile, in black, without the tile, on a square that just fits it: for a
    menu bar, or anything else that gives a picture its own colour."""
    left, top, side = bounds(*drawing(root))
    canvas = ET.Element(f"{{{SVG}}}svg", {
        "viewBox": f"{left:g} {top:g} {side:g} {side:g}", "width": f"{side:g}", "height": f"{side:g}",
    })
    canvas.extend(child for child in root if child.tag == f"{{{SVG}}}title")
    for element in drawn(root):
        inked = "stroke" if element.get("fill") == "none" else "fill"
        ET.SubElement(canvas, element.tag, {**element.attrib, inked: SVG_COLOURS["black"]})
    return canvas


def write_svg(root, path):
    path.write_bytes(ET.tostring(root, encoding="utf-8", xml_declaration=False) + b"\n")


def app_icon(root):
    """The mark at the size and inset of a desktop application icon."""
    scale = APP_TILE_SIZE / 64
    inset = (APP_ICON_SIZE - APP_TILE_SIZE) / 2
    canvas = ET.Element(f"{{{SVG}}}svg", {
        "viewBox": f"0 0 {APP_ICON_SIZE} {APP_ICON_SIZE}",
        "width": str(APP_ICON_SIZE),
        "height": str(APP_ICON_SIZE),
    })
    canvas.extend(child for child in root if child.tag == f"{{{SVG}}}title")
    group = ET.SubElement(canvas, f"{{{SVG}}}g", {"transform": f"translate({inset:g} {inset:g}) scale({scale:g})"})
    group.extend(child for child in root if child.tag != f"{{{SVG}}}title")
    return canvas


def apps(brand):
    """src/apps.toml: each desktop app, keyed in lowercase letters, by the name it gives itself."""
    with (brand / APPS).open("rb") as file:
        found = tomllib.load(file)
    if not found:
        raise SystemExit(f"{APPS}: names no app")
    for key, app in found.items():
        if LOWERCASE_NAME.fullmatch(key) is None or not isinstance(app, dict) or set(app) != {"name"} \
                or not isinstance(app["name"], str) or not app["name"]:
            raise SystemExit(f"{APPS}: [{key}] must be keyed in lowercase letters and have a name and nothing else")
    return {key: app["name"] for key, app in found.items()}


def font_styles(brand):
    """Each family and style fontconfig offers rsvg-convert, which must be fonts/'s every font and
    nothing else, so that no other font draws a text in place of one fonts/ lacks."""
    listed = [
        line.split("\t") for line in subprocess.run(
            ["fc-list", "--format", "%{file}\t%{family[0]}\t%{style[0]}\n"],
            check=True, capture_output=True, text=True).stdout.splitlines()
    ]
    offered = sorted({file for file, _, _ in listed})
    shipped = sorted(str(path) for path in (brand / "fonts").glob("*.ttf"))
    if offered != shipped:
        raise SystemExit(f"fontconfig offers {', '.join(offered)}, where it must offer fonts/'s {', '.join(shipped)}")
    return {(family, style) for _, family, style in listed}


def installer_background(brand, of_mark, name, styles):
    """src/installer-background.svg for the app of this name, and its size: every colour named, and
    every text in a family and at a weight one of fonts/ has."""
    template = (brand / INSTALLER).read_text()
    colours = {**of_mark, **SVG_COLOURS}
    named = "$" + ", $".join(colours)
    if HEX_COLOUR.search(template):
        raise SystemExit(f"{INSTALLER}: names each colour, as {named}, never writes one as #rrggbb")
    try:
        filled = string.Template(template).substitute(colours, app=escape(name))
    except KeyError as error:
        raise SystemExit(f"{INSTALLER}: ${error.args[0]} is neither $app nor one of {named}") from None
    except ValueError as error:
        raise SystemExit(f"{INSTALLER}: {error}") from None
    root = ET.fromstring(filled)
    width, height = root.get("width", ""), root.get("height", "")
    if not (width.isdigit() and height.isdigit()) or root.get("viewBox") != f"0 0 {width} {height}":
        raise SystemExit(f"{INSTALLER}: the width and height must be whole points, and the viewBox 0 0 width height")
    for text in root.iter(f"{{{SVG}}}text"):
        family, weight = text.get("font-family"), text.get("font-weight")
        if (family, WEIGHT_STYLES.get(weight)) not in styles:
            raise SystemExit(f"{INSTALLER}: {text.text!r} is in {family!r} at weight {weight!r}, which no font in fonts/ has")
    return filled, int(width), int(height)


def unfilter(kind, row, above, pixel):
    """A PNG row, of this many bytes to the pixel, as it was before its filter, given the row above it as it was."""
    if kind == 1:
        for i in range(pixel, len(row)):
            row[i] = (row[i] + row[i - pixel]) & 0xFF
    elif kind == 2:
        row = bytearray((value + up) & 0xFF for value, up in zip(row, above))
    elif kind == 3:
        for i in range(len(row)):
            row[i] = (row[i] + ((row[i - pixel] if i >= pixel else 0) + above[i]) // 2) & 0xFF
    elif kind == 4:
        for i in range(len(row)):
            left, up, up_left = (row[i - pixel] if i >= pixel else 0), above[i], (above[i - pixel] if i >= pixel else 0)
            guess = left + up - up_left
            nearest = min((abs(guess - left), 0, left), (abs(guess - up), 1, up), (abs(guess - up_left), 2, up_left))
            row[i] = (row[i] + nearest[2]) & 0xFF
    elif kind != 0:
        raise SystemExit(f"rsvg-convert wrote a PNG row with filter {kind}, which PNG does not have")
    return row


def decode_png(png):
    """The width, height, bytes to the pixel and pixels of a PNG rsvg-convert wrote: cairo writes an
    opaque picture as 8-bit RGB, and one with any transparency as 8-bit RGBA, neither interlaced."""
    if png[:8] != b"\x89PNG\r\n\x1a\n":
        raise SystemExit("rsvg-convert wrote something other than a PNG")
    position, header, compressed = 8, None, bytearray()
    while position < len(png):
        length, kind = struct.unpack_from(">I4s", png, position)
        if kind == b"IHDR":
            header = struct.unpack_from(">IIBBBBB", png, position + 8)
        elif kind == b"IDAT":
            compressed += png[position + 8:position + 8 + length]
        position += 12 + length
    width, height, depth, colour_type, _, _, interlace = header
    if (depth, interlace) != (8, 0) or colour_type not in PNG_PIXEL_BYTES:
        raise SystemExit("rsvg-convert wrote a PNG that is not 8-bit RGB or RGBA, or is interlaced")
    pixel = PNG_PIXEL_BYTES[colour_type]
    raw = zlib.decompress(compressed)
    stride = pixel * width
    pixels, above = bytearray(), bytes(stride)
    for y in range(height):
        start = y * (stride + 1)
        above = unfilter(raw[start], bytearray(raw[start + 1:start + 1 + stride]), above, pixel)
        pixels += above
    return width, height, pixel, bytes(pixels)


def opaque_rgb(png):
    """The width, height and RGB rows of the installer background's PNG, which must be opaque throughout."""
    width, height, pixel, pixels = decode_png(png)
    if pixel != 3:
        raise SystemExit(f"{INSTALLER}: rsvg-convert wrote it with transparency, so it is not opaque throughout")
    return width, height, pixels


def write_tiff(images, path):
    """A TIFF of each of images, (pixels to the inch, width, height, RGB rows), in turn, each in one
    Deflate-compressed strip: the scales of one picture, of which macOS draws the one its screen takes."""
    tiff = bytearray(b"II*\x00\x00\x00\x00\x00")
    link = 4
    for density, width, height, rgb in images:
        strip = zlib.compress(rgb, 9)
        strip_at = len(tiff)
        tiff += strip + b"\x00" * (len(strip) % 2)
        bits_at = len(tiff)
        tiff += struct.pack("<3H", 8, 8, 8)
        resolution_at = len(tiff)
        tiff += struct.pack("<2I", density, 1)
        # Each tag, its type (3 short, 4 long, 5 rational), its count and its value, or where its values are.
        entries = (
            (256, 4, 1, width),
            (257, 4, 1, height),
            (258, 3, 3, bits_at),
            (259, 3, 1, 8),  # Deflate
            (262, 3, 1, 2),  # RGB
            (273, 4, 1, strip_at),
            (277, 3, 1, 3),  # samples to the pixel
            (278, 4, 1, height),  # rows to the strip
            (279, 4, 1, len(strip)),
            (282, 5, 1, resolution_at),
            (283, 5, 1, resolution_at),
            (284, 3, 1, 1),  # each pixel's samples together
            (296, 3, 1, 2),  # resolution in inches
        )
        struct.pack_into("<I", tiff, link, len(tiff))
        tiff += struct.pack("<H", len(entries))
        for tag, kind, count, value in entries:
            tiff += struct.pack("<HHI", tag, kind, count)
            tiff += struct.pack("<HH", value, 0) if kind == 3 and count == 1 else struct.pack("<I", value)
        link = len(tiff)
        tiff += struct.pack("<I", 0)
    path.write_bytes(tiff)


def render(svg_path, width, height, png_path):
    subprocess.run(["rsvg-convert", "-w", str(width), "-h", str(height), "-o", str(png_path), str(svg_path)], check=True)


def write_ico(payloads, path):
    header_size = 6 + 16 * len(payloads)
    offset = header_size
    entries = []
    for size, payload in payloads:
        dimension = 0 if size == 256 else size
        entries.append(struct.pack("<BBBBHHII", dimension, dimension, 0, 0, 1, 32, len(payload), offset))
        offset += len(payload)
    path.write_bytes(struct.pack("<HHH", 0, 1, len(payloads)) + b"".join(entries) + b"".join(p for _, p in payloads))


def run_length(plane):
    """A plane of an ICNS image, run-length encoded: a byte n below 128 before n + 1 bytes as they are,
    and one from 128 before a byte to repeat n - 125 times."""
    encoded, literal, position = bytearray(), bytearray(), 0
    while position < len(plane):
        value = plane[position]
        run = 1
        while run < 130 and plane[position + run:position + run + 1] == bytes((value,)):
            run += 1
        if run >= 3:
            if literal:
                encoded += bytes((len(literal) - 1,)) + literal
                literal.clear()
            encoded += bytes((run + 125, value))
            position += run
        else:
            literal.append(value)
            position += 1
            if len(literal) == 128:
                encoded += b"\x7f" + literal
                literal.clear()
    if literal:
        encoded += bytes((len(literal) - 1,)) + literal
    return bytes(encoded)


def icns_argb(png):
    """An ICNS ARGB image of a PNG with transparency: its alpha, red, green and blue planes in turn,
    each run-length encoded, the colours not multiplied by the alpha."""
    _, _, pixel, pixels = decode_png(png)
    if pixel != 4:
        raise SystemExit(f"{MARK}: rsvg-convert wrote the app icon without transparency, which its margin has")
    return b"ARGB" + b"".join(run_length(pixels[channel::4]) for channel in (3, 0, 1, 2))


def write_icns(slots, path):
    chunks = b"".join(kind.encode("ascii") + struct.pack(">I", 8 + len(payload)) + payload for kind, payload in slots)
    path.write_bytes(b"icns" + struct.pack(">I", 8 + len(chunks)) + chunks)


def main(brand):
    root = mark(brand)
    of_mark = mark_colours(root)
    palette(brand, of_mark)  # Draws nothing here: read so that one no app could take is refused.
    names = apps(brand)
    styles = font_styles(brand)
    app_icons, menu_bar, installer_backgrounds = (brand / name for name in ("app-icon", "menu-bar", "installer-background"))
    for directory in (app_icons, menu_bar, installer_backgrounds):
        shutil.rmtree(directory, ignore_errors=True)
        directory.mkdir()

    write_svg(mark_alone(root), menu_bar / "mark.svg")

    with tempfile.TemporaryDirectory() as scratch:
        scratch = pathlib.Path(scratch)
        rendered = {}

        def png(svg_path, size):
            key = (svg_path, size)
            if key not in rendered:
                out = scratch / f"{svg_path.stem}-{size}.png"
                render(svg_path, size, size, out)
                rendered[key] = out.read_bytes()
            return rendered[key]

        app_svg = app_icons / "app-icon.svg"
        write_svg(app_icon(root), app_svg)
        (app_icons / "icon.png").write_bytes(png(app_svg, APP_ICON_SIZE))
        write_ico([(size, png(app_svg, size)) for size in APP_ICO_SIZES], app_icons / "icon.ico")
        write_icns(
            [(kind, icns_argb(png(app_svg, size))) for kind, size in ICNS_ARGB_SLOTS]
            + [(kind, png(app_svg, size)) for kind, size in ICNS_PNG_SLOTS],
            app_icons / "icon.icns",
        )

        for key, name in names.items():
            filled, width, height = installer_background(brand, of_mark, name, styles)
            background_svg = scratch / f"installer-background-{key}.svg"
            background_svg.write_text(filled)
            images = []
            for scale in INSTALLER_SCALES:
                out = scratch / f"installer-background-{key}@{scale}x.png"
                render(background_svg, scale * width, scale * height, out)
                images.append((72 * scale, *opaque_rgb(out.read_bytes())))
            write_tiff(images, installer_backgrounds / f"{key}.tiff")


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))

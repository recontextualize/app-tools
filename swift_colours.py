"""Writes brand's colours as Swift: Brand.swift, a `public enum Brand` of NSColors for the mark's
colours, the apps' own, the motivations, the states and the themes, with the wordmark's, the states
and a theme's accent as SwiftUI Colors too.

    python3 swift_colours.py <brand checkout> <file to write>

Run by generate.sh. The file's second line is a digest of what it is written from and of what
follows it, so a project that keeps the file can check, without running this, that it is still
what the brand and app-tools it pins would write.
"""

import hashlib
import json
import pathlib
import sys

from brand_sources import APPEARANCES, HEX_COLOUR, MARK, PALETTE, PLATFORM_COLOURS, mark, mark_colours, palette

HERE = pathlib.Path(__file__).resolve().parent

# The palette's own colours, as AppKit states them.
APPKIT_COLOURS = {
    "white": "NSColor.white",
    "black": "NSColor.black",
    "text": "NSColor.labelColor",
    "yellow": "NSColor.systemYellow",
    "orange": "NSColor.systemOrange",
    "red": "NSColor.systemRed",
    "grey": "NSColor.systemGray",
}


def srgb(value):
    red, green, blue = (f"0x{value[i:i + 2].lower()} / 255" for i in (1, 3, 5))
    return f"NSColor(srgbRed: {red}, green: {green}, blue: {blue}, alpha: 1)"


def swift(of_mark, colours):
    def appkit(name):
        return f"Brand.{name}" if name in colours["colours"] else APPKIT_COLOURS[name]

    def wordmark_ends(appearance):
        ends = colours["wordmark"][appearance]
        return ", ".join(f"Color(nsColor: {f'Brand.{ends[end]}' if ends[end] in of_mark else srgb(ends[end])})"
                         for end in ("start", "end"))

    def theme_colour(value):
        return srgb(value) if HEX_COLOUR.fullmatch(value) else appkit(value)

    def theme_part(theme, part):
        """A part's colour, the one its appearances share, or the one the appearance shown asks for."""
        shown = [theme_colour(theme[appearance][part]) for appearance in APPEARANCES if appearance in theme]
        if len(set(shown)) == 1:
            return shown[0]
        light, dark = shown
        return f"NSColor(name: nil) {{ Brand.isDark($0) ? {dark} : {light} }}"

    def paint(theme, part):
        first = next(appearance for appearance in APPEARANCES if appearance in theme)
        return ".platform" if theme[first][part] == "platform" else f".colour({theme_part(theme, part)})"

    def appearances(theme):
        has = tuple(appearance for appearance in APPEARANCES if appearance in theme)
        return {("light", "dark"): ".lightAndDark", ("light",): ".lightOnly", ("dark",): ".darkOnly"}[has]

    def case(name):
        return f"`{name}`" if name == "default" else name

    lines = [
        "import AppKit",
        "import SwiftUI",
        "",
        "/// The apps' colours.",
        "public enum Brand {",
        "  /// The mark's: its tile's, and its lines'.",
    ]
    for name, value in of_mark.items():
        lines.append(f"  public static let {name} = {srgb(value)}")
    lines += [
        "",
        "  /// The wordmark's gradient, from its first letter to its last, on a light background and a dark one.",
        "  public enum Wordmark {",
        *(f"    public static let {appearance} = [{wordmark_ends(appearance)}]" for appearance in APPEARANCES),
        "  }",
        "",
    ]
    for name, value in colours["colours"].items():
        lines.append(f"  public static let {name} = {srgb(value)}")
    lines += [
        "",
        "  /// An annotation's colour in the app, and on a picture, whose own colours are behind it.",
        "  public struct MotivationColor: Sendable {",
        "    public let app: NSColor",
        "    public let picture: NSColor",
        "  }",
        "",
        "  /// What an annotation is for, by its W3C motivation.",
        "  public enum Motivation {",
    ]
    for motivation, surfaces in colours["motivations"].items():
        lines.append(
            f"    public static let {motivation} = MotivationColor("
            f"app: {appkit(surfaces['app'])}, picture: {appkit(surfaces['picture'])})")
    lines += [
        "  }",
        "",
        "  /// What a state is.",
        "  public enum Status {",
    ]
    for state, colour in colours["status"].items():
        lines.append(f"    public static let {state} = {appkit(colour)}")
    lines += [
        "  }",
        "",
        "  /// A colour scheme a window can take: the window's background, the sidebar's, and the text,",
        "  /// each the platform's own or the scheme's; the accent, which is the tint and what succeeds;",
        "  /// and text and glyphs on a fill of the accent. A theme is its name.",
        "  public struct Theme: Equatable, Sendable {",
        "    public let name: ThemeName",
        "    public let title: String",
        "    public let appearances: Appearances",
        "    public let background: Paint",
        "    public let sidebar: Paint",
        "    public let text: Paint",
        "    public let accent: NSColor",
        "    public let onAccent: NSColor",
        "",
        "    public static func == (lhs: Theme, rhs: Theme) -> Bool { lhs.name == rhs.name }",
        "  }",
        "",
        "  /// The appearances a theme is made for: both, or the only one, which its windows take.",
        "  public enum Appearances: Sendable {",
        "    case lightAndDark, lightOnly, darkOnly",
        "  }",
        "",
        "  /// A part of a window a theme colours, or leaves to the platform.",
        "  public enum Paint: Sendable {",
        "    case platform",
        "    case colour(NSColor)",
        "  }",
        "",
        "  /// The themes, in the order they are offered.",
        "  public enum ThemeName: String, CaseIterable, Codable, Sendable {",
        f"    case {', '.join(case(name) for name in colours['themes'])}",
        "",
        "    public var theme: Theme {",
        "      switch self {",
    ]
    for name in colours["themes"]:
        lines.append(f"      case .{name}: Themes.{case(name)}")
    lines += [
        "      }",
        "    }",
        "  }",
        "",
        "  private enum Themes {",
    ]
    for name, theme in colours["themes"].items():
        lines += [
            f"    static let {case(name)} = Theme(",
            f"      name: .{name}, title: {json.dumps(theme['title'])}, appearances: {appearances(theme)},",
            f"      background: {paint(theme, 'background')},",
            f"      sidebar: {paint(theme, 'sidebar')},",
            f"      text: {paint(theme, 'text')},",
            f"      accent: {theme_part(theme, 'accent')},",
            f"      onAccent: {theme_part(theme, 'on_accent')})",
        ]
    lines += [
        "  }",
        "",
        "  private static func isDark(_ appearance: NSAppearance) -> Bool {",
        "    appearance.bestMatch(from: [.aqua, .darkAqua]) == .darkAqua",
        "  }",
        "}",
        "",
        "/// A theme's accent, and what shows on a fill of it, for SwiftUI.",
        "extension Brand.Theme {",
        "  public var accentColor: Color { Color(nsColor: accent) }",
        "  public var onAccentColor: Color { Color(nsColor: onAccent) }",
        "}",
        "",
        "/// The states, for SwiftUI. What succeeds is in a theme's accent.",
        "extension ShapeStyle where Self == Color {",
    ]
    for state in colours["status"]:
        lines.append(f"  public static var {state}: Color {{ Color(nsColor: Brand.Status.{state}) }}")
    lines.append("}")
    return "\n".join(lines) + "\n"


def main(brand, path):
    body = swift(mark_colours(mark(brand)), palette(brand)).encode()
    sources = (brand / MARK, brand / PALETTE, HERE / "brand_sources.py", HERE / "swift_colours.py")
    digest = hashlib.sha256(b"".join(source.read_bytes() for source in sources) + body).hexdigest()
    path.write_bytes(
        f"// Written by app-tools' generate.sh from brand's {MARK} and {PALETTE}: change those, not this.\n"
        f"// sha256 of those two, brand_sources.py, swift_colours.py and all that follows: {digest}\n".encode() + body)


if set(APPKIT_COLOURS) != set(PLATFORM_COLOURS):
    raise SystemExit("swift_colours.py and brand_sources.py differ on the colours a palette may name")
if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]))

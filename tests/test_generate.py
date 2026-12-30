"""What generate.sh's scripts write, and refuse, for a brand made up here.

    python3 -m unittest discover tests
"""

import hashlib
import pathlib
import sys
import tempfile
import unittest

TOOLS = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))

import artwork
import brand_sources
import swift_colours

MARK = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <title>Example</title>
  <rect id="tile" width="64" height="64" rx="15" fill="#111111"/>
  <path d="M10 20H30V40" fill="none" stroke="#cccccc" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M12 30H20" fill="none" stroke="#cccccc" stroke-opacity=".5" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""
PALETTE = """
[colours]
blue = "#0000ff"
ink = "#000011"
[wordmark]
light = {start = "tile", end = "#777777"}
dark = {start = "line", end = "#888888"}
[motivations.linking]
app = "blue"
picture = "yellow"
[status]
error = "red"
[themes.default]
title = "Default"
light = {background = "platform", sidebar = "platform", text = "platform", accent = "blue", on_accent = "white"}
dark = {background = "platform", sidebar = "platform", text = "platform", accent = "#abcdef", on_accent = "ink"}
"""


class Generated(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.brand = pathlib.Path(scratch.name)
        (self.brand / "src").mkdir()
        self.say(MARK, PALETTE)

    def say(self, mark, palette):
        (self.brand / "src/mark.svg").write_text(mark)
        (self.brand / "src/palette.toml").write_text(palette)

    def swift(self):
        written = self.brand / "Brand.swift"
        swift_colours.main(self.brand, written)
        return written.read_bytes()

    def refusal(self, mark=MARK, palette=PALETTE):
        self.say(mark, palette)
        with self.assertRaises(SystemExit) as refused:
            self.swift()
        return str(refused.exception)

    def test_the_colours_are_the_marks_and_the_palettes(self):
        swift = self.swift().decode()
        self.assertIn("static let line = NSColor(srgbRed: 0xcc / 255, green: 0xcc / 255, blue: 0xcc / 255, alpha: 1)", swift)
        self.assertIn("static let blue = NSColor(srgbRed: 0x00 / 255, green: 0x00 / 255, blue: 0xff / 255, alpha: 1)", swift)
        self.assertIn("static let dark = [Color(nsColor: Brand.line), Color(nsColor: NSColor(srgbRed: 0x88 / 255,", swift)
        self.assertIn("static let linking = MotivationColor(app: Brand.blue, picture: NSColor.systemYellow)", swift)
        self.assertIn("NSColor(srgbRed: 0xab / 255, green: 0xcd / 255, blue: 0xef / 255, alpha: 1) : Brand.blue", swift)

    def test_the_digest_covers_the_sources_the_scripts_and_the_file(self):
        first, second, body = self.swift().split(b"\n", 2)
        sources = (self.brand / "src/mark.svg", self.brand / "src/palette.toml",
                   TOOLS / "brand_sources.py", TOOLS / "swift_colours.py")
        digest = hashlib.sha256(b"".join(path.read_bytes() for path in sources) + body).hexdigest()
        self.assertTrue(second.endswith(f": {digest}".encode()))

    def test_a_palette_no_app_could_take_is_refused(self):
        self.assertIn("[status] error must be one of", self.refusal(palette=PALETTE.replace('error = "red"', 'error = "pink"')))
        self.assertIn("leaves text to the platform in every appearance or in none",
                      self.refusal(palette=PALETTE.replace('text = "platform"', 'text = "white"', 1)))
        self.assertIn("which is the mark's or the platform's", self.refusal(palette=PALETTE.replace("ink = ", "tile = ", 1)))
        self.assertIn("[wordmark] dark start, when not tile or line, must be a #rrggbb colour, not 'blue'",
                      self.refusal(palette=PALETTE.replace('start = "line"', 'start = "blue"')))

    def test_a_mark_without_its_colours_is_refused(self):
        self.assertIn('no <rect id="tile">', self.refusal(mark=MARK.replace(' id="tile"', "")))
        self.assertIn("must have the same stroke, not #cccccc and #dddddd", self.refusal(mark=MARK.replace("#cccccc", "#dddddd", 1)))

    def test_the_mark_alone_is_black_as_dim_as_it_was_and_just_fits_its_square(self):
        alone = artwork.mark_alone(brand_sources.mark(self.brand))
        # The longer line reaches from 8 to 32 across and from 18 to 42 down, its width included.
        self.assertEqual(alone.get("viewBox"), "8 18 24 24")
        title, line, dimmed = alone
        self.assertEqual((title.text, line.get("stroke"), dimmed.get("stroke")), ("Example", "#000000", "#000000"))
        self.assertEqual((line.get("stroke-opacity"), dimmed.get("stroke-opacity")), (None, ".5"))

    def test_the_avatar_is_the_mark_with_a_square_tile(self):
        root = brand_sources.mark(self.brand)
        rounded, square = brand_sources.tile(root), brand_sources.tile(artwork.avatar(root))
        self.assertEqual((rounded.get("rx"), square.get("rx"), square.get("fill")), ("15", None, "#111111"))
        self.assertEqual(len(brand_sources.drawn(artwork.avatar(root))), 2)

    def test_a_mark_that_draws_another_way_is_refused(self):
        self.say(MARK.replace("M10 20H30V40", "M10 20C30 20 30 40 30 40"), PALETTE)
        with self.assertRaisesRegex(SystemExit, "may use M, L, H and V only, not C"):
            artwork.mark_alone(brand_sources.mark(self.brand))
        self.assertIn("draws with <path> only, not <circle>", self.refusal(mark=MARK.replace("</svg>", '<circle r="3"/></svg>')))


if __name__ == "__main__":
    unittest.main()

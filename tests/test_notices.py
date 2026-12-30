"""What notices.sh prints for libraries made up here, and what it stops at.

    python3 -m unittest discover tests
"""

import pathlib
import subprocess
import tempfile
import unittest

NOTICES = pathlib.Path(__file__).resolve().parent.parent / "notices.sh"


class Notices(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.libraries = pathlib.Path(scratch.name)

    def file(self, path, text):
        file = self.libraries / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)

    def notices(self, *libraries):
        lines = "\n".join(f"{name}\t{self.libraries / path}" for name, path in libraries)
        return subprocess.run(["sh", str(NOTICES)], input=lines, capture_output=True, text=True)

    def test_every_licence_and_notice_of_each_library_is_printed(self):
        self.file("one/LICENSE.txt", "one's licence")
        self.file("one/wasm/LICENSE_PART", "a part's licence")
        self.file("one/NOTICE", "one's notice")
        self.file("one/license.js", "code")
        self.file("one/node_modules/other/LICENSE", "another library's licence")
        self.file("a folder/COPYING", "two's licence")
        done = self.notices(("One 1.0", "one"), ("Two", "a folder/COPYING"))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual([line.strip("= ") for line in done.stdout.splitlines() if line.startswith("====")],
                         ["One 1.0: LICENSE.txt", "One 1.0: NOTICE", "One 1.0: wasm/LICENSE_PART", "Two: COPYING"])
        for text in ("one's licence", "a part's licence", "one's notice", "two's licence"):
            self.assertIn(text, done.stdout)

    def test_a_library_without_a_licence_file_stops_it(self):
        self.file("one/LICENSE", "one's licence")
        self.file("two/README.md", "MIT")
        done = self.notices(("One", "one"), ("Two", "two"))
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("Two: no licence file in", done.stderr)

    def test_a_missing_folder_or_no_libraries_stops_it(self):
        self.assertIn("One: there is nothing at", self.notices(("One", "gone")).stderr)
        self.assertNotEqual(self.notices(("One", "gone")).returncode, 0)
        self.assertNotEqual(self.notices().returncode, 0)


if __name__ == "__main__":
    unittest.main()

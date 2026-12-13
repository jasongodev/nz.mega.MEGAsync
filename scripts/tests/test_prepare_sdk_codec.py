import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class PrepareCodecTests(unittest.TestCase):
    def test_patch_accepts_both_archive_line_endings(self):
        helper = Path(__file__).resolve().parents[1] / "prepare-sdk-codec.py"
        for ending in (b"\n", b"\r\n"):
            with self.subTest(ending=ending), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                source = root / "source"
                source.mkdir()
                (source / "example.cpp").write_bytes(b"before" + ending)
                sdk = root / "sdk"
                port = sdk / "cmake/vcpkg_overlay_ports/jxrlib"
                port.mkdir(parents=True)
                (port / "portfile.cmake").write_text(
                    "vcpkg_from_github(\nPATCHES\n    change.patch\n)\n"
                )
                (port / "change.patch").write_text(
                    "--- a/example.cpp\n+++ b/example.cpp\n"
                    "@@ -1 +1 @@\n-before\n+after\n"
                )
                (port / "CMakeLists.txt").write_text("project(codec)\n")
                subprocess.run(
                    [sys.executable, str(helper), "jxrlib", str(source), str(sdk)],
                    check=True,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual((source / "example.cpp").read_bytes(), b"after\n")


if __name__ == "__main__":
    unittest.main()

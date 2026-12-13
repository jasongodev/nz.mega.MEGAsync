#!/usr/bin/env python3
"""Use the pinned SDK's codec fixes without invoking vcpkg or downloading sources."""

import re
import shutil
import subprocess
import sys
from pathlib import Path


def prepare(codec, source, sdk):
    port = sdk / "cmake" / "vcpkg_overlay_ports" / codec
    # Source archives mix CRLF and LF; vcpkg normalizes these before patching.
    for path in source.rglob("*"):
        if path.suffix.lower() in {".c", ".cpp", ".h", ".hpp"}:
            contents = path.read_bytes()
            normalized = contents.replace(b"\r\n", b"\n")
            if normalized != contents:
                path.write_bytes(normalized)
    portfile = (port / "portfile.cmake").read_text()
    patch_block = portfile.split("PATCHES\n", 1)[1].split("\n)", 1)[0]
    for line in patch_block.splitlines():
        name = line.split("#", 1)[0].strip()
        if not name:
            continue
        if not re.fullmatch(r"[\w.-]+\.patch", name):
            raise ValueError(f"Unexpected patch name: {name}")
        subprocess.run(
            ["patch", "--batch", "--forward", "-p1"],
            input=(port / name).read_text(),
            text=True,
            cwd=source,
            check=True,
        )
    shutil.copyfile(port / "CMakeLists.txt", source / "CMakeLists.txt")
    if codec == "freeimage":
        for header in ("FreeImageConfig-static.h", "FreeImageConfig-dynamic.h"):
            shutil.copyfile(port / header, source / header)
        # Match the SDK's case-sensitive FindFreeImage.cmake on Linux.
        with (source / "CMakeLists.txt").open("a") as cmake:
            cmake.write('\nset_target_properties(FreeImage PROPERTIES OUTPUT_NAME freeimage)\n')


if __name__ == "__main__":
    prepare(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))

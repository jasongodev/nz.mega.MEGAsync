#!/usr/bin/env python3
"""Check real portal bypass and live host notifications in the installed bundle."""

from contextlib import ExitStack
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from gi.repository import Gio, GLib

APP_ID = "nz.mega.MEGAsync"


def register_directory(portal, path):
    with ExitStack() as stack:
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        stack.callback(os.close, fd)
        descriptors = Gio.UnixFDList.new()
        index = descriptors.append(fd)
        # Reuse, persistent, as-needed-by-app and directory: the chooser's flags.
        result, _ = portal.call_with_unix_fd_list_sync(
            "AddFull",
            GLib.Variant("(ahusas)", ([index], 15, APP_ID,
                                     ["read", "write", "grant-permissions"])),
            Gio.DBusCallFlags.NONE, 15000, descriptors, None,
        )
        ids, _ = result.unpack()
        if len(ids) != 1:
            raise RuntimeError(f"Unexpected document-portal result: {ids!r}")
        return ids[0]


def check_notifications(probe, root):
    (root / "nested" / "deeper").mkdir(parents=True)
    metadata = root.stat()
    command = [
        "flatpak", "run", "--user", "--branch=test",
        f"--filesystem={probe.parent}:ro", f"--command={probe}",
        APP_ID, str(root), str(metadata.st_dev), str(metadata.st_ino),
    ]
    for attempt in range(2):
        ready = root / "watcher-ready"
        marker = root / "nested" / "deeper" / "host-change.txt"
        ready.unlink(missing_ok=True)
        marker.unlink(missing_ok=True)
        print(f"Checking {root}, sandbox launch {attempt + 1}", flush=True)
        process = subprocess.Popen(command)
        try:
            deadline = time.monotonic() + 30
            while not ready.exists() and process.poll() is None:
                if time.monotonic() >= deadline:
                    raise TimeoutError("Installed sandbox did not open the selected host folder")
                time.sleep(0.1)
            if not ready.exists():
                raise RuntimeError(f"Path check exited early: {process.wait()}")
            marker.write_text("host change\n")
            result = process.wait(timeout=35)
            if result:
                raise RuntimeError(f"Host notification check failed: {result}")
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()


def main():
    probe = Path(sys.argv[1]).resolve(strict=True) / "direct-path-check"
    media_base = Path(sys.argv[2]).resolve(strict=True)
    if not Path("/dev/fuse").exists():
        raise RuntimeError("Real document-portal check requires /dev/fuse")
    with ExitStack() as stack:
        runtime = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="mega-portal-runtime-")))
        runtime.chmod(0o700)
        os.environ["XDG_RUNTIME_DIR"] = str(runtime)
        home = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix=".mega-path-", dir=Path.home())))
        media = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="mega-path-", dir=media_base)))
        control = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="mega-hidden-", dir="/var/tmp")))
        log = stack.enter_context(Path("direct-path-test.log").open("w"))
        portal_process = subprocess.Popen(
            ["/usr/libexec/xdg-document-portal", "--verbose"],
            stdout=log, stderr=subprocess.STDOUT,
        )
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            portal = Gio.DBusProxy.new_sync(
                bus, Gio.DBusProxyFlags.DO_NOT_AUTO_START, None,
                "org.freedesktop.portal.Documents", "/org/freedesktop/portal/documents",
                "org.freedesktop.portal.Documents", None,
            )
            deadline = time.monotonic() + 20
            while not portal.get_name_owner():
                if portal_process.poll() is not None:
                    raise RuntimeError(f"Document portal exited: {portal_process.returncode}")
                if time.monotonic() >= deadline:
                    raise TimeoutError("Document portal did not become ready")
                while GLib.MainContext.default().iteration(False):
                    pass
                time.sleep(0.1)
            for root in (home, media):
                access = subprocess.check_output(
                    ["flatpak", "info", f"--file-access={root}", APP_ID], text=True,
                ).strip()
                if access != "read-write":
                    raise RuntimeError(f"Expected direct read/write access to {root}: {access}")
                if register_directory(portal, root) != "":
                    raise RuntimeError(f"Native portal would still export {root} through FUSE")
                print(f"Native portal retains the original host URI for {root}", flush=True)
                check_notifications(probe, root)
            control_id = register_directory(portal, control)
            if not control_id:
                raise RuntimeError("Ungrantable control unexpectedly bypassed the document portal")
            portal.call_sync("Delete", GLib.Variant("(s)", (control_id,)),
                             Gio.DBusCallFlags.NONE, 10000, None)
            print("Real portal bypass and live nested host notifications passed for both grants. "
                  "No authenticated MEGA or physical SD-card test was performed.", flush=True)
        finally:
            portal_process.terminate()
            try:
                portal_process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                portal_process.kill()
                portal_process.wait()
            log.flush()
            print(Path("direct-path-test.log").read_text(), flush=True)


if __name__ == "__main__":
    main()

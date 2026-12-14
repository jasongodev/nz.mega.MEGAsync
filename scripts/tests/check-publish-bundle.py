#!/usr/bin/env python3
"""Exercise two local signed publications of a real bundle with a disposable key."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
from unittest.mock import patch

from test_publish_flatpak_repository import SignedHistoryTests, publisher


def main():
    bundle = Path(sys.argv[1]).resolve(strict=True)
    publisher.verify_bundle(bundle)
    checkout = Path(__file__).resolve().parents[2]
    original_directory = Path.cwd()
    SignedHistoryTests.setUpClass()
    fixture = SignedHistoryTests("test_verified_empty_bootstrap_is_valid")
    try:
        fixture.setUp()
        work = Path(fixture.directory.name) / "checkout"
        shutil.copytree(checkout / "docs", work / "docs",
                        ignore=shutil.ignore_patterns("repo"))
        shutil.copytree(checkout / "scripts", work / "scripts",
                        ignore=shutil.ignore_patterns("__pycache__"))
        (work / "docs/signing-key.gpg").write_bytes(fixture.public_key.read_bytes())
        (work / "docs/signing-key.fingerprint").write_text(fixture.fingerprint + "\n")
        for args in (
            ("init", "--quiet", "--initial-branch=master"),
            ("add", "docs", "scripts"),
            ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
             "commit", "--quiet", "-m", "Local publishing test fixture", "-m",
             "Co-authored-by: copilot-swe-agent[bot] "
             "<198982749+Copilot@users.noreply.github.com>"),
        ):
            subprocess.run(["git", "-C", str(work), *args], check=True)
        revision = subprocess.check_output(
            ["git", "-C", str(work), "rev-parse", "HEAD"], text=True).strip()
        secret = fixture.command("gpg", "--batch", "--armor", "--export-secret-keys",
                                 fixture.fingerprint)
        env = fixture.env | {
            "DEFAULT_BRANCH": "master", "GITHUB_EVENT_NAME": "push",
            "GITHUB_REF": "refs/heads/master", "GITHUB_SHA": revision,
            "FLATPAK_GPG_PRIVATE_KEY": secret,
            "GITHUB_OUTPUT": str(work / "outputs"),
        }
        os.chdir(work)
        with patch.object(publisher, "FINGERPRINT", fixture.fingerprint), \
                patch.object(publisher, "SITE_URL", fixture.url), \
                patch.object(publisher, "still_current", return_value=True), \
                patch.object(sys, "argv", [str(__file__), str(bundle)]):
            # SITE_URL includes a /repo suffix in production. Serve the fixture there too.
            served_repo = fixture.source / "repo"
            served_repo.mkdir()
            for path in list(fixture.source.iterdir()):
                if path != served_repo:
                    shutil.move(str(path), served_repo / path.name)
            for iteration in range(2):
                with patch.dict(os.environ, env, clear=True):
                    publisher.main()
                if iteration == 0:
                    shutil.copytree(publisher.SITE / "repo", served_repo, dirs_exist_ok=True)
                    publisher.SITE.rename(work / ".build-sources/first-site")
        print("PASS: real bundle signed/exported/verified from an empty remote, then "
              "republished preserving prior app and AppStream history; no deployment.")
    finally:
        os.chdir(original_directory)
        fixture.doCleanups()
        SignedHistoryTests.tearDownClass()


if __name__ == "__main__":
    main()

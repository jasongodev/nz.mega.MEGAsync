#!/usr/bin/env python3
"""Publish a tested default-branch bundle, retaining the existing signing identity."""

import contextlib
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request

FINGERPRINT = "08C533D53F6070A9CA55E2D04ADEFAB1DC886FC1"
APP_ID = "nz.mega.MEGAsync"
APP_REF = f"app/{APP_ID}/x86_64/test"
SITE_URL = "https://naridal.github.io/nz.mega.MEGAsync"
SITE = Path(".build-sources/pages-site")
SNAPSHOT = Path(".build-sources/published-summary.sha256")


def run(*args, env=None, capture=False, **kwargs):
    return subprocess.run(
        args, check=True, env=env, text=True,
        stdout=subprocess.PIPE if capture else None, **kwargs,
    ).stdout


def check_event(env):
    branch = env.get("DEFAULT_BRANCH", "")
    revision = env.get("GITHUB_SHA", "")
    if (env.get("GITHUB_EVENT_NAME") != "push" or
            env.get("GITHUB_REF") != f"refs/heads/{branch}" or not branch or
            not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", revision)):
        raise RuntimeError("Signed publishing requires an exact default-branch push revision")
    return branch, revision


def primary_secret_fingerprints(listing):
    fingerprints = []
    primary = False
    for line in listing.splitlines():
        fields = line.split(":")
        if fields[0] in ("sec", "ssb"):
            primary = fields[0] == "sec"
        elif fields[0] == "fpr" and primary:
            fingerprints.append(fields[9])
            primary = False
    return fingerprints


def verify_bundle(bundle):
    checksum = bundle.with_name(bundle.name + ".sha256")
    fields = checksum.read_text().split()
    if (len(fields) != 2 or fields[1] != bundle.name or
            not re.fullmatch(r"[0-9a-f]{64}", fields[0])):
        raise RuntimeError("Invalid bundle checksum file")
    with bundle.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != fields[0]:
        raise RuntimeError("Tested bundle checksum mismatch")


def still_current(branch, revision):
    remote = run("git", "ls-remote", "--exit-code", "origin",
                 f"refs/heads/{branch}", capture=True).split()
    return len(remote) == 2 and remote[0] == revision


def output(name, value):
    if path := os.environ.get("GITHUB_OUTPUT"):
        with Path(path).open("a") as stream:
            print(f"{name}={value}", file=stream)


def summary_digest(url):
    digest = hashlib.sha256()
    for name in ("summary", "summary.sig"):
        with urllib.request.urlopen(f"{url}/{name}", timeout=60) as response:
            data = response.read(16 * 1024**2 + 1)
        if not data or len(data) > 16 * 1024**2:
            raise RuntimeError(f"Missing or oversized published {name}")
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)
    return digest.hexdigest()


def require_complete_history(repository, commits):
    seen = set()
    for commit in commits:
        while commit not in seen:
            seen.add(commit)
            parent = subprocess.run(
                ["ostree", f"--repo={repository}", "rev-parse", commit + "^"],
                env=os.environ | {"LC_ALL": "C"}, text=True,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
            if parent.returncode == 0:
                commit = parent.stdout.strip()
                if not re.fullmatch(r"[0-9a-f]{64}", commit):
                    raise RuntimeError("Unexpected ancestor checksum")
            elif parent.stderr.strip() == f"error: Commit {commit} has no parent":
                break
            else:
                parent.check_returncode()


def restore_repository(repository, url, public_key):
    """Require the deployed signed summary, even for the initially empty remote."""
    snapshot = summary_digest(url)
    run("ostree", f"--repo={repository}", "init", "--mode=archive-z2")
    run("ostree", f"--repo={repository}", "remote", "add",
        f"--gpg-import={public_key.resolve()}", "--set=gpg-verify=true",
        "--set=gpg-verify-summary=true", "previous", url)
    run("ostree", f"--repo={repository}", "remote", "summary", "previous")
    listing = run("ostree", f"--repo={repository}", "remote", "refs",
                  "--revision", "previous", capture=True)
    expected = {}
    for line in listing.splitlines():
        fields = line.split()
        hashes = [field for field in fields if re.fullmatch(r"[0-9a-f]{64}", field)]
        if len(fields) != 2 or len(hashes) != 1:
            raise RuntimeError("Unexpected published ref listing")
        name = next(field for field in fields if field != hashes[0])
        if not name.startswith("previous:"):
            raise RuntimeError("Unexpected published ref namespace")
        expected[name.removeprefix("previous:")] = hashes[0]
    run("ostree", f"--repo={repository}", "pull", "--mirror", "--depth=-1",
        "--disable-static-deltas", "previous")
    actual = run("ostree", f"--repo={repository}", "refs", capture=True).splitlines()
    if set(actual) != set(expected):
        raise RuntimeError("Restored refs differ from the verified published summary")
    for name, commit in expected.items():
        if run("ostree", f"--repo={repository}", "rev-parse", name,
               capture=True).strip() != commit:
            raise RuntimeError("Restored commit differs from the verified published summary")
    # OSTree permits a missing parent while pulling; that would silently truncate history.
    require_complete_history(repository, expected.values())
    run("ostree", f"--repo={repository}", "fsck", "--quiet")
    if summary_digest(url) != snapshot:
        raise RuntimeError("Published summary changed during history restoration; retry safely")
    run("ostree", f"--repo={repository}", "remote", "delete", "previous")
    return snapshot


def check_deployment(branch, revision):
    if not still_current(branch, revision):
        raise RuntimeError("Default branch advanced; refusing to deploy a superseded build")
    if summary_digest(f"{SITE_URL}/repo") != SNAPSHOT.read_text().strip():
        raise RuntimeError("Deployed repository changed; refusing to overwrite newer history")


@contextlib.contextmanager
def signing_directory():
    with tempfile.TemporaryDirectory(prefix="megasync-publish-") as directory:
        temporary = Path(directory)
        try:
            yield temporary
        finally:
            keyring = temporary / "gnupg"
            if keyring.exists():
                run("gpgconf", "--homedir", str(keyring), "--kill", "gpg-agent")


def main():
    branch, revision = check_event(os.environ)
    if run("git", "rev-parse", "HEAD", capture=True).strip() != revision:
        raise RuntimeError("Checkout does not match the successful build revision")
    if run("git", "status", "--porcelain", "--untracked-files=no", capture=True).strip():
        raise RuntimeError("Refusing to publish from a modified checkout")
    if len(sys.argv) == 2 and sys.argv[1] == "--check-deployment":
        check_deployment(branch, revision)
        return
    if not still_current(branch, revision):
        print("Skipping superseded default-branch build; no repository changes published.")
        output("prepared", "false")
        return

    secret = os.environ.pop("FLATPAK_GPG_PRIVATE_KEY", "")
    if not secret.strip():
        raise RuntimeError("FLATPAK_GPG_PRIVATE_KEY is missing: store the existing signing key "
                           f"({FINGERPRINT}); do not generate a replacement")
    if Path("docs/signing-key.fingerprint").read_text().strip() != FINGERPRINT:
        raise RuntimeError("Refusing to replace the established signing identity")
    site = SITE
    if site.exists():
        raise RuntimeError("Pages output already exists; refusing to reuse stale repository state")
    shutil.copytree("docs", site, ignore=shutil.ignore_patterns("repo"))
    repository = site / "repo"
    bundle = Path(sys.argv[1]).resolve(strict=True)
    verify_bundle(bundle)

    with signing_directory() as temporary:
        env = os.environ.copy()
        keyring = temporary / "gnupg"
        keyring.mkdir(mode=0o700)
        env["GNUPGHOME"] = str(keyring)
        imported = subprocess.run(
            ["gpg", "--batch", "--quiet", "--import"], input=secret, text=True,
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        del secret
        if imported.returncode:
            raise RuntimeError("Cannot import the existing repository signing key")
        listing = run("gpg", "--batch", "--with-colons", "--list-secret-keys",
                      env=env, capture=True)
        if primary_secret_fingerprints(listing) != [FINGERPRINT]:
            raise RuntimeError("Signing secret must contain only the established private key")
        snapshot = restore_repository(repository, f"{SITE_URL}/repo",
                                      site / "signing-key.gpg")
        SNAPSHOT.write_text(snapshot + "\n")

        env["FLATPAK_USER_DIR"] = str(temporary / "bundle-installation")
        run("flatpak", "install", "--user", "--noninteractive", "--assumeyes",
            "--no-deps", "--no-related", str(bundle), env=env)
        ref = run("flatpak", "info", "--user", "--show-ref", f"{APP_ID}//test",
                  env=env, capture=True).strip()
        if ref != APP_REF:
            raise RuntimeError(f"Unexpected tested bundle ref: {ref}")
        tested_commit = run("flatpak", "info", "--user", "--show-commit", ref,
                            env=env, capture=True).strip()
        installation_repo = Path(env["FLATPAK_USER_DIR"]) / "repo"
        build_tree = temporary / "tested-tree"
        # Deployment rewrites desktop exports and adds .ref; use the original commit tree.
        run("ostree", f"--repo={installation_repo}", "checkout", "--user-mode",
            tested_commit, str(build_tree))
        env["FLATPAK_GPG_KEY"] = FINGERPRINT
        env["FLATPAK_SITE_DIR"] = str(site.resolve())
        existing_refs = run("ostree", f"--repo={repository}", "refs", APP_REF,
                            capture=True).splitlines()
        previous = (run("ostree", f"--repo={repository}", "rev-parse", APP_REF,
                        capture=True).strip() if APP_REF in existing_refs else "")
        run("flatpak", "build-export", "--arch=x86_64", "--no-update-summary",
            f"--gpg-sign={FINGERPRINT}", f"--gpg-homedir={keyring}",
            str(repository), str(build_tree), "test", env=env)
        signed_commit = run("ostree", f"--repo={repository}", "rev-parse",
                            APP_REF, capture=True).strip()
        if previous:
            parent = run("ostree", f"--repo={repository}", "rev-parse",
                         signed_commit + "^", capture=True).strip()
            if parent != previous:
                raise RuntimeError("Published app commit did not retain the previous parent")
        run("ostree", f"--repo={repository}", "pull-local",
            str(installation_repo), tested_commit)
        difference = run("ostree", f"--repo={repository}", "diff",
                         tested_commit, signed_commit, capture=True)
        if difference.strip():
            raise RuntimeError("Signed application tree differs from the tested bundle")
        run("bash", "scripts/update-flatpak-repository.sh", env=env)
        run("ostree", f"--repo={repository}", "fsck", "--quiet")

        # A fresh client must verify the signed summary and app using the published public key.
        env["FLATPAK_USER_DIR"] = str(temporary / "verification-installation")
        run("flatpak", "remote-add", "--user",
            f"--gpg-import={site / 'signing-key.gpg'}", "published",
            repository.resolve().as_uri(), env=env)
        client_repo = Path(env["FLATPAK_USER_DIR"]) / "repo"
        run("ostree", f"--repo={client_repo}", "config", "set",
            'remote "published".gpg-verify-summary', "true")
        run("flatpak", "install", "--user", "--noninteractive", "--assumeyes",
            "--no-deps", "--no-related", "published", APP_REF, env=env)
        installed = run("flatpak", "info", "--user", "--show-commit", APP_REF,
                        env=env, capture=True).strip()
        if installed != signed_commit:
            raise RuntimeError("Verified signed installation does not match the published commit")
        run("flatpak", "update", "--user", "--appstream", "published", env=env)
        run("ostree", f"--repo={client_repo}", "pull", "published", "appstream2/x86_64")

        check_deployment(branch, revision)
        # Pages has a 1 GiB site limit. Keep headroom for its artifact archive.
        files = [path for path in site.rglob("*") if path.is_file()]
        if sum(path.stat().st_size for path in files) >= 950 * 1024**2:
            raise RuntimeError("Pages site approaches 1 GiB; history needs an explicit retention plan")
        output("prepared", "true")
        print(f"Prepared verified signed {APP_REF} from tested source {revision}; "
              "deployment is a separate gated step.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Publishing failed: {error}", file=sys.stderr)
        sys.exit(1)

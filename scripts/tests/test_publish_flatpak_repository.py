import hashlib
import functools
import http.server
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch


spec = importlib.util.spec_from_file_location(
    "publisher", Path(__file__).parents[1] / "publish-flatpak-repository.py",
)
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)

REVISION = "a" * 40
PUSH = {
    "DEFAULT_BRANCH": "master",
    "GITHUB_EVENT_NAME": "push",
    "GITHUB_REF": "refs/heads/master",
    "GITHUB_SHA": REVISION,
}


class PublishTests(unittest.TestCase):
    def test_only_exact_default_branch_push_is_eligible(self):
        self.assertEqual(publisher.check_event(PUSH), ("master", REVISION))
        for override in (
            {"GITHUB_EVENT_NAME": "pull_request"},
            {"GITHUB_EVENT_NAME": "workflow_run"},
            {"GITHUB_EVENT_NAME": "workflow_dispatch"},
            {"GITHUB_REF": "refs/heads/feature"},
            {"GITHUB_SHA": "HEAD"},
            {"DEFAULT_BRANCH": ""},
        ):
            with self.subTest(override=override), self.assertRaises(RuntimeError):
                publisher.check_event(PUSH | override)

    def test_extracts_primary_secret_key_not_subkey(self):
        listing = (
            "sec:-:255:22:PRIMARY:::::::::\n"
            f"fpr:::::::::{publisher.FINGERPRINT}:\n"
            "uid:::::::::Public identity:\n"
            "ssb:-:255:22:SUBKEY:::::::::\n"
            f"fpr:::::::::{'b' * 40}:\n"
        )
        self.assertEqual(publisher.primary_secret_fingerprints(listing),
                         [publisher.FINGERPRINT])
        self.assertEqual(publisher.primary_secret_fingerprints(
            listing + "sec:::::::::\nfpr:::::::::" + "c" * 40 + ":\n"),
            [publisher.FINGERPRINT, "c" * 40])

    def test_bundle_checksum_rejects_modified_or_misnamed_artifact(self):
        with tempfile.TemporaryDirectory() as directory:
            bundle = Path(directory) / "MEGAsync-x86_64-test.flatpak"
            bundle.write_bytes(b"fixture bundle")
            checksum = bundle.with_name(bundle.name + ".sha256")
            digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
            checksum.write_text(f"{digest}  {bundle.name}\n")
            publisher.verify_bundle(bundle)
            bundle.write_bytes(b"changed")
            with self.assertRaisesRegex(RuntimeError, "mismatch"):
                publisher.verify_bundle(bundle)
            checksum.write_text(f"{digest}  another.flatpak\n")
            with self.assertRaisesRegex(RuntimeError, "Invalid"):
                publisher.verify_bundle(bundle)

    def test_stale_build_exits_without_reading_key_or_mutating_repo(self):
        with patch.dict(os.environ, PUSH, clear=True), \
                patch.object(publisher, "run", side_effect=[REVISION + "\n", ""]) as run, \
                patch.object(publisher, "still_current", return_value=False), \
                patch.object(publisher, "output") as output:
            publisher.main()
            self.assertEqual(run.call_count, 2)
            output.assert_called_once_with("prepared", "false")

    def test_missing_key_fails_before_repository_changes(self):
        with patch.dict(os.environ, PUSH, clear=True), \
                patch.object(publisher, "run", side_effect=[REVISION + "\n", ""]) as run, \
                patch.object(publisher, "still_current", return_value=True), \
                self.assertRaisesRegex(RuntimeError, "PRIVATE_KEY is missing"):
            publisher.main()
        self.assertEqual(run.call_count, 2)

    def test_wrong_checkout_or_dirty_state_fails_before_remote_check(self):
        for results in ([("b" * 40) + "\n"], [REVISION + "\n", " M docs/repo/config"]):
            with self.subTest(results=results), \
                    patch.dict(os.environ, PUSH, clear=True), \
                    patch.object(publisher, "run", side_effect=results), \
                    patch.object(publisher, "still_current") as current, \
                    self.assertRaises(RuntimeError):
                publisher.main()
            current.assert_not_called()

    def test_deploy_rejects_new_source_or_changed_repository(self):
        with patch.object(publisher, "still_current", return_value=False), \
                self.assertRaisesRegex(RuntimeError, "superseded"):
            publisher.check_deployment("master", REVISION)
        with tempfile.TemporaryDirectory() as directory:
            snapshot = Path(directory) / "snapshot"
            snapshot.write_text("original\n")
            with patch.object(publisher, "still_current", return_value=True), \
                    patch.object(publisher, "SNAPSHOT", snapshot), \
                    patch.object(publisher, "summary_digest", return_value="changed"), \
                    self.assertRaisesRegex(RuntimeError, "overwrite newer history"):
                publisher.check_deployment("master", REVISION)

    def test_final_stale_deployment_check_fails_the_workflow_step(self):
        with patch.dict(os.environ, PUSH, clear=True), \
                patch.object(publisher.sys, "argv", ["publisher", "--check-deployment"]), \
                patch.object(publisher, "run", side_effect=[REVISION + "\n", ""]), \
                patch.object(publisher, "still_current", return_value=False), \
                self.assertRaisesRegex(RuntimeError, "superseded"):
            publisher.main()


@unittest.skipUnless(all(shutil.which(tool) for tool in ("ostree", "gpg")),
                     "Signed HTTP integration checks require ostree and gpg")
class SignedHistoryTests(unittest.TestCase):
    """Disposable fixture identity only; never use or replace the production key."""

    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="megasync-history-tests-")
        cls.root = Path(cls.temporary.name)
        keyring = cls.root / "gnupg"
        keyring.mkdir(mode=0o700)
        cls.env = os.environ | {"GNUPGHOME": str(keyring)}
        cls.command("gpg", "--batch", "--pinentry-mode", "loopback", "--passphrase", "",
                    "--quick-generate-key", "Disposable publishing test <fixture.invalid>",
                    "ed25519", "sign", "0")
        listing = cls.command("gpg", "--batch", "--with-colons", "--list-secret-keys")
        cls.fingerprint = publisher.primary_secret_fingerprints(listing)[0]
        cls.public_key = cls.root / "public.gpg"
        cls.public_key.write_bytes(subprocess.check_output(
            ["gpg", "--batch", "--export", cls.fingerprint], env=cls.env))

    @classmethod
    def tearDownClass(cls):
        cls.command("gpgconf", "--kill", "gpg-agent")
        cls.temporary.cleanup()

    @classmethod
    def command(cls, *args):
        return subprocess.check_output(args, env=cls.env, text=True,
                                       stderr=subprocess.STDOUT)

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(dir=self.root)
        self.addCleanup(self.directory.cleanup)
        self.source = Path(self.directory.name) / "source"
        self.command("ostree", f"--repo={self.source}", "init", "--mode=archive-z2")
        self.tree = Path(self.directory.name) / "tree"
        self.tree.mkdir()
        self.sign_summary()
        handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                    directory=str(self.source))
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.start()
        self.addCleanup(self.stop_server)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        self.target = Path(self.directory.name) / "restored"

    def stop_server(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()

    def sign_summary(self):
        self.command("ostree", f"--repo={self.source}", "summary", "--update",
                     f"--gpg-sign={self.fingerprint}")

    def commit(self, text):
        (self.tree / "content").write_text(text)
        return self.command(
            "ostree", f"--repo={self.source}", "commit", f"--branch={publisher.APP_REF}",
            f"--tree=dir={self.tree}", f"--gpg-sign={self.fingerprint}",
            "--subject=Fixture commit", "--bind-ref=" + publisher.APP_REF,
        ).strip()

    def restore(self):
        return publisher.restore_repository(self.target, self.url, self.public_key)

    def test_verified_empty_bootstrap_is_valid(self):
        digest = self.restore()
        self.assertEqual(digest, publisher.summary_digest(self.url))
        self.assertEqual(self.command("ostree", f"--repo={self.target}", "refs"), "")

    def test_restores_all_refs_and_ancestor_content(self):
        parent = self.commit("parent-only content")
        child = self.commit("new content")
        self.sign_summary()
        self.restore()
        self.assertEqual(self.command("ostree", f"--repo={self.target}", "rev-parse",
                                      publisher.APP_REF).strip(), child)
        self.assertEqual(self.command("ostree", f"--repo={self.target}", "cat",
                                      parent, "/content"), "parent-only content")

    def test_missing_or_unverified_summary_never_becomes_empty_repository(self):
        for name in ("summary", "summary.sig"):
            with self.subTest(name=name):
                path = self.source / name
                original = path.read_bytes()
                path.unlink()
                with self.assertRaises(OSError):
                    self.restore()
                path.write_bytes(original)
        (self.source / "summary.sig").write_bytes(b"not a signature")
        with self.assertRaises(subprocess.CalledProcessError):
            self.restore()

    def test_missing_published_object_fails_restore(self):
        commit = self.commit("published content")
        self.sign_summary()
        (self.source / "objects" / commit[:2] / (commit[2:] + ".commit")).unlink()
        with self.assertRaises(subprocess.CalledProcessError):
            self.restore()

    def test_missing_ancestor_fails_instead_of_truncating_history(self):
        parent = self.commit("old content")
        self.commit("new content")
        self.sign_summary()
        (self.source / "objects" / parent[:2] / (parent[2:] + ".commit")).unlink()
        with self.assertRaises(subprocess.CalledProcessError):
            self.restore()


if __name__ == "__main__":
    unittest.main()

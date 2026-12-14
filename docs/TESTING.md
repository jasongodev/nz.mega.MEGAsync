# Steam Deck Desktop Mode: first MEGAsync test

This is an unofficial, unsigned experimental build for x86_64.
Use only a disposable local folder and a disposable folder in your MEGA account.
No Steam Deck hardware tests are implied by a successful CI build.

**Permissions have intentionally broadened:** the replacement manifest grants
read/write access to the entire home directory and everything under
`/run/media`, including unsynced files, personal settings and mounted cards.
These are the explicitly requested permissions, not a disposable-folder sandbox.
Keep the actual test sync confined to disposable data.

MEGAsync is by Mega Limited. Before using this build, read and agree to the
[MEGA Limited Code Licence](https://github.com/meganz/MEGAsync/blob/0e5d9185aa6e4e916fb931e5874db10c31e77030/LICENCE.md)
and the linked MEGA terms. This packaging is for non-commercial testing and
does not represent MEGA or claim endorsement.

## Install

The [verified replacement bundle, `7.0.0.3-test3`, is available here](https://github.com/NaridaL/nz.mega.MEGAsync/actions/runs/49254777342/artifacts/16736008229)
(GitHub sign-in required, expires January 13, 2027). It is about 34 MiB to
download and 90 MiB installed, plus the KDE runtime if needed. Its
[successful build run](https://github.com/NaridaL/nz.mega.MEGAsync/actions/runs/49254777342)
identifies source revision `77e837d7d76370b067160574c77718a9620aea23`.
Focused tests exercised the patched folder-icon handler and verified repair of
the old override, normal-folder fallback, custom-icon preservation and
byte-for-byte preservation of other metadata, including comments/line endings.
The real portal bypass, direct host inode/write access and live nested
host-change notifications passed for both grants on two sandbox launches.
Authenticated MEGA sync and actual Deck/card behavior still need your test.

Switch to Desktop Mode. Download and extract the `MEGAsync-x86_64-test`
artifact from a successful
[build run](https://github.com/NaridaL/nz.mega.MEGAsync/actions/workflows/build-test-bundle.yml).
Do not install a partial artifact or assume that a workflow which is still
running has produced a usable build.

The application ID is the same as older MEGAsync Flatpaks. Before replacing an
existing installation, quit it, back up `~/.var/app/nz.mega.MEGAsync` and its
configuration, and check its configured syncs. Do not let old syncs resume
against valuable data. A system-wide installation can also collide with a
user installation; inspect both before proceeding:

```sh
flatpak list --app --columns=application,branch,installation
flatpak override --user --show nz.mega.MEGAsync
flatpak override --system --show nz.mega.MEGAsync
```

Older overrides may grant broader access than this bundle's manifest. Use a
clean test account/configuration or remove those overrides knowingly before
testing. This guide deliberately does not reset existing configuration or
permissions automatically.

In Konsole, change to the extracted artifact directory and run:

```sh
sha256sum -c MEGAsync-x86_64-test.flatpak.sha256
flatpak remote-add --user --if-not-exists flathub \
  https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak install --user ./MEGAsync-x86_64-test.flatpak
flatpak info --user nz.mega.MEGAsync//test
mkdir -p "$HOME/MEGA-Test"
flatpak run --branch=test nz.mega.MEGAsync
```

The checksum detects corruption, not an independently authenticated publisher.
The bundle is unsigned; the existing signed Pages remote is a different
distribution route. Do not turn off verification for that remote.

## Replace the previous disposable test sync

**If your `test2` sync already uses a real host path and works, keep it.** The
`test3` icon update repairs the known bad icon when that sync reactivates; it
does not require changing permissions, recreating the sync or deleting data.
The migration below applies only to older syncs still using document-portal paths.

The update does not translate saved `/run/user/.../doc/...` or
`/run/flatpak/doc/...` roots into host paths. Do not keep testing against a saved
portal root and assume that installing the update changes it.

Quit the old app before updating. In the updated app's **Synced folders**
settings, stop/remove **only the disposable test sync configuration** if it
still uses a portal path. Do not delete the local folder, cloud folder or their
contents. Check any removal prompt carefully: remove the sync relationship,
not the data. If needed, copy the disposable test files elsewhere first.

Create the test sync again using **Choose** and select `/home/deck/MEGA-Test`
(or your actual home path). The native picker stays enabled; the newly granted
directory should now be returned as the real host path. Verify that the path
in MEGAsync is not under either document-portal directory before proceeding.
If it is still a portal path, stop and report it rather than changing more
permissions or restarting repeatedly to force scans.

## Test in this order

1. Confirm the login window renders, sign in, and verify any two-factor prompt.
   Choose a custom/selective sync using **only `~/MEGA-Test`** and a new empty
   cloud folder. Do not accept a wizard default that syncs your entire drive.
   If a folder picker proposes an unavailable directory, navigate to
   `/home/deck/MEGA-Test` (or your actual home directory).
2. With the app left running, use Dolphin to create a small `.txt` file in the
   host folder and confirm it uploads **without restarting MEGAsync**. Repeat
   inside an existing nested folder and inside a newly created nested folder.
   Edit, rename and delete disposable files locally and confirm each change
   reaches MEGA's website. This specifically tests host-side change detection.
   Create another file on the website and confirm it downloads into
   `~/MEGA-Test`; repeat cloud-side edits, renames and deletions.
3. Check that the tray icon opens the app and that the app can be quit cleanly.
   Restart it with the same Flatpak command and confirm the test sync resumes.
4. With only disposable files involved, go offline, modify a test file, restore
   connectivity, and confirm convergence without unexpected conflict/deletion.
5. Suspend/resume the Deck and confirm the app reconnects and sync resumes.
   Leave Gaming Mode and autostart for later work.

For an optional card test, mount it **before starting the app** and use a new
empty `MEGA-Test` folder under its actual `/run/media/...` mount, never the card
root or valuable game/save folders. Repeat the live nested-file test above.
Permission to `/run/media` covers all its descendants, but it does not promise
hotplug discovery or a stable mount path when a card is relabeled/reformatted.
Pause the sync and quit MEGAsync before removing the card. Remount it at the
same path and confirm the real test files are present before restarting and
resuming. Do not create an empty replacement directory at an absent card's
old mount path. If its mount path changes, stop and reselect/recreate only the
disposable test sync. Physical card removal/reinsertion is not an automated
build check.

## Dolphin folder icon

The `test3` replacement restores the normal folder icon, not
install a branded MEGA folder icon or file-manager extension. Earlier test
builds wrote an absolute `/app/.../nz.mega.MEGAsync.png` icon path that host
Dolphin cannot open.

After installing the icon-fix build, start MEGAsync with the existing
disposable sync and refresh/reopen its parent folder in Dolphin. The empty-page
icon should become a normal folder. **Do not recreate a working sync or delete
its contents for this icon repair.** Only the exact broken Icon override is
removed; unrelated folder metadata and custom icons are retained. Also create
a new disposable sync folder and confirm it keeps the normal folder icon.
Check live bidirectional file syncing still works without restarting the app.

Image/video thumbnails and media metadata are built in. PDF thumbnail generation,
crash uploading, host file-manager integration, upstream self-updating and host
autostart are omitted. Omitted thumbnail generation does not prevent file sync.

If anything behaves unexpectedly, quit before changing permissions or selecting
additional folders. Record the bundle checksum, source revision shown by its
build run, SteamOS version, Desktop Mode display session, and the failing step.
For startup diagnostics, use:

```sh
flatpak run --branch=test nz.mega.MEGAsync 2>&1 | tee megasync-test-startup.log
```

Review logs for account identifiers, filenames, local paths and tokens before
sharing. Never share passwords, session databases or authentication material.

## Remove the experimental application

Quit MEGAsync, then:

```sh
flatpak uninstall --user nz.mega.MEGAsync//test
```

Without `--delete-data`, Flatpak retains the application's private data.
Uninstalling does not remove `~/MEGA-Test` or cloud files. Do not delete the
test folder while an active bidirectional sync still exists.

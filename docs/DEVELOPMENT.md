# MEGAsync Flatpak developer guide

Unofficial, non-commercial MEGAsync packaging for **Steam Deck Desktop Mode**.
This is not an official MEGA distribution or a Flathub submission.

The manifest pins **MEGAsync 7.0.0.3**, its MEGA SDK submodule and all additional
dependency sources. It uses the **KDE 6.10 / Qt 6** runtime, application ID
`nz.mega.MEGAsync`, and Flatpak branch `test`.

## Get a test bundle

The [replacement x86_64 test bundle, `7.0.0.3-test3`](https://github.com/NaridaL/nz.mega.MEGAsync/actions/runs/49254777342/artifacts/16736008229)
is ready for a **disposable-folder Desktop Mode test**. Its
[successful build run](https://github.com/NaridaL/nz.mega.MEGAsync/actions/runs/49254777342)
passed focused folder-icon metadata tests, startup, real portal-bypass and live
host-notification checks. It was built from revision
`77e837d7d76370b067160574c77718a9620aea23`.
It has not been tested on Steam Deck hardware or published to the signed Pages
remote. Permissions remain the same as `test2`; an icon-only update does not
require recreating an already working direct-path sync.

Open [Build test bundle runs](https://github.com/NaridaL/nz.mega.MEGAsync/actions/workflows/build-test-bundle.yml),
select a **successful** run for the desired revision, and download the
`MEGAsync-x86_64-test` artifact. GitHub requires signing in to download Actions
artifacts, and they expire after 30 days. A manifest update or a running workflow
does **not** mean a usable build exists.

The ZIP contains `MEGAsync-x86_64-test.flatpak` and its SHA-256 checksum.
The stripped bundle is about 34 MiB to download and 90 MiB installed, plus the KDE
runtime if it is not already present.
These are **unsigned, experimental bundles**, separate from the signed Pages
repository. Do not disable signature verification on the signed remote.

Read [the Desktop Mode test instructions](TESTING.md) before installation.
MEGAsync is subject to the
[MEGA Limited Code Licence](https://github.com/meganz/MEGAsync/blob/0e5d9185aa6e4e916fb931e5874db10c31e77030/LICENCE.md)
and [MEGA's terms](https://mega.io/terms). This package attributes MEGAsync to
Mega Limited; it does not claim endorsement or additional trademark rights.
Upstream and bundled-library notices are installed under `/app/share/licenses`.

## Build on Linux

Install Flatpak, flatpak-builder, Git and the usual build-machine prerequisites.
Use a Linux host with working unprivileged user namespaces / Bubblewrap and
network access to Flathub and the declared source hosts.

```sh
flatpak remote-add --user --if-not-exists flathub \
  https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak-builder --user --arch=x86_64 --force-clean --ccache \
  --install-deps-from=flathub --default-branch=test \
  --disable-rofiles-fuse --jobs=2 \
  --repo=test-repo build-dir nz.mega.MEGAsync.yml
bash scripts/check-flatpak-build.sh build-dir
flatpak build-bundle --arch=x86_64 \
  --runtime-repo=https://dl.flathub.org/repo/flathub.flatpakrepo \
  test-repo MEGAsync-x86_64-test.flatpak nz.mega.MEGAsync test
sha256sum MEGAsync-x86_64-test.flatpak > MEGAsync-x86_64-test.flatpak.sha256
```

Sources and runtimes are fetched before their build sandboxes run. Dependencies
are ordinary Flatpak modules; there is no vcpkg bootstrap, configure-time download,
or build-time network permission. The codec helper applies the **pinned SDK's
own** FreeImage and JPEG XR patches, including its security fixes. SDK libraries
(Qt, FFmpeg, OpenSSL, curl, ICU, SQLite and common image codecs) come from the KDE
SDK/runtime; additional libraries are declared in the manifest.
Release binaries are stripped of debug symbols to keep bundle and repository
object sizes suitable for distribution.

The workflow builds on an x86_64 Ubuntu runner, checks the installed executable,
graphics worker, desktop entry, icons, RCC resources and shared libraries, and
attempts an isolated offscreen startup against the **Platform runtime, not the
SDK**. It also checks the real document portal's direct-access bypass and
host inode identity, write access and nested host-change notifications inside
the installed sandbox, on two launches, for both home and `/run/media`.
These are automated packaging checks, **not Steam Deck hardware,
authentication, end-to-end MEGA sync or physical SD-card tests**.

## Filesystem permissions and local-change detection

At the user's request, the manifest grants **read/write access to the home
directory and all of `/run/media`, recursively**, subject to Flatpak's reserved
path exclusions. This includes personal files and settings and mounted cards
under `/run/media`, even when they are not selected for syncing. These grants are
portable: `home` follows the current user, and `/run/media` is not tied to a
particular card label, UUID or user name. There is no blanket `host` grant.

The native folder/file pickers and document portal remain enabled. For an
already accessible directory, the portal can return the original host path
instead of a document-FUSE alias. This matters because host-side modifications
do not reliably notify watchers on the portal alias
([upstream report](https://github.com/flatpak/xdg-desktop-portal/issues/567)).
The pinned SDK normally relies on those notifications; restarting triggers a
fresh scan, explaining why previously missed uploads can then appear.

An update does **not** rewrite an existing sync's saved portal path. Follow
[the test instructions](TESTING.md) to stop/recreate only the disposable
test sync with a direct path, without deleting local or cloud data.
Do not sync valuable games, saves or a whole home/card while testing.

Network, GPU, audio, the display connection, notifications and the KDE tray
watcher remain enabled. Host autostart integration is not configured.

## Deliberate build limits

For Dolphin, this package leaves the normal folder icon in place. The
`test3` replacement also removes the exact broken `/app/.../nz.mega.MEGAsync.png`
override written by earlier test builds when an existing sync loads or is
removed. Other custom icons, descriptions and Dolphin view settings are left
alone. No host file-manager extension or branded folder icon is installed.

Image and video thumbnail generation and MediaInfo metadata remain enabled.
PDF thumbnail generation is disabled to avoid the large, separately maintained
PDFium/Chromium build. PDFs and all other ordinary file types can still sync.
Crash uploading/Breakpad, host file-manager extensions, the upstream updater,
and host autostart integration are not included. Do not enable autostart in the
application for this test. Gaming Mode and polished background startup are out
of scope. Physical SD-card removal/reinsertion behavior is not verified; quit
before ejecting and confirm the same mounted path before resuming.

The old vcpkg overlays and historical patches remain in the repository for
reference but are not used by the new manifest.

## Signed testing repository

The existing Pages repository is hosted at:

https://naridal.github.io/nz.mega.MEGAsync/megasync.flatpakrepo

It was initialized empty. Once this workflow is merged into the default branch
(`master`, not a new `main` branch), successful default-branch push builds
automatically publish the exact same-run tested bundle. Documentation-only
pushes do not rebuild. Feature-branch and manually dispatched runs produce test
artifacts only: they never enter the signing/deployment job or read its secret.
No GitHub Release is created.

Publishing deploys a **complete signed OSTree site with Pages Actions**.
Generated binaries and repository objects are not committed to Git. The
previously committed, initially empty `docs/repo` remains as historical bootstrap
material, not the current deployment source. A `.flatpakrepo` points at an
OSTree directory, not a standalone bundle or Release download. The existing
public repository URL, app ID, `test` branch and signing identity stay unchanged.

The serialized publishing job restores the currently deployed repository over
HTTPS with both GPG commit and summary verification enabled, using the trusted
public key in Git. It mirrors all refs and ancestor content, explicitly checks
ancestor completeness (OSTree otherwise accepts missing parents), and checks
integrity. A verified empty summary is valid for the first publication.
Unavailable, missing, unsigned, corrupt or incomplete deployed content is a
hard failure, **never permission to start a new empty repository**.

It verifies the downloaded bundle's checksum/ref, checks out the original tested
OSTree tree (not the deployment rewritten by installation), exports a signed
commit with the previous app commit as parent, and checks tree equality.
AppStream, the signed summary, public key and `.flatpakrepo` are refreshed.
A fresh isolated client must verify/install that commit and fetch AppStream.
Then the entire site is uploaded and atomically deployed to the same Pages URL.
Source-head and deployed-summary checks before/after preparation and again
immediately before deployment reject stale builds or changed repository history.
Deploys are serialized without canceling an in-flight deployment; no publishing
Git commits means no build/publish commit loop.

### One-time setup and maintenance

GitHub Pages must use **GitHub Actions**, not the old `master /docs` mode.
The existing ASCII-armored private key must be stored as the repository Actions
secret `FLATPAK_GPG_PRIVATE_KEY`. The publisher accepts only the established
primary fingerprint:

```text
08C533D53F6070A9CA55E2D04ADEFAB1DC886FC1
```

Missing, unreadable, wrong or multiple private keys cause an explicit failure.
Never generate a replacement, commit private key material, disable signature
checks or work around this by giving a branch run signing credentials. The key
is imported only into the eligible job's temporary keyring; subprocesses do not
inherit the secret value. The job has read-only Git contents access plus
Pages/OIDC deployment permissions. Keep the `github-pages` deployment environment
restricted to the default branch, especially if adding more workflows.

Pages Actions mode and secret presence were confirmed during setup, but the
secret's identity and the first real deployment cannot be verified until an
eligible default-branch build runs. No merge or signed application deployment
was performed as part of setup. The unsigned `test3` bundle above is already
available independently.

The deployed site is the durable source of prior signed history; do not replace
it with a docs-only deployment. GitHub artifacts expire and are not the history
source. Preserve a complete copy of the deployed repository before changing
hosting or retention. The workflow retains all reachable history and fails
before the site reaches 950 MiB (Pages' limit is 1 GiB); reaching this limit
requires an explicit retention/hosting decision, not automatic pruning.
Never recover from a failed restore by silently falling back to the old empty
Git snapshot.

From the checkout root, relevant local checks are:

```sh
python3 -m unittest discover -s scripts/tests -v
actionlint -shellcheck= .github/workflows/build-test-bundle.yml
```

Signed HTTP integration tests use a temporary, disposable fixture identity,
not the established repository key. They require `ostree` and `gpg`. To exercise
the entire preparation/install flow with an existing test bundle, use:

```sh
python3 scripts/tests/check-publish-bundle.py /path/to/MEGAsync-x86_64-test.flatpak
```

This also uses only an isolated fixture identity and local HTTP server; it
neither deploys nor reads the production secret.

After a signed build is actually published, installation is:

```sh
flatpak remote-add --user --if-not-exists naridal-megasync \
  https://naridal.github.io/nz.mega.MEGAsync/megasync.flatpakrepo
flatpak install --user naridal-megasync nz.mega.MEGAsync//test
flatpak update --user
```

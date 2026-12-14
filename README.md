# MEGAsync for Steam Deck

I find using MEGA to sync files from my PC to the Steam Deck convenient, but the
official Flatpak package was discontinued due to bugs/incompatibilities. I had
Copilot update it to a current build and fix issues. I have not reviewed the
code. I have tested the build on my Deck and it works. **USE AT YOUR OWN RISK.**

This is unofficial packaging, not affiliated with or supported by MEGA.

## Installation instructions

This is not in the official feed, so add this custom repository through the
terminal. Adding it through Discover works too, but may ask for the administrator
password; this per-user command does not:

```sh
flatpak remote-add --user --if-not-exists naridal-megasync \
  https://naridal.github.io/nz.mega.MEGAsync/megasync.flatpakrepo
```

After the first successful default-branch publication, you can install MEGAsync
from Discover as usual. **The repository was initially empty; automatic
publication is set up on this branch but has not yet run on `master`.** Until
then, use the [downloadable test bundle and instructions](docs/TESTING.md).

## Permissions

The Flatpak requests **read/write access to your entire home directory and all
of `/run/media`, recursively**, so you can select folders in your home or on
cards mounted there. This includes unsynced personal files/settings and other
mounted cards, not just folders selected in MEGAsync. Flatpak's reserved-path
exclusions still apply; this is not access to every OS path or other mount.

It also has network access, GPU/display access (Wayland or fallback X11, with
shared IPC), audio access, notifications and KDE tray integration.

[Developer guide](docs/DEVELOPMENT.md) · [Safe testing instructions](docs/TESTING.md)

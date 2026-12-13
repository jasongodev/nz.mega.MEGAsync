# MEGAsync Flatpak testing

Unofficial MEGAsync Flatpak packaging and a signed testing repository for Steam Deck.
The repository is initially empty: adding it does not install MEGAsync. The existing
manifest is historical and still needs updating for MEGAsync 7 and Qt 6.

## Enable hosting

In [Settings > Pages](https://github.com/NaridaL/nz.mega.MEGAsync/settings/pages),
choose **Deploy from a branch**, branch **master**, folder **/docs**, and save.
Wait for the Pages deployment to finish.

## Add the repository on Steam Deck

In Desktop Mode, download and open:

https://naridal.github.io/nz.mega.MEGAsync/megasync.flatpakrepo

Discover should offer to add the repository. Alternatively, in Konsole:

```sh
flatpak remote-add --user --if-not-exists naridal-megasync \
  https://naridal.github.io/nz.mega.MEGAsync/megasync.flatpakrepo
```

The remote will have no applications until the first build is published.
Once a build exists:

```sh
flatpak install --user naridal-megasync nz.mega.MEGAsync
flatpak update --user
```

Discover can also install and update the application once it is published.
This remote uses the historical `nz.mega.MEGAsync` ID; it does not migrate any
previous installation automatically. Do not mix old and new builds without
backing up configuration and using disposable sync data first.

## Publish a build

Use a Linux build environment with Flatpak, flatpak-builder, OSTree and GnuPG.
Import the original repository signing key into a private GnuPG home, then:

```sh
export GNUPGHOME=/path/to/private/gnupg-home
export FLATPAK_GPG_KEY="$(cat docs/signing-key.fingerprint)"

bash scripts/update-flatpak-repository.sh

flatpak-builder --user --arch=x86_64 \
  --install-deps-from=flathub --default-branch=test \
  --gpg-sign="$FLATPAK_GPG_KEY" --gpg-homedir="$GNUPGHOME" \
  --repo=docs/repo build-dir nz.mega.MEGAsync.yml

bash scripts/update-flatpak-repository.sh
git add docs
git commit -m "Publish MEGAsync testing build"
git push
```

These are publishing instructions, not a claim that the old manifest builds.
Configure Flathub as a build-machine remote before using `--install-deps-from`.
Subsequent builds should use the same application ID, `test` branch and signing
key. Keep `docs/repo` intact so existing references and repository history survive.

The update script signs the repository summary and refreshes the public key and
installation file. It refuses to replace an established signing identity.
Commit all generated repository objects and metadata together. Pages bypasses
Jekyll using `docs/.nojekyll`.

## Signing key and future CI

The private signing key is not in this Git repository. Keep an offline backup;
losing it prevents signing updates trusted by existing installations.
The public fingerprint is in `docs/signing-key.fingerprint`.

For future publishing automation, create a GitHub Actions repository secret named
`FLATPAK_GPG_PRIVATE_KEY`, containing the ASCII-armored private key. Import it only
in a trusted publishing job, never in pull-request jobs. No automated publishing
workflow is installed yet.

## Build locally

The historical manifest can be investigated with:

```sh
flatpak-builder --user --install --install-deps-from=flathub \
  --keep-build-dirs --ccache build-dir nz.mega.MEGAsync.yml
```

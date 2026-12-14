#!/usr/bin/env bash
set -euo pipefail

: "${FLATPAK_GPG_KEY:?Set FLATPAK_GPG_KEY to the repository signing key fingerprint}"

cd "$(dirname "$0")/.."
site="${FLATPAK_SITE_DIR:-docs}"
repository="$site/repo"
base_url=https://naridal.github.io/nz.mega.MEGAsync

for tool in flatpak ostree gpg base64; do
    command -v "$tool" >/dev/null
done

fingerprint="$(
    gpg --batch --with-colons --list-secret-keys "$FLATPAK_GPG_KEY" |
        awk -F: '$1 == "fpr" && !found { print $10; found = 1 }'
)"
if [[ -z "$fingerprint" ]]; then
    echo "No private signing key found for $FLATPAK_GPG_KEY" >&2
    exit 1
fi
if [[ -f "$site/signing-key.fingerprint" ]] &&
    [[ "$(cat "$site/signing-key.fingerprint")" != "$fingerprint" ]]; then
    echo "Refusing to replace the repository signing identity." >&2
    exit 1
fi

mkdir -p "$repository"
ostree --repo="$repository" init --mode=archive-z2

gpg --batch --export "$fingerprint" > "$site/signing-key.gpg"
printf '%s\n' "$fingerprint" > "$site/signing-key.fingerprint"
description="Signed testing repository. Initially empty until the first application build is published."
if [[ "$(ostree --repo="$repository" refs app/nz.mega.MEGAsync/x86_64/test)" == \
    "app/nz.mega.MEGAsync/x86_64/test" ]]; then
    description="Signed unofficial MEGAsync testing builds for Steam Deck Desktop Mode."
fi

flatpak build-update-repo \
    --gpg-sign="$fingerprint" \
    --gpg-homedir="${GNUPGHOME:-$HOME/.gnupg}" \
    --gpg-import="$site/signing-key.gpg" \
    --title="NaridaL MEGAsync Testing" \
    --comment="Unofficial MEGAsync testing builds for Steam Deck" \
    --description="$description" \
    --homepage="https://github.com/NaridaL/nz.mega.MEGAsync" \
    --default-branch=test \
    "$repository"

public_key="$(base64 --wrap=0 "$site/signing-key.gpg")"

cat > "$site/megasync.flatpakrepo" <<EOF
[Flatpak Repo]
Title=NaridaL MEGAsync Testing
Url=$base_url/repo/
Homepage=https://github.com/NaridaL/nz.mega.MEGAsync
Comment=Unofficial MEGAsync testing builds for Steam Deck
Description=$description
DefaultBranch=test
GPGKey=$public_key
EOF

#!/usr/bin/env bash
set -euo pipefail

build_dir="${1:?Usage: check-flatpak-build.sh BUILD_DIR}"
test -x "$build_dir/files/bin/megasync"
test -x "$build_dir/files/bin/mega-desktop-app-gfxworker"
test -s "$build_dir/files/share/applications/nz.mega.MEGAsync.desktop"
test -s "$build_dir/files/share/icons/hicolor/256x256/apps/nz.mega.MEGAsync.png"
for resource in common qml light dark; do
    test -s "$build_dir/files/share/megasync/resources/Resources_${resource}.rcc"
done

dependencies="$(flatpak-builder --run "$build_dir" nz.mega.MEGAsync.yml \
    ldd /app/bin/megasync /app/bin/mega-desktop-app-gfxworker)"
printf '%s\n' "$dependencies"
if grep -q 'not found' <<< "$dependencies"; then
    echo "Missing runtime dependencies" >&2
    exit 1
fi

set +e
flatpak-builder --run "$build_dir" nz.mega.MEGAsync.yml \
    sh -c 'QT_QPA_PLATFORM=offscreen timeout 20 megasync --debug' > smoke-test.log 2>&1
status=$?
set -e
cat smoke-test.log
if [[ "$status" -ne 124 ]]; then
    echo "Headless startup failed with exit status $status" >&2
    exit "$status"
fi
if grep -Ei 'Cannot load library|error while loading shared libraries|failed to load component|module .* is not installed|Cannot register resource|Failed to load.*resource' smoke-test.log; then
    echo "Headless startup reported missing components" >&2
    exit 1
fi

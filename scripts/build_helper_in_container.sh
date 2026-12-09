#!/bin/sh
set -eu

# Run inside the pinned Debian container documented in helper/build/README.md:
# docker run --rm --network=bridge \
#   -e HELPER_VERSION=0.9.1 \
#   -e HELPER_ARCH=x86_64 \
#   -v "$PWD:/source:ro" -v "/absolute/output:/output" \
#   debian@sha256:1710bde34461551a19a47c787885ec9ad7058d9a5bead2affb8d088fa2f8502b \
#   /bin/sh /source/scripts/build_helper_in_container.sh

SOURCE_ROOT=/source
OUTPUT_ROOT=/output
HELPER_VERSION=${HELPER_VERSION:?HELPER_VERSION must match the integration release}
HELPER_ARCH=${HELPER_ARCH:?HELPER_ARCH must be aarch64 or x86_64}
case "$HELPER_ARCH" in
    aarch64)
        APEX_ARCH=arm64
        APEX_SHA256=83bf0dce249728dae48149b80d28b48115c54adad95a352120d58a6ac669d1fc
        ;;
    x86_64)
        APEX_ARCH=x86_64
        APEX_SHA256=11c91be1e1f1fe19af790a0c3a6f9db6e8e36d0ab74e403aabb3b81bbe31bdd9
        ;;
    *)
        echo "Unsupported helper architecture" >&2
        exit 1
        ;;
esac
AOSP_COMMIT=070571b455076f77a01c7b07154a15e545d2b428
APEX_URL="https://android.googlesource.com/platform/prebuilts/runtime/+/${AOSP_COMMIT}/mainline/runtime/apex/com.android.runtime-${APEX_ARCH}.apex?format=TEXT"

test -f "$SOURCE_ROOT/helper/src/frame_probe.c"
test -f "$SOURCE_ROOT/helper/src/probe_libraries.c"
mkdir -p "$OUTPUT_ROOT"

export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends \
    ca-certificates clang curl e2fsprogs erofs-utils lld python3 unzip

BUILD_ROOT=$(mktemp -d)
trap 'rm -rf "$BUILD_ROOT"' EXIT INT TERM

curl -fsSL "$APEX_URL" -o "$BUILD_ROOT/runtime.apex.base64"
base64 -d "$BUILD_ROOT/runtime.apex.base64" > "$BUILD_ROOT/runtime.apex"
echo "$APEX_SHA256  $BUILD_ROOT/runtime.apex" | sha256sum -c -
mkdir -p "$BUILD_ROOT/apex" "$BUILD_ROOT/payload"
unzip -q "$BUILD_ROOT/runtime.apex" -d "$BUILD_ROOT/apex"
if ! fsck.erofs --extract="$BUILD_ROOT/payload" \
    "$BUILD_ROOT/apex/apex_payload.img"; then
    debugfs -R "rdump / $BUILD_ROOT/payload" "$BUILD_ROOT/apex/apex_payload.img"
fi

LIBRARY_ROOT="$BUILD_ROOT/payload/lib64/bionic"
if test ! -f "$LIBRARY_ROOT/libc.so"; then
    LIBRARY_ROOT="$BUILD_ROOT/payload/lib64"
fi
for runtime_file in libc.so libdl.so libm.so; do
    test -f "$LIBRARY_ROOT/$runtime_file"
done
test -f "$BUILD_ROOT/payload/bin/linker64"

mkdir -p "$BUILD_ROOT/bin" "$BUILD_ROOT/runtime/bin" "$BUILD_ROOT/runtime/lib64"
cp "$BUILD_ROOT/payload/bin/linker64" "$BUILD_ROOT/runtime/bin/linker64"
cp "$LIBRARY_ROOT/libc.so" "$BUILD_ROOT/runtime/lib64/libc.so"
cp "$LIBRARY_ROOT/libdl.so" "$BUILD_ROOT/runtime/lib64/libdl.so"
cp "$LIBRARY_ROOT/libm.so" "$BUILD_ROOT/runtime/lib64/libm.so"

COMMON_FLAGS="--target=${HELPER_ARCH}-linux-android35 -std=c11 -O2 -fPIE -ffreestanding -fno-stack-protector -nostdlib -fuse-ld=lld"
LINK_FLAGS="-pie -Wl,-e,_start -Wl,--dynamic-linker=/runtime/bin/linker64 -Wl,--build-id=none -Wl,-z,noexecstack -Wl,-z,relro,-z,now -L$LIBRARY_ROOT -lc -ldl"

# shellcheck disable=SC2086
clang $COMMON_FLAGS "$SOURCE_ROOT/helper/src/probe_libraries.c" \
    $LINK_FLAGS -o "$BUILD_ROOT/bin/probe_libraries"
# shellcheck disable=SC2086
clang $COMMON_FLAGS "$SOURCE_ROOT/helper/src/frame_probe.c" \
    $LINK_FLAGS -o "$BUILD_ROOT/bin/frame_probe"
# shellcheck disable=SC2086
clang $COMMON_FLAGS -DSNAPSHOT_CAPTURE "$SOURCE_ROOT/helper/src/frame_probe.c" \
    $LINK_FLAGS -o "$BUILD_ROOT/bin/snapshot_capture"
# shellcheck disable=SC2086
clang $COMMON_FLAGS -DSTREAM_CAPTURE "$SOURCE_ROOT/helper/src/frame_probe.c" \
    $LINK_FLAGS -o "$BUILD_ROOT/bin/stream_capture"

NOTICE="$BUILD_ROOT/apex/assets/NOTICE.html.gz"
test -f "$NOTICE"
package_runtime() {
    python3 "$SOURCE_ROOT/scripts/build_helper_runtime.py" \
        --version "$HELPER_VERSION" \
        --architecture "$HELPER_ARCH" \
        --aosp-apex-sha256 "$APEX_SHA256" \
        --frame-probe "$BUILD_ROOT/bin/frame_probe" \
        --snapshot-capture "$BUILD_ROOT/bin/snapshot_capture" \
        --stream-capture "$BUILD_ROOT/bin/stream_capture" \
        --library-probe "$BUILD_ROOT/bin/probe_libraries" \
        --runtime-root "$BUILD_ROOT/runtime" \
        --aosp-notice "$NOTICE" \
        --output "$1"
}
asset="owlet-cam-helper-${HELPER_ARCH}.tar.gz"
package_runtime "$OUTPUT_ROOT/$asset"
package_runtime "$BUILD_ROOT/$asset"
cmp "$OUTPUT_ROOT/$asset" "$BUILD_ROOT/$asset"
sha256sum "$OUTPUT_ROOT/$asset" > "$OUTPUT_ROOT/$asset.sha256"

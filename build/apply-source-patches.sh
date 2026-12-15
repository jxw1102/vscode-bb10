#!/usr/bin/env bash
set -euo pipefail

project="$(cd "$(dirname "$0")/.." && pwd)"
src="$project/.work/chromium-build/src"

checkout=
revision=
series=()

flush_series() {
    [[ -n "$checkout" ]] || return 0
    if [[ "$(git -C "$checkout" rev-parse HEAD)" != "$revision" ]]; then
        printf 'Unexpected revision for %s\n' "$checkout" >&2
        return 1
    fi
    if python3 "$project/build/check-source-series.py" "$checkout" "$revision" "${series[@]}"; then
        printf 'Verified %s patches in %s\n' "${#series[@]}" "$checkout"
        return 0
    else
        local status=$?
        [[ $status == 3 ]] || return "$status"
    fi
    local patch
    for patch in "${series[@]}"; do
        if git -C "$checkout" apply --reverse --check "$patch" >/dev/null 2>&1; then
            printf 'Already applied %s\n' "$(basename "$patch")"
        else
            git -C "$checkout" apply --check "$patch"
            git -C "$checkout" apply "$patch"
            printf 'Applied %s\n' "$(basename "$patch")"
        fi
    done
}

apply() {
    if [[ "$checkout" != "$1" || "$revision" != "$3" ]]; then
        flush_series
        checkout="$1"
        revision="$3"
        series=()
    fi
    series+=("$2")
}

berry=c564cf29ec74e01fbafcabba31a1fc5b51741a4b
apply "$src" "$project/out/berry-electron-chromium.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-builder-toolchain.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-sdk-dependencies.patch" "$berry"
apply "$src" "$project/patches/chromium/arm64-host-gold.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-builder-deps.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-native-host-node.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-partition-alloc.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-partition-alloc-stack-trace.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-portability.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-posix-components.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-path-provider.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-physical-keyboard.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-native-egl-runtime.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-ozone-toolchain.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-child-fd-map.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-renderer-platform-delegate.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-pdf-print-context.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-mojo-peer-credentials.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-renderer-sdk-headers.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-electron-cxx17.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-form-parser-cxx17.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-extension-accelerators.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-crashpad-reader.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-crashpad-clear-reports-api.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-http-negotiate.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-native-link-config.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-child-no-zygote.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-base-native-link.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-crash-log-filename.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-qnx-return-values.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-gpu-os.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-deferred-commit.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-service-worker-navigation.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-reused-navigation-client.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-resident-bytes.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-frame-backpressure.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-expired-opacity.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-capture-child-output.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-desktop-backends.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-fontconfig-backend.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-file-dialog.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-notification-events.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-native-window-state.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-native-event-observer.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-ui-resource-bundle.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-chrome-user-paths.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-idle-state.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-file-path-watcher.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-file-icons.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-offline-speech.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-cpu-idle-time.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-boringssl-arm-capabilities.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-screen-input-target.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-memory-instrumentation.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-chrome-root-store.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-mime-mappings.patch" "$berry"

apply "$src" "$project/patches/chromium/bb10-unrar.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-zlib.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-runtime-logging.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-pad-pointer.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-cursor-layer.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-active-frame.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-pad-hold.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-keypad-session-focus.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-portrait-window.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-gpu-flush.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-mojo-write.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-frame-scheduling.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-pending-draw.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-input-health.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-frame-recovery.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-code-frame-limit.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-activation-ack.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-native-panel.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-obsidian-input.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-obsidian-keyboard.patch" "$berry"
apply "$src" "$project/patches/chromium/bb10-obsidian-render.patch" "$berry"
git -C "$src" show "$berry:deploy/patches/skia-qnx-bb10.patch" > "$project/out/berry-skia.patch"
apply "$src/third_party/skia" "$project/out/berry-skia.patch" 349c1179c43ef46f2804404952b9460dc007d76a
apply "$src/third_party/skia" "$project/patches/skia/bb10-native-fontconfig.patch" 349c1179c43ef46f2804404952b9460dc007d76a
apply "$src/third_party/angle" "$project/patches/angle/bb10-cmath.patch" 6fff8ebc937f07e31473ac014a55f662248ab39a
apply "$src/third_party/angle" "$project/patches/angle/bb10-posix-system-utils.patch" 6fff8ebc937f07e31473ac014a55f662248ab39a
apply "$src/third_party/angle" "$project/patches/angle/vulkan-memory-tracking-hash.patch" 6fff8ebc937f07e31473ac014a55f662248ab39a
apply "$src/v8" "$project/out/berry-electron-v8.patch" 6372efd0ead5d2da7296c9aa02c9bebce4ae7ff4
apply "$src/v8" "$project/patches/v8/bb10-posix-syscall.patch" 6372efd0ead5d2da7296c9aa02c9bebce4ae7ff4
apply "$src/v8" "$project/patches/v8/bb10-platform-build.patch" 6372efd0ead5d2da7296c9aa02c9bebce4ae7ff4
apply "$src/v8" "$project/patches/v8/bb10-arm-snapshot-abi.patch" 6372efd0ead5d2da7296c9aa02c9bebce4ae7ff4
apply "$src/third_party/electron_node" "$project/out/electron-node-bb10.patch" 8a01b3dcb7d08a48bfd3e6bf85ef49faa1454839
apply "$src/third_party/electron_node" "$project/patches/node/bb10-fsnotify-empty-read.patch" 8a01b3dcb7d08a48bfd3e6bf85ef49faa1454839
apply "$src/third_party/electron_node" "$project/patches/node/bb10-inspector-task-keys.patch" 8a01b3dcb7d08a48bfd3e6bf85ef49faa1454839
apply "$src/electron" "$project/patches/electron/bb10-entry-and-libuv.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-node-addon-exports.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-electron-cxx17.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-window-views.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-file-icons.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-aura-desktop-integration.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-chrome-cxx20.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-crashpad-deps.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-shell-platform.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-client-cert-store.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-shutdown-thread-stack.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-strncpy.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-application-info.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-file-dialog.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-native-window-controls.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-image-thumbnails.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-native-alerts.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-protocol-handler-query.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-native-notifications.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-relauncher.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-process-memory-metrics.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-preferred-languages.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-hub-tray.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-keyboard-height.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-local-zoom.patch" b70b76e97f17e81fbde69dc69a6535a033220f29
apply "$src/electron" "$project/patches/electron/bb10-frame-recovery.patch" b70b76e97f17e81fbde69dc69a6535a033220f29

boringssl="$src/third_party/boringssl/src"
boringssl_revision=c38dc29860a72540eb2c4fdb8a8bfb27ef94ddf3
apply "$boringssl" "$project/out/electron-boringssl.patch" "$boringssl_revision"
apply "$boringssl" "$project/patches/boringssl/bb10-platform.patch" "$boringssl_revision"
apply "$src/third_party/devtools-frontend/src" "$project/out/electron-devtools_frontend.patch" a6c7f00333881a7ecf7044b725052ab0c8776d6f
apply "$src/third_party/ffmpeg" "$project/out/electron-ffmpeg.patch" e1ca3f06adec15150a171bc38f550058b4bbb23b
apply "$src/third_party/ffmpeg" "$project/patches/ffmpeg/bb10-platform.patch" e1ca3f06adec15150a171bc38f550058b4bbb23b
apply "$src/third_party/nan" "$project/out/electron-nan.patch" e14bdcd1f72d62bca1d541b66da43130384ec213
apply "$src/third_party/perfetto" "$project/out/electron-perfetto.patch" 7ce535ddfc62d30166f35a8ed0f121da5eb0437c
apply "$src/third_party/perfetto" "$project/patches/perfetto/bb10-platform.patch" 7ce535ddfc62d30166f35a8ed0f121da5eb0437c
apply "$src/third_party/perfetto" "$project/patches/perfetto/regex-copy-constructor.patch" 7ce535ddfc62d30166f35a8ed0f121da5eb0437c
apply "$src/third_party/perfetto" "$project/patches/perfetto/bb10-tracing-ipc.patch" 7ce535ddfc62d30166f35a8ed0f121da5eb0437c
apply "$src/third_party/perfetto" "$project/patches/perfetto/bb10-tracing-platform.patch" 7ce535ddfc62d30166f35a8ed0f121da5eb0437c
apply "$src/third_party/webrtc" "$project/out/electron-webrtc.patch" b0cc68e61205fd11a7256a6e85307ec17ad95790
apply "$src/third_party/webrtc" "$project/patches/webrtc/bb10-portability.patch" b0cc68e61205fd11a7256a6e85307ec17ad95790
apply "$src/third_party/ced/src" "$project/patches/ced/bb10-platform.patch" ba412eaaacd3186085babcd901679a48863c7dd5
apply "$src/third_party/material_color_utilities/src" "$project/patches/material_color_utilities/bb10-portability.patch" 234a000e507d586c20df6e3bf5b9e035bc5ce7b1
apply "$src/third_party/openscreen/src" "$project/patches/openscreen/bb10-portability.patch" 971d6055e7b78c474e2e734e55a2991fbb7ab665
apply "$src/third_party/pdfium" "$project/patches/pdfium/bb10-portability.patch" a3895af47f600e3f9677f31fa39e15bd01c18457
apply "$src/third_party/pdfium" "$project/patches/pdfium/bb10-rendering.patch" a3895af47f600e3f9677f31fa39e15bd01c18457
apply "$src/third_party/pdfium" "$project/patches/pdfium/bb10-system-fonts.patch" a3895af47f600e3f9677f31fa39e15bd01c18457
apply "$src/third_party/catapult" "$project/patches/catapult/bb10-host-python.patch" 47efdb4b1428e549c58a6d6c2fa79c4a8ceaf9b4

flush_series

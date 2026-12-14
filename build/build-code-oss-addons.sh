#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 4 ]]; then
    printf 'Usage: %s <sqlite3|spdlog|watchdog> <Code OSS source> <Electron Node source or include directory> <output.node>\n' "$0" >&2
    exit 2
fi

addon="$1"
workbench="$(cd "$2" && pwd)"
node_src="$(cd "$3" && pwd)"
output="$4"
project="$(cd "$(dirname "$0")/.." && pwd)"
toolchain="${BB10_TOOLCHAIN:-$project/../cloud-projects/bb10-toolchain-arm64}"
cross="$toolchain/out14-mac/bin/arm-unknown-nto-qnx8.0.0eabi"
modules="$workbench/node_modules"
flags=(-O2 -fPIC -fvisibility=hidden -D_QNX_SOURCE -D_FILE_OFFSET_BITS=64)
if [[ -f "$node_src/node_api.h" ]]; then
    # Recent libuv includes math.h inside its extern C block.
    includes=(-I"$node_src" -include math.h)
else
    includes=(-I"$node_src/src" -I"$node_src/deps/uv/include")
fi
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
built="$scratch/addon.node"

package_version() {
    node -p 'require(process.argv[1]).version' "$1/package.json"
}

node_addon_api_dir() {
    node -p 'const dir = require("node:fs").realpathSync(process.argv[1]);
        require("node:path").dirname(require.resolve("node-addon-api/package.json", { paths: [dir] }))' "$1"
}

case "$addon" in
    sqlite3)
        source_dir="$modules/@vscode/sqlite3"
        version="$(package_version "$source_dir")"
        [[ "$version" == 5.1.6-vscode || "$version" == 5.1.12-vscode ]]
        addon_api="$(node_addon_api_dir "$source_dir")"
        tar -xzf "$source_dir/deps/sqlite-autoconf-3390400.tar.gz" -C "$scratch"
        sqlite="$scratch/sqlite-autoconf-3390400"
        defines=(-DSQLITE_THREADSAFE=1 -DHAVE_USLEEP=1 -DSQLITE_ENABLE_FTS3
                 -DSQLITE_ENABLE_FTS4 -DSQLITE_ENABLE_FTS5 -DSQLITE_ENABLE_RTREE
                 -DSQLITE_ENABLE_DBSTAT_VTAB=1 -DSQLITE_ENABLE_MATH_FUNCTIONS)
        "$cross-gcc" -std=c99 "${flags[@]}" "${defines[@]}" \
            -c "$sqlite/sqlite3.c" -o "$scratch/sqlite3.o"
        "$cross-g++" -std=c++17 "${flags[@]}" "${includes[@]}" "${defines[@]}" \
            -DNAPI_DISABLE_CPP_EXCEPTIONS -DNODE_API_SWALLOW_UNTHROWABLE_EXCEPTIONS \
            -DNODE_GYP_MODULE_NAME=vscode_sqlite3 \
            -I"$addon_api" -I"$sqlite" -shared \
            "$source_dir/src/"{backup,database,node_sqlite3,statement}.cc "$scratch/sqlite3.o" \
            -lm -o "$built"
        ;;
    spdlog)
        source_dir="$modules/@vscode/spdlog"
        version="$(package_version "$source_dir")"
        [[ "$version" == 0.15.0 || "$version" == 0.15.8 ]]
        addon_api="$(node_addon_api_dir "$source_dir")"
        "$cross-g++" -std=c++17 "${flags[@]}" "${includes[@]}" \
            -DNAPI_CPP_EXCEPTIONS -DNODE_GYP_MODULE_NAME=spdlog -Wno-ignored-attributes \
            -DNODE_API_SWALLOW_UNTHROWABLE_EXCEPTIONS -DFMT_CONSTEVAL= \
            -I"$addon_api" -I"$source_dir/deps/spdlog/include" -shared \
            "$source_dir/src/"{main,logger}.cc -Wl,--target2=got-rel -o "$built"
        ;;
    watchdog)
        source_dir="$modules/native-watchdog"
        if [[ -d "$modules/@vscode/native-watchdog" ]]; then
            source_dir="$modules/@vscode/native-watchdog"
        fi
        version="$(package_version "$source_dir")"
        [[ "$version" == 1.4.2 || "$version" == 1.4.6 ]]
        "$cross-g++" -std=c++17 "${flags[@]}" "${includes[@]}" \
            -DNODE_GYP_MODULE_NAME=watchdog -shared "$source_dir/src/watchdog.cc" -o "$built"
        ;;
    *)
        printf 'Unknown addon %s\n' "$addon" >&2
        exit 2
        ;;
esac

mv "$built" "$output"

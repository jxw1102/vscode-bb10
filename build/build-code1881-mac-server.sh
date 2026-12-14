#!/bin/bash
# Reuse the compiled 1.88.1 sources and extensions produced by vscode-qnx-app.
set -euo pipefail
cd "$(dirname "$0")/../.work/code-oss-1.88.1"
[[ $(git rev-parse HEAD) == e170252f762678dec6ca2cc69aba1570769a5d39 ]]
[[ $(uname -sm) == 'Darwin arm64' ]]
export PATH="$PWD/../code-oss-tools/node/bin:$PWD/../code-oss-tools/yarn/bin:$PATH"
node --max-old-space-size=6144 node_modules/gulp/bin/gulp.js minify-vscode-reh
node node_modules/gulp/bin/gulp.js vscode-reh-darwin-arm64-min-ci

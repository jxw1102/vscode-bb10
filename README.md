# Visual Studio Code for BlackBerry 10

<img src="packaging/Code.png" alt="Code app icon" width="88" align="right">

**Code** is an unofficial native port of [Code - OSS 1.88.1](https://github.com/microsoft/vscode/tree/1.88.1) for BlackBerry 10. Edit files offline on your Passport, use Git and the integrated terminal, or connect over SSH to work on a project on another computer.

The desktop workbench runs on **Electron 28.2.0** for ARMv7 QNX. The `Code.bar` package includes the editor, runtime and local assets. You can also [package Electron separately](#electron-28-runtime) for other BB10 applications.

## Get started on a Passport

This development build targets a rooted BlackBerry Passport. The BB10 application sandbox applies, but Chromium’s renderer sandbox is unavailable. **Only open trusted projects and install trusted extensions.**

1. Copy your [locally built](#build-and-verification) `out/Code.bar` to the phone. Run `barinstall.sh /path/to/Code.bar` on the phone with the actual file path.
2. Open **Code** from the home screen. A fresh window shows the Welcome page. A restored workspace can reopen your previous editors.
3. Choose **File → Open Folder** for a local project or [connect to a remote host](#work-over-ssh). To start with a single file, choose **File → New Text File** and then **File → Save**.

Build 55 uses one Code window. Opening another folder replaces the current workspace. Use tabs or **Copy Editor into New Split** to see two files together. **Help → View License** opens the bundled licenses offline. Web links open in the BlackBerry browser.

## Work over SSH

The bundled Open Remote – SSH extension opens remote folders in the same window. The host needs a matching Code - OSS server. See [server setup and verification](#opening-an-ssh-folder) for the Apple silicon Mac build.

1. Tap the remote indicator in the lower left and select **Add New SSH Host...**. Enter `user@host` or `user@host:port`.
2. Tap **Connect**. To reconnect later, open the Command Palette and run **Remote-SSH: Connect to Host...**.
3. Verify the host fingerprint, sign in and choose **File → Open Folder**. Search, terminal commands and workspace extensions run on the remote machine.

### Performance on BlackBerry 10

Code discovers Git repositories when you open their files. To scan every subfolder again, set `git.autoRepositoryDetection` to `true`. The bundled Git extension and matching Mac server run up to two Git commands at once per extension host. Terminal commands run independently. The editor batches file notifications over 80 ms and keeps a single inline suggestion request active.

The BB10 launcher enables Chromium's nonblocking commits and requests two raster threads. Chromium pool workers leave one logical CPU available on multicore phones. The UI, compositor, system services and other apps can still use every core. Reduced motion is on by default and can be changed in Settings.

Build 65 uses software compositing for Code on BB10. The window draws through QNX Screen without waiting for GPU fences. Redrawing the whole screen can cost more CPU time, and extensions that require WebGL may be affected. Electron reads the current zoom directly from the rendered view so the control strip can size itself without waiting for the browser process.

### Coding agents over SSH

Open a trusted SSH folder and tap the provider name in the status bar. Choose **Select Provider** to switch models or **Open Chat** to ask a question in the VS Code sidebar. The provider runs on the SSH host through the existing connection.

- Describe a task in plain language. For example, “Run the tests and fix the failing parser.” Normal chat uses the selected agent’s tools in the SSH workspace. The agent can run commands, build projects, run tests and change files directly. The host account and provider determine permissions. Tasks that require an interactive approval may need the provider’s terminal session.
- Save relevant drafts first. Host changes go directly to disk and may be outside the editor’s Undo history. Check Source Control to review the result. Chat can send selected text, nearby code and project context to the provider.
- To use editor-managed changes, turn off **Cyberberry › Agents: Use Host Tools** (`cyberberry.agents.useHostTools`). Ollama always uses this mode. File and folder moves take effect directly, text edits stay unsaved and file deletion requires confirmation.
- Use `/explain` for an answer without edits or `/provider` to switch providers.
- Select code and type `/edit` followed by your instructions. Choose **Review changes** to see a diff, then **Apply** or **Discard**. Applied changes stay unsaved and can be undone.
- Choose **Suggest Code** and press **Tab** to accept the inline suggestion. Automatic completions are off by default. Enabling them sends nearby code as you type and may consume quota.
- Interactive terminal sessions remain available separately for provider permission prompts.

For GitHub Copilot, Claude Code, Codex or Grok Build, install the matching CLI (`copilot`, `claude`, `codex` or `grok`) and sign in on the host. Make it available to noninteractive SSH sessions. **Custom API** uses Copilot CLI with `COPILOT_PROVIDER_BASE_URL` and `COPILOT_MODEL` in the host environment. Set `COPILOT_PROVIDER_TYPE` and `COPILOT_PROVIDER_API_KEY` there if needed. Keep credentials out of project files. For **Ollama**, run the server on the host and enter the installed model name and loopback port.

## Keyboard and touch controls

| Action | How to use it |
| --- | --- |
| Open the Command Palette | Tap **Ctrl**, then **Shift** on the control strip, then press **P**. |
| Switch between typing and mouse control | Tap the icon between **→** and **Home**. A blue mouse icon indicates mouse mode. |
| Move the pointer | In mouse mode, slide a finger across the Passport keyboard or use the Classic trackpad. |
| Click or right-click | In mouse mode, tap the Passport keyboard with one finger to click or two fingers to right-click. |
| Drag | In mouse mode, position the pointer and tap the mouse icon with the filled left button at the end of the strip. Move the pointer, then tap the blue button again to drop. Switching to keyboard mode also releases the button. |
| Scroll by touch | Swipe vertically or horizontally on the area you want to scroll. Long unwrapped lines scroll sideways. |
| Move the text caret | In keyboard mode, double-tap the Passport keys without pressing down. Swipe left or right by character, or up or down by line. Swipe again within 2.5 seconds to keep moving. Typing, touching the screen or waiting 2.5 seconds restores scrolling. |
| Scroll with the Passport keyboard | In keyboard mode, tap the editor or pane, then slide one finger across the keys. In mouse mode, place the pointer over the pane and slide two fingers. |

## Offline editing and extensions

Local editing, project search, Git and the integrated terminal work without a network connection. Code includes Git and curl. If you have BerryCore installed, choose **Terminal → Select Default Profile → BerryCore** and open a new terminal to use its tools.

Search Open VSX in the Extensions view when online. Offline, use `@installed` or `@builtin`, or run **Extensions: Install from VSIX** for a local package. Extensions must support Code 1.88.1. Native modules also need compatible QNX builds.

## Build and verification

The current target is Code - OSS 1.88.1 on Electron 28.2.0. Earlier builds ran on a Passport. Recent desktop tests use macOS equivalents for native components, so they cannot confirm phone performance, gestures or QNX networking.

Start with [source integration](#source-integration), the [Electron build](#electron-build) and the [Code - OSS workbench](#code---oss-workbench). Once you have staged the runtime and editor, run the following from the repository root.

```sh
build/package-electron28.sh --code-oss-only
shasum -a 256 -c out/Code.bar.sha256
```

The packager checks the ARM executables, package identity, icon, workbench checksums, BB10 input support and bundled SSH extension before replacing `out/Code.bar`. Increment the build number for each device update.

For build 60, run these checks from the same directory on the Mac.

```sh
python3 build/check-single-window.py
python3 build/check-help.py
python3 build/check-card-visibility.py
python3 build/check-browser-invocation.py
```

The first two checks run the packaged workbench on desktop Electron. The last two simulate Navigator events. On a Passport, minimize Code with an editor open and check that its Active Frame shows the editor. Switch away and back, restore Code and confirm the same tabs are usable. Follow the CyberBerry link in About to check the native browser handoff.

Build 59 keeps the GPU channel open when Navigator delays a flush reply. `python3 build/check-gpu-flush.py` exercises the Chromium method with controlled replies, including a delayed reply followed by more drawing work and a real disconnect. The renderer releases its channel lock between checks. If the service stays connected but never replies, the requesting thread can still wait. On hardware, check that the editor repaints after a lock and unlock and that the application log stays free of repeated `Creation of MappableSharedImage failed` errors.

### Remove test installers

After installation finishes, copy [cleanup-passport-bars.sh](build/cleanup-passport-bars.sh) to the Passport. Run `sh cleanup-passport-bars.sh --list` on the phone to review the matching staged BARs in `/var/android`. Run `sh cleanup-passport-bars.sh --delete` to remove them. Wait until all uploads and installations have finished. The script checks filenames and package manifests and leaves installed apps and their data intact.

## Electron 28 runtime

Run `build/package-electron28.sh --runtime-only` to create the ARMv7 runtime archive at `out/electron-28.2.0-bb10-armv7.tar.gz`. It includes a generic launcher, libraries, assets, licenses and the BAR packaging script. See the [runtime instructions](packaging/Electron28-runtime.md). Run `python3 build/check-electron28-runtime.py` after packaging both artifacts to compare the engine and common assets.

## Development notes

<details>
<summary>Editor defaults, controls and offline tests</summary>

The TypeScript extension defaults to one full language server with a 512 MiB heap limit. Automatic downloads of type definitions are off by default. Local type definitions remain available. The staging script adapts the bundled TypeScript cache path for QNX. The Open and Save dialogs, editor defaults, startup services and TypeScript extension changes are tracked in the 1.88.1 patches under [patches/code-oss](patches/code-oss/).

### Offline editing

Build 42 fixes Save All immediately after a cross-file edit. Code normally waits up to 800 ms before opening background files that have unsaved edits. The [staging change](build/bb10_save_all.py) asks the file tracker to open pending files before Save All collects the modified tabs. This preserves the active editor and the option to leave untitled drafts unsaved.

Run `python3 build/check-offline-188.py out/Code.bar` on the Mac. The test extracts Code from the BAR and runs it under Electron 28.2.0 with a process-level restriction on outbound IP. It verifies that the extension host cannot connect to its own loopback TCP listener. Two launches check TypeScript diagnostics, a cross-file rename, immediate Save All, Git staging, file search, go to definition and the saved contents after reopening. A third launch allows loopback TCP for the local debugger. It checks a breakpoint, the value of a local variable, Step Over, a watch expression and Continue. The test checks the target executable and its Electron and Node versions. The Mac run uses host builds of seven native components plus the Mac keyboard and terminal helpers. The QNX versions still need hardware verification.

Build 45 skips a duplicate gallery request after installing a local VSIX. The extension service still refreshes publisher metadata in the background. The offline test installs a local extension, runs its command, runs it again after restarting, uninstalls it and verifies removal on the third launch.

Build 44 uses Code 1.88.1 and Electron 28.2.0. Code inherits the BB10 launcher's environment directly. It skips importing a login shell at startup, which can otherwise replace the bundled tool paths. Configure additional tools in terminal profiles or in the relevant task or debug configuration. This change only applies to the Code launcher.

Both launchers use threaded compositing in build 44. Disabling it caused remote terminal startup to fail after debugging in the Mac workbench tests. Run `python3 build/check-remote-ssh.py out/Code.bar` to repeat the two-session test. The tests use the launcher switches checked against the BAR. Verify startup, Remote Explorer responsiveness, the BB10 Node launcher and the remote terminal on hardware before treating the earlier Passport freeze as resolved.

### Passport controls and shell

Build 41 combines consecutive wheel movement within each native event poll. A reversal, new target or button edge ends the batch. The workbench uses the modern wheel delta when Electron reports zero legacy ticks. Run `bash build/check-scroll-editor.sh out/Code.bar` on the Mac to exercise the BB10 recognizers and check editor movement using the packaged workbench. The test sends their output through Electron on the Mac. It does not measure phone latency.

To check gesture recognition on ARM, run `build/build-input-tests.sh` and copy the three binaries from `out/input-tests/` to a temporary directory on the Passport. Run them with `LD_LIBRARY_PATH` set to Code’s installed `app/native/runtime` directory. The first two tests, `pad-pointer.arm` and `wheel-batch.arm`, exit silently on success. Save the standard output of `scroll-editor.arm` as `device-deltas` and copy it back to the Mac. Run `bash build/check-scroll-editor.sh out/Code.bar device-deltas` to compare the ARM results with the host and replay them in the editor.

These tests use simulated contacts. For a physical check, open a long file with word wrap off and tap a line. Swipe across the keys in keyboard mode to scroll sideways. Double-tap the keys and swipe in each direction to move the caret. Lift your finger, wait three seconds and swipe again. The view should scroll while the caret stays in place. In mouse mode, verify one-finger pointer movement and two-finger scrolling.

The editor and terminal use DejaVu Sans Mono. Code includes native curl with the same CA bundle as Git. From build 40, choose **Terminal → Select Default Profile → BerryCore** and open a new terminal to use [BerryCore](https://github.com/sw7ft/BerryCore) installed at `/accounts/1000/shared/misc/berrycore`. The built-in profile asks before loading shared tools because other apps can modify shared storage. Choose **Use sh** to continue with the standard shell. If the BerryCore bin directory is missing, Code opens sh automatically.

The built-in profile locates bundled tools from the installed application path. It searches those first, then BerryCore bin and sbin. A user-defined BerryCore profile takes precedence. Remove the manual entry from `terminal.integrated.profiles.linux` to use the new built-in profile. Existing sessions keep their environment. The [manual template](ports/code-oss-1.88.1/berrycore-profile.json) is also available for custom configurations.

Build 60 lets Code reserve the soft keyboard height once, below the control strip. Other Electron apps retain Chromium’s normal keyboard handling. Run `python3 build/check-keyboard-insets.py` to check both paths. On the Passport, show the symbols row and swipe up at the end of a file. The title bar should stay visible and the shortcut strip should touch the keyboard.

The control strip offers one-shot modifiers and navigation keys. Tap Ctrl, then Shift, then press P to open the Command Palette. Tap a lit modifier again to disarm it. Tap the icon between **→** and **Home** to switch modes. It shows a keyboard by default and a mouse on a blue background when active. Mouse mode translates the Passport's capacitive keyboard contacts or the Classic trackpad into mouse input. In mouse mode, tap the Passport keypad with one finger to left-click or two fingers to right-click. Slide two fingers to scroll the surface under the pointer. The first direction selects horizontal or vertical scrolling until both contacts lift. The pointer travels at half the original gain and retains fractional steps. Normal key presses cancel pending keypad gestures. The native keyboard-height event reserves space above the soft keyboard.

In build 25, a dedicated thread positions the pointer in a QNX Screen child window. Movement skips stale positions and can continue while the editor repaints. Input delivery and click handling still depend on the Electron event loop. Test with `.work/host-electron/Electron.app/Contents/MacOS/Electron build/check-bb10-input.cjs` after packaging, then run the native tests using the compile command in [check-pad-pointer.cc](build/check-pad-pointer.cc). The [cursor test](build/check-cursor-layer.cc) runs the production thread against a simulated Screen window. It stalls the first display post and checks that 10,000 moves produce just one subsequent update at the newest position. It also checks hiding and restoring the cursor at both sizes. Run the compile command at the top of the test, then execute `out/check-cursor-layer`. Physical gestures and display latency need separate device verification.

Extension search uses the [Open VSX adapter](https://github.com/eclipse-openvsx/openvsx/wiki/Using-Open-VSX-in-VS-Code) and requires network access. Use `@builtin` or `@installed` for local searches and **Extensions: Install from VSIX** for local packages. Extensions that require a newer API or native binaries for another operating system may not run.

From build 47, Code can show an extension README even when the gallery manifest request fails. For ordinary gallery results, Code waits up to 800 ms before opening Details independently. A late manifest adds Features without reloading the README. Run `python3 build/check-gallery.py out/Code.bar` on macOS to test normal, failed and delayed responses using a local gallery.

</details>

### Opening an SSH folder

The Code BAR includes [Open Remote – SSH 0.6.2](https://open-vsx.org/extension/jeanp413/open-remote-ssh) as a built-in extension. The [staging helper](build/bb10_remote_ssh.py) verifies the pinned VSIX, preserves the MIT license and adapts the commands to use one window. It uses the JavaScript SSH backend. The client does not need BerryCore for this workflow.

To save a target, tap the remote indicator in the lower left and choose **Add New SSH Host...**. Enter `user@host` or `user@host:port`. Build 38 also accepts `ssh -p 2222 user@host` and `ssh -l user host`. Use brackets around IPv6 addresses. The form reads the host, login and port as configuration fields. It never executes a pasted command. Use **Open SSH Configuration File** for additional options. The app creates its private SSH configuration on first use and offers to connect. A saved host with a custom port appears as `host-2222` in the picker.

On the Passport, tap **Ctrl**, **Shift**, then press **P**. Run **Remote-SSH: Connect to Host...**, enter `user@host` and verify the host fingerprint before signing in. Choose **File → Open Folder** in the connected window. A connected workspace runs search, the integrated terminal and workspace extensions on the remote machine. Opening a local window leaves the offline editor available.

The remote host needs a matching Code - OSS server. The Apple silicon Mac build uses the same commit as the client. After the 1.88.1 workbench build, run these from the project root on that Mac.

```sh
bash build/build-code1881-mac-server.sh
bash build/install-code1881-mac-server.sh
python3 build/check-code1881-server.py
python3 build/check-remote-bar.py out/Code.bar
node build/check-ssh-target.cjs
bash build/check-remote-workbench.sh out/Code.bar
python3 build/check-ssh-bootstrap.py out/Code.bar
python3 build/check-remote-ssh.py out/Code.bar
```

The workbench test loads the extension extracted from the BAR into an isolated Mac workbench. It adds a target through the Remote menu, restarts Code and checks the host picker. The bootstrap test launches a disposable copy of the Mac server twice and checks that the process and listening port stay the same. The full SSH test uses a temporary OpenSSH listener on 127.0.0.1 with disposable keys and a pinned test host key. It uses the target parser and SSH extension extracted from the BAR. Two separate Code sessions open the same temporary Git workspace, save edits, search for the file and run Git in a terminal with a server-only environment marker. Each session also launches a JavaScript calculation on the host. The test checks both paused source locations, local variables, a watch value and the completed output from the remote Node executable. Both sessions must use the same Code server process. These Mac tests leave the phone untouched. They do not exercise QNX networking, the BB10 input path or interactive sign-in.

The installer stages the server under `~/.vscode-server-oss/bin/<commit>` and preserves existing server data. On a matching installation it updates the bundled Git extension with the two-command queue. It rejects an unrecognized Git bundle. The extension starts it on demand over SSH. No public server port is required beyond SSH. Other host platforms need their own matching server. The stock VSCodium 1.88.1.24104 Linux x64 package has a different commit. Keep server validation set to strict.

<details>
<summary>Passport test history</summary>

### On-device verification

Run `bash build/check-remote-folder.sh` to test the matching server and the 1.88.1 client together on an Apple silicon Mac. This uses a temporary loopback authority and Git folder. It verifies opening, editing, saving, searching and a terminal Git command. SSH transport and authentication must be verified separately.

The [build 25 BAR](out/Code-build25.bar) installed on the Passport as 1.88.1.25. The installed Electron executable, preload script and icon matched the archive by size and checksum. The host cursor test covers event coalescing during a stalled Screen post. The physical keypad still needs a device test with this build.

Build 24 installed under the home-screen name **Code** with the existing application ID. The [Mouse toggle and cursor](out/Code-build24-mouse.jpg) were visible and the cursor moved on the Passport. The application uses the optimized Electron 28 build, retains the workbench identity and user profile, and includes the Open VSX configuration from build 23. Startup stalls are still possible.

Build 23 returned [Markdown search results](out/CodeOSS-1.88.1-extension-search.jpg) from Open VSX and opened the extension details pane. Its readme did not finish loading. The older touch-to-wheel path did not scroll the results list. Build 24 moves vertical swipe recognition into the QNX Screen backend. Build 22 opened the Command Palette from the strip with Ctrl+Shift+P.

Build 21 opened the [BerryCore terminal](out/CodeOSS-1.88.1-berrycore-tools.jpg) on the Passport. BerryCore head read a Markdown file, Bash reported 5.0.0, wc counted 94 bytes and curl returned HTTP/2 200 from example.com. The BerryCore profile was installed in this Passport's Code user settings, separately from the BAR.

On build 20, six injected taps switching between Explorer and Search took 2.918 seconds at the median and 27.559 seconds at the slowest. These times include SSH, the 120 ms gesture and screen capture. To repeat on a Passport, open Explorer at default zoom with the dark theme and no overlays, leave the phone untouched and run `python3 build/measure-passport-sidebar.py PID --ssh PATH_TO_SSH_WRAPPER` with Pillow installed. The wrapper must accept a shell command and support binary stdout. The test stops if the foreground PID changes. It detects the blue activity bar indicator, which may appear before the panel finishes loading.

Build 1.88.1.20 restored the test workspace and a line 4 breakpoint after installation. **Run and Debug → Node.js** launched the bundled Node runtime. The [debugger paused on line 4](out/CodeOSS-1.88.1-breakpoint.jpg) with the expected locals. The [Debug Console](out/CodeOSS-1.88.1-debug-console.jpg) returned 31 for `build + editor`. Continue completed the program and both the debug target and watchdog exited. This build retains the 32-bit Node limitation on async stack traces.

The bundled debugger needs short private socket names and the BB10 loader paths in its watchdog and deferred attach helper environments. Run `node build/check-js-debug-188.cjs out/code-oss-1.88.1-bb10-app/extensions/ms-vscode.js-debug/src/extension.js` after staging. For the next runtime, run `node build/check-inspector-task-keys.cjs .work/chromium-build/src/third_party/electron_node/lib/internal/inspector_async_hook.js` to test 32-bit task key handling on the host. A device test of async stack traces is pending.

Build 1.88.1.18 also opened a local repository from the terminal with `code-oss -r .`. The [terminal status](out/CodeOSS-1.88.1-git-status.jpg), [Source Control diff](out/CodeOSS-1.88.1-git-diff.jpg) and [staged file](out/CodeOSS-1.88.1-git-staged.jpg) show the same test file. Its index entry matched the Git blob ID of the saved text. No remote or commit was involved.

Build 1.88.1.19 shortens the JavaScript debugger's socket names in the private temporary directory. Build 18 lost the random part of its listener names and reported EADDRINUSE.

Build 1.88.1.18 restored and saved the same 94-byte JavaScript file. Open **Terminal → New Terminal** and select **sh** if prompted. On the Passport, the [integrated shell](out/CodeOSS-1.88.1-terminal.jpg) ran `echo hello`. [Git and Node](out/CodeOSS-1.88.1-git-node.jpg) reported 2.56.1.dirty and 18.18.2. [Node evaluated 6 × 7](out/CodeOSS-1.88.1-node-execution.jpg) and returned 42. The Git extension detected Git. The terminal uses the canvas renderer. Advanced shell integration is unavailable for /bin/sh. Startup and input can stall for tens of seconds, particularly while extensions and the terminal initialize.

The BB10 staging step iterates the xterm color cube directly in the terminal and its serialization addon. This avoids undefined color channels observed on the Passport. Run `node build/check-xterm-188.cjs out/code-oss-1.88.1-bb10-app/node_modules.asar` to validate module loading and all 216 colors in both modules.

Build 1.88.1.17 on the Passport restored a JavaScript file, displayed numeric method suggestions, accepted an edit through BB10 Control and saved it through the File menu. The saved 94-byte file matched the text after closing and reopening the tab. See [IntelliSense](out/CodeOSS-1.88.1-IntelliSense.jpg) and [the reopened file](out/CodeOSS-1.88.1-reopened.jpg).

Allow around two minutes for initial extension activation. The editor can pause during startup. Full extension compatibility, network-isolated operation and long-running stability remain unverified. The Welcome page previously showed a service worker registration error.

</details>

## Bring-up versions

| Source | Revision | Chromium |
|---|---|---|
| [Berry Browser Chromium](https://github.com/sw7ft/chromium-for-bb10/tree/c564cf29ec74e01fbafcabba31a1fc5b51741a4b) | `c564cf29ec74e01fbafcabba31a1fc5b51741a4b` | 120.0.6099.234 |
| [Electron](https://github.com/electron/electron/tree/v28.2.0) | `v28.2.0` (`b70b76e97f17e81fbde69dc69a6535a033220f29`) | 120.0.6099.227 |

Code - OSS 1.88.1 is the active feature-parity target. The first BAR bundles the workbench with the native Electron 28.2.0 runtime, which shares Chromium 120 with Berry Browser.

## Source integration

This workspace has the pinned sources under `.work/`. The dependency checkouts are Node.js `v18.18.2` and V8 `6372efd0ead5d2da7296c9aa02c9bebce4ae7ff4`, the revision in Berry's Chromium tree.

From this directory, replay the patch series and generate unified patches for the matching checkouts:

```sh
mkdir -p out
git -C .work/berry-chromium show HEAD:deploy/patches/v8-qnx-bb10.patch \
  > .work/berry-v8.patch
python3 check-electron-patches.py .work/berry-chromium .work/electron \
  --output out/berry-electron-chromium.patch
python3 check-electron-patches.py .work/v8 .work/electron --component v8 \
  --base-patch .work/berry-v8.patch --output out/berry-electron-v8.patch
python3 check-electron-patches.py .work/node .work/electron --component node \
  --output out/electron-node-bb10.patch
for pair in boringssl:boringssl/src devtools_frontend:devtools-frontend/src \
            ffmpeg:ffmpeg nan:nan perfetto:perfetto webrtc:webrtc; do
  component=${pair%%:*}
  dependency=${pair#*:}
  python3 check-electron-patches.py ".work/berry-chromium/third_party/$dependency" \
    .work/electron --component "$component" --output "out/electron-$component.patch"
done
```

The checker applies Electron's patches in upstream order using a temporary Git index. Files under `patches/chromium/` replace the matching upstream patches. The Node.js check also applies the BB10 libuv patch to Node's bundled copy. The Chromium, V8, Node.js, and QNX-relevant third-party patch series replayed successfully. Electron lists the remaining macOS patch sets in its [patch configuration](https://github.com/electron/electron/blob/v28.2.0/patches/config.json).

## Electron build

The Linux ARM64 builder uses Berry's QNX Screen graphics backend and the adjacent BB10 GCC 14.3 sysroot and linker. The build downloads both ARM32 and ARM64 Debian sysroots for host tools. Keep the pinned V8 and Node.js checkouts when syncing dependencies because they carry their own patches.

```sh
docker build --platform linux/arm64 -t electron-bb10-build:local -f build/Dockerfile build
build/apply-source-patches.sh
cp build/gclient.bb10 .work/chromium-build/.gclient
(cd .work/chromium-build && DEPOT_TOOLS_UPDATE=0 ../depot_tools/gclient sync --nohooks --noprehooks --no-history --shallow)
build/run-builder.sh python3 build/linux/sysroot_scripts/install-sysroot.py --arch=arm
build/run-builder.sh python3 build/linux/sysroot_scripts/install-sysroot.py --arch=arm64
build/run-builder.sh bash -ec 'cd electron; npx --yes --package yarn@1.15.2 yarn install --frozen-lockfile'
build/prepare-host-tools.sh
mkdir -p .work/chromium-build/src/out/BB10
cp build/args.bb10.gn .work/chromium-build/src/out/BB10/args.gn
python3 build/prepare-qnx-sdk.py ../cloud-projects/bb10-toolchain-arm64/sysroot \
  .work/chromium-build/src/out/BB10/qnx-sdk-include
build/run-builder.sh gn gen out/BB10
build/run-builder.sh ninja -C out/BB10 obj/third_party/electron_node/deps/uv/libuv.a
build/run-builder.sh ninja -C out/BB10 libffmpeg.so third_party/perfetto/src/base:base
build/run-builder.sh ninja -C out/BB10 electron:electron_app
```

GN generated the Electron QNX build graph, including the POSIX entry point and the QNX libuv event adapter. Ninja built the vendored Node.js libuv and c-ares archives and the Perfetto base target for ARMv7/QNX. The FFmpeg build uses Chromium's ARM codec source lists and applies BlackBerry 10 SDK capability overrides. The ARM shared library exports decoder and demuxer entry points. The C++ header overlay builds in the Electron worktree and leaves the shared SDK untouched. It resolved the observed ICU, JSONCPP, and Googletest compilation errors. The BB10 bootstrap disables Chromium HTTP Negotiate authentication because the SDK lacks GSSAPI. The packaged Electron 28 executable runs Code - OSS on the Passport. The current build arguments disable development assertions and debug symbols for the next runtime build.

<details>
<summary>Historical toolchain experiments</summary>

### Chromium 150 toolchain

The Electron 43 workspace starts from the complete shallow Chromium snapshot, Electron, and Node.js at their pinned revisions. [The checkout script](build/prepare-electron43-checkout.sh) creates an isolated workspace with the expected `src/electron` and `src/third_party/electron_node` paths. The [gclient configuration](build/gclient.43-bb10) uses the upstream Electron dependency graph. After the dependency sync and upstream patch hooks complete, [the BB10 patch script](build/apply-electron43-patches.sh) imports Berry's Screen sources and applies the modern QNX patches. [Electron build instructions](https://www.electronjs.org/docs/latest/development/build-instructions-gn)

For the workspace at `.work/electron43-bb10-build`, set `BB10_CHROMIUM_SOURCE` to its absolute `src` path when invoking `build/run-builder.sh`. The modern checkout and the Berry-based bootstrap build have separate source and output directories.

The [Ozone toolchain patch](patches/chromium/bb10-ozone-toolchain.patch) keeps Berry's Screen backend in the QNX target and selects headless Ozone for the Linux V8 snapshot tools. The Berry-based Electron GN graph verified both selections.

The [Navigator visibility patch](patches/chromium/150-bb10-navigator-visibility.patch) lets Chromium suspend composition when BB10 turns the application into an Active Frame or covers it, and resumes composition when the app returns to the foreground. A Passport run still needs to check redraws, video capture, and background CPU usage.

The [Chromium 150 FFmpeg patch](patches/ffmpeg/150-bb10-platform.patch) selects the ARM codec sources and adjusts the generated configuration for the BB10 SDK. The resulting ARMv7/QNX `libffmpeg.so` links and exports Chromium's decoder and demuxer APIs. The [codec probe](probe/ffmpeg-codecs.c) ships two local fixtures in `out/ElectronFFmpegProbe.bar` and checks H.264, AAC, and Opus decoding. A successful Passport run writes `BB10_FFMPEG_CODECS_OK` to `$HOME/bb10-ffmpeg.log`.

The [Electron 43 builder](build/Dockerfile.43) extends the ARM64 builder with an x86-64 runtime for Chromium's pinned Clang and a Debian Bullseye ARM hard-float runtime for the V8 and Node build generators. It uses Docker's Rosetta support for x86-64 tools and native ARM64 binaries for GN and Node. Build the image with `docker build --platform linux/arm64 -t electron-bb10-build:43 -f build/Dockerfile.43 build` and select it with `BB10_BUILDER_IMAGE=electron-bb10-build:43`. The builder selects Chromium's pinned `buildtools/linux64/gn` after dependency sync. For the first Electron 43 GN run, copy [the BB10 build arguments](build/args.43-bb10.gn) to `out/BB10/args.gn` in the modern Chromium checkout and generate the SDK header overlay in `out/BB10/qnx-sdk-include` using [the overlay script](build/prepare-qnx-sdk.py).

Run the Electron 43 sync and hooks with a dedicated Linux `depot_tools` checkout. A fresh clone lets CIPD install Linux helpers independently of the macOS checkout. Put Linux Node.js 24 on `PATH` for Electron's Yarn hook.

DevTools runs Chromium's pinned x86-64 Node in the Electron 43 builder. Install the matching Rollup and esbuild from the DevTools lockfile before running Ninja. The preparation script verifies the tarballs against the lockfile. The Electron 43 builder mounts the resulting x86-64 esbuild at the path requested by DevTools.

```sh
python3 build/prepare-devtools-x64.py \
  .work/electron43-bb10-build/src/third_party/devtools-frontend/src \
  .work/esbuild-linux-x64/esbuild
```

Apply [the depot_tools patch](patches/depot_tools/linux-container-temp.patch) to the dedicated Linux checkout. It keeps decompressed Google Cloud Storage archives in the container's temporary directory and lets the BB10 configuration skip unavailable CIPD packages. Chromium expects gperf 3.2 at `third_party/gperf/cipd/bin/gperf`. Build a native ARM64 copy with `build/prepare-electron43-gperf.sh .work/gperf-3.2.tar.gz` before running the sync. [GNU gperf releases](https://ftp.gnu.org/gnu/gperf/)

The [Chromium 150 clipboard patch](patches/chromium/150-bb10-clipboard.patch) connects Chromium's Ozone clipboard to BB10's `libclipboard` in the active app perimeter. It shares plain text, HTML, RTF, SVG, PNG, and URI lists. Chromium-specific formats stay available in the Electron instance while it owns the most recent copy. The adapter checks for updates during clipboard access and still needs an inter-app Passport test.

Generate the Electron application graph with `gn gen out/BB10 --root-target=//electron:electron_app --root-pattern=//electron:electron_app`. Keep the native Linux Python ahead of the `depot_tools` wrappers on `PATH` when running GN. The [BB10 Rust target](build/armv7-unknown-nto-bb10.json) uses the Passport's softfp calling convention. Chromium's pinned Rust cross-linked a `core` probe against BB10 Screen and a `std` probe that uses thread creation, monotonic time, UDP loopback, and 64-bit file operations. Selected libc structures and constants were checked against the SDK. Both probes still need a device run. [Rust QNX target support](https://doc.rust-lang.org/stable/rustc/platform-support/nto-qnx.html)

The [PartitionAlloc patch](patches/chromium/150-bb10-partition-alloc.patch) uses BB10's page-discard API, reads thread stack bounds from procfs, and preserves the SDK's allocator signatures. Allocator stack reports use raw addresses on BB10. The [SDK overlay](build/prepare-qnx-sdk.py) restores structure alignment after `math.h`, which allows Skia's Graphite layout checks to pass. The affected allocator and Skia objects cross-compiled. Chromium's Rust configuration action also generated the expected BB10 target settings, and the variations generator accepted QNX as a platform.

The SDK overlay also exposes the libc declarations for `memchr`, `strchr`, `strpbrk`, `strrchr`, and `strstr` directly. Both toolchains emitted external libc calls for those functions in C and C++. The builder mounts the corrected header at the SDK path so Ninja can detect dependencies recorded by older builds.

The [Node 24 DNS build](patches/node/24-bb10-cares.patch) uses c-ares 1.34.9 configured for the BB10 SDK. The [libuv file watcher](patches/node/24-bb10-libuv-watch.patch) shares the upstream inotify implementation with Linux and uses BB10's descriptor and poll APIs. The file notification probe passed on Linux. Both the watcher and resolver initialization probes cross-linked against the GN-built archives after adding [archive symbol indexes](patches/chromium/150-bb10-archive-index.patch) and [ARM EABI memory functions](patches/chromium/150-bb10-aeabi-memory.patch). The Passport still needs to verify file notifications and DNS queries.

The [V8 platform patch](patches/v8/150-bb10-platform.patch) enables the QNX platform, reads the conservative GC stack bound from BB10 thread-local storage, and sets `--mfloat-abi=softfp` when generating the target startup snapshot. GN built the V8 base archive for BB10. A probe for page size, the floating-point ABI, the stack bound, and page discard cross-linked against that archive. The [dav1d CPU patch](patches/dav1d/150-bb10-cpu.patch) reads NEON support from the QNX system page. Dawn's [runtime patch](patches/dawn/150-bb10-runtime.patch) uses BB10's aligned allocation, procfs executable path, and dynamic loader APIs. The affected dav1d, Dawn, and character encoding objects cross-compiled.

The [Chromium process metrics patch](patches/chromium/150-bb10-process-metrics.patch) reads process creation time and CPU usage from QNX procfs. It measures the current working set from resident mappings and uses the same data for Chromium's process memory maps. The [Electron metrics patch](patches/electron/43-bb10-process-metrics.patch) reports the current working set through `app.getAppMetrics()` and `process.getProcessMemoryInfo()`. Peak working set still needs a device counter. [QNX process timing](https://www.qnx.com/developers/docs/7.1/com.qnx.doc.neutrino.cookbook/topic/s3_procfs_CPU_usage.html) · [QNX page data](https://www.qnx.com/developers/docs/6.5.0SP1.update/com.qnx.doc.neutrino_prog/process.html)

Electron 43.8.13’s Chromium tag `150.0.7871.250` resolves to `f916f1b7136907af19d96b95b891533d091d932a`. The [Chromium 150 toolchain patch](patches/chromium/150-bb10-toolchain.patch) adds the `qnx` ARMv7 target, BB10 SDK paths, the softfp ABI, and emulated TLS. Its SDK configuration compiled and linked a C++23 test executable against BB10 Screen using the QNX dynamic loader. The [Screen registration patch](patches/chromium/150-bb10-ozone-registration.patch) selects Berry’s backend for QNX. The [poll and EGL patch](patches/chromium/150-bb10-poll-egl.patch) uses a nonblocking wake pipe, rechecks BB10 descriptors during idle waits, and keeps bundled ANGLE EGL and GLES libraries out of the QNX Screen runtime. The wake-pipe routines passed a host probe covering notification, draining, and a saturated pipe. The probe also cross-linked as an ARMv7/QNX executable. The [path provider patch](patches/chromium/150-bb10-path-provider.patch) derives Chromium’s executable and asset directories from BB10 procfs. The [Electron 43 entry and paths patch](patches/electron/43-bb10-entry-and-paths.patch) selects the POSIX entry point and enables the application-data provider on QNX. The executable-path parser passed host fixtures for invalid and valid procfs records and cross-linked for ARMv7/QNX. The [Electron 43 Node polling patch](patches/electron/43-bb10-node-poll.patch) publishes libuv’s poll descriptors to the embed thread after each Chromium-thread dispatch. Node.js 24.22.3’s libuv cross-built after applying Electron’s loop-interrupt patch and the [BB10 libuv compatibility patch](patches/libuv/24-bb10-compat.patch). The interrupt, async wake, timer, and executable-path probe cross-linked against that archive. The full Chromium message pump, Electron 43 build, and on-device probe still need validation.

The [Node 24 resident memory patch](patches/libuv/24-bb10-rss.patch) supplies `process.memoryUsage().rss` on BB10 using procfs page records. The implementation cross-compiled for ARMv7/QNX and passed host checks for page accounting, retrying after mapping changes, and preserving errors. The result still needs verification on the Passport. [QNX procfs page data](https://www.qnx.com/developers/docs/6.5.0SP1.update/com.qnx.doc.neutrino_cookbook/s3_procfs.html)

The [Chromium 150 child launcher](patches/chromium/150-bb10-child-fd-map.patch) and [Berry child launcher update](patches/chromium/bb10-child-fd-map.patch) use a QNX `spawn()` descriptor map for Chromium’s IPC and preloaded files. The descriptor-map checks passed on the host. The probe for child descriptor isolation cross-linked for ARMv7/QNX and still needs Passport verification. Chromium 150 rejects launch requests that require a sandbox until the BB10 sandbox implementation is available. [QNX spawn documentation](https://www.qnx.com/developers/docs/6.5.0SP1/neutrino/lib_ref/s/spawn.html)

The [shared-memory patch](patches/chromium/150-bb10-shared-memory.patch) prefers `/dev/shmem` for renderer IPC regions. Temporary backing objects are created exclusively with close-on-exec descriptors, including the read-only companion descriptor. A host probe transferred an unlinked region and verified that the child could read it but could not map it writable. The QNX probe cross-linked and still needs a Passport run. [QNX shared-memory filesystem](https://www.qnx.com/developers/docs/6.5.0SP1/neutrino/user_guide/fsystems.html)

The [Chromium 150 IPC descriptor patch](patches/chromium/150-bb10-ipc-fds.patch) uses BB10 Unix-domain stream sockets to pass descriptors between processes. It marks received descriptors close-on-exec and closes them if ancillary data was truncated. Both this patch and the [Berry Mojo credential patch](patches/chromium/bb10-mojo-peer-credentials.patch) use `getpeereid()` to check the peer's effective user ID. Chromium 150 reports that PID credentials are unavailable when requested on BB10. A host probe passed peer credential and descriptor transfer checks. Its ARMv7/QNX executable still needs a Passport run. [QNX Unix-domain sockets](https://qnx.com/developers/docs/6.3.2/neutrino/lib_ref/u/unix_proto.html) · [QNX peer credential API](https://qnx.com/developers/docs/6.6.0_anm11_wf10/com.qnx.doc.neutrino.lib_ref/topic/g/getpeereid.html)

</details>

## Code - OSS workbench

The [platform patches](patches/code-oss/) add QNX detection, a distinct ARM extension target, app data path handling, and Unix socket limits. The terminal uses the existing Unix shell profile settings. Code - OSS 1.88.1 compiled with zero errors and opened a local JavaScript file with stock Electron 28.2.0 on macOS. Targeted host checks also passed for Code - OSS 1.150.0's QNX platform recognition and app data paths. The QNX-built Electron runtime and native editor dependencies still need to run together on the Passport.

Code - OSS 1.88.1 uses short socket names for the workbench and CLI on BB10, keeping them within the QNX path limit even inside the application’s private temporary directory. [IPC path patch](patches/code-oss/1.88.1-bb10-ipc-paths.patch)

The keyboard startup patches for [1.88.1](patches/code-oss/1.88.1-bb10-keyboard-startup.patch) and [1.150.0](patches/code-oss/1.150.0-bb10-keyboard-startup.patch) select the workbench's event-based mapper on BB10. Tests exercised the BB10 startup branch without loading `native-keymap` and the desktop branch with the addon. The [Screen keyboard layout probe](probe/keyboard-layout.c) records the default layout property and whether the app can read any absolute keymap path that Screen reports. It writes the results to `$HOME/bb10-keyboard-layout.log` and does not record keypresses.

The [node-pty port](ports/node-pty/) opens QNX master and slave device pairs and uses native `spawn()` to start the shell. The packaged helper establishes the controlling terminal and foreground process group before executing the shell. When Code - OSS asks for the current process name, the addon reads `/proc/<pid>/exefile` for the terminal's foreground process group. Both staged Code - OSS versions include the rebuilt ARMv7/QNX Node-API addon. Use [the addon build script](build/build-node-pty.sh) with a clean package source and the selected runtime's Node-API headers. The [PTY probe](probe/pty.cc) checks the foreground executable and exchanges terminal data with a child. A successful Passport run of `out/ElectronPtyProbe.bar` writes `BB10_PTY_OK` to `$HOME/bb10-pty.log`. [QNX pseudo-terminal device naming](https://qnx.com/developers/docs/6.5.0SP1.update/com.qnx.doc.neutrino_utilities/d/devc-pty.html) · [QNX process information](https://www.qnx.com/developers/docs/6.5.0SP1.update/com.qnx.doc.neutrino_prog/process.html)

Code - OSS selects inotify on QNX for recursive workspace watches. The [Parcel watcher build script](build/build-parcel-watcher.sh) builds the native addon from a clean 2.1.0 or 2.5.6 package with the selected Node and Node-API headers. Place the resulting binary at `@parcel/watcher/build/Release/watcher.node` in the staged application. Electron's bundled libuv also builds against QNX inotify for Node's `fs.watch`. The [watcher probe](probe/watcher.cjs) takes the staged `@parcel/watcher` package directory and checks recursive notifications, ignore rules, snapshots, and single-file notifications. The patched Parcel addons passed this probe on Linux and cross-linked for ARMv7/QNX. The Passport still needs to run the probe with the ported Electron runtime.

### Offline search

The [ripgrep builder](build/build-ripgrep.sh) builds the original search executable with PCRE2. It uses project-local Rust and Cargo directories, the pinned Rust ARMv7 port under `.work/qnx65-armv7-toolchain`, and the BB10 GCC linker. The libc port uses the same 64-bit file calls and structure offsets as the BB10 SDK. [ARMv7 QNX Rust source](https://github.com/luka-dev/qnx65-armv7-toolchain/tree/baa45224f18ae6b13c2e9c77c6663bb8181eb6a1/rust)

Use ripgrep 15.0.0 as `@vscode/ripgrep-universal/bin/qnx-arm/rg` in the Code - OSS 1.150.0 package. Use 13.0.0 as `@vscode/ripgrep/bin/rg` in the 1.88.1 package. Keep the executable in the unpacked dependency directory if the app packages its Node modules as an ASAR. The [search probe](probe/ripgrep.cjs) checks file listing, ignore rules, JSON match offsets, PCRE2, multiline matching, and UTF-16. Run it with the ARM binary on the Passport to verify the port.

### Git integration

The [Git builder](build/build-git.sh) builds Git 2.56.1 from a checkout under the workspace and installs it into a relocatable tool directory. The BB10 launcher prepends `runtime/bin` to `PATH`, so the Git extension can discover the binary normally and the integrated terminal can invoke it. Git resolves its helpers and templates relative to its installed executable. [Git source releases](https://git-scm.com/install/source)

```sh
build/build-git.sh .work/git-2.56.1 out/git-bb10
```

Pass `--tools out/git-bb10` when staging the local-only Git build. The [Git probe](probe/git.cjs) covers status, staging, diffs, commit, blame, branches, and local clone and fetch. It passed on macOS and still needs to run with the ARM binary on the Passport.

The [Git network dependency builder](build/build-git-network-deps.sh) builds curl 8.24.0 with OpenSSL, MIT GSSAPI, and nghttp2 1.71.0 for HTTP/2. It also builds Expat 2.11.0 for WebDAV. The [Git HTTPS patch](ports/git/bb10-http-ca.patch) resolves the packaged trust bundle relative to the installed Git executable. Explicit Git CA settings take precedence and TLS certificate verification remains enabled. [curl releases](https://curl.se/download.html) · [nghttp2 1.71.0](https://github.com/nghttp2/nghttp2/releases/tag/v1.71.0) · [Mozilla trust bundle from curl](https://curl.se/docs/caextract.html)

```sh
build/build-git-network-deps.sh .work/curl-8.24.0.tar.xz .work/expat-2.11.0.tar.xz \
  .work/nghttp2-1.71.0.tar.xz out/krb5-openssl out/krb5-bb10-app-runtime \
  out/git-ca-cacert.pem out/git-network-bb10-http2
build/build-git.sh .work/git-2.56.1 out/git-bb10-http2 \
  out/git-network-bb10-http2 out/krb5-bb10-app-runtime
```

Stage this Git build with `--tools out/git-bb10-http2 --kerberos out/krb5-bb10-app-runtime`. The HTTP helpers depend on the packaged MIT Kerberos runtime. Perl-based commands and end-to-end testing on the Passport remain open.

Code - OSS 1.88.1 uses native BAR executables for the Git and SSH credential prompts. The workbench still presents the prompt through its existing Git extension and returns the response directly to Git or SSH. [Git askpass patch](patches/code-oss/1.88.1-bb10-git-askpass.patch)

### Workbench payload

Run `build/apply-code1881-patches.sh` once against a clean `.work/code-oss-1.88.1` checkout before building. The IPC path changes depend on the platform patch.

The [QNX Gulp task](patches/code-oss/1.88.1-bb10-payload.patch) uses the upstream desktop build, minifier, extension bundler, and ASAR layout. Stock Electron 28.2.0 opened a JavaScript file from the packaged workbench on macOS. Its output is the application payload for the separately built BB10 Electron runtime. The [native addon builder](build/build-code-oss-addons.sh) builds the SQLite storage, rotating log, and extension-host watchdog modules against Electron's Node and libuv headers.

```sh
export PATH="$PWD/.work/code-oss-tools/node/bin:$PATH"
app_source=.work/code-oss-1.88.1
node_source=.work/chromium-build/src/third_party/electron_node
yarn --cwd "$app_source" gulp vscode-qnx-app
for addon in sqlite3 spdlog watchdog; do
  build/build-code-oss-addons.sh "$addon" "$app_source" "$node_source" "out/$addon-legacy.node"
done
kerberos_source="$PWD/$app_source/remote/node_modules/kerberos"
build/build-node-kerberos.sh "$kerberos_source" "$PWD/$node_source/src" \
  "$kerberos_source/node_modules/node-addon-api" out/krb5-bb10-app-runtime \
  out/kerberos-legacy-app-runtime.node
python3 build/stage-code-oss-app.py .work/CodeOSS-qnx-app out \
  out/code-oss-1.88.1-bb10-app --kerberos-addon out/kerberos-legacy-app-runtime.node
```

The staging script installs the ARM addons and ripgrep at their existing runtime paths. Code - OSS 1.88.1 uses Kerberos 2.0.1 with the bundled MIT GSSAPI libraries when the extension host authenticates to a proxy. Native keyboard layout enumeration remains open. The [addon probe](probe/code-oss-addons.cjs) exercises workspace persistence, log output, and the extension-host watchdog.

Shared workspaces can use `qnx` overrides in `tasks.json` for commands, options, and problem matchers, and in `launch.json` for debug settings. Debugger extensions can use a `qnx` contribution to select an ARM/QNX executable and its arguments. [Task configuration patch](patches/code-oss/1.88.1-bb10-task-platform.patch), [debug adapter patch](patches/code-oss/1.88.1-bb10-debug-adapter.patch)

The terminal profile picker detects the Passport’s `/bin/sh` when the firmware has no `/etc/shells`. The same shell is used when the application has no login shell. [Terminal shell patch](patches/code-oss/1.88.1-bb10-terminal-shell.patch)

<details>
<summary>Historical workbench experiments</summary>

### Code - OSS 1.150.0 payload

Use Node.js 24.22.3 and pnpm 12.16.0 from the upstream lockfiles. The [1.150.0 QNX Gulp task](patches/code-oss/1.150.0-bb10-payload.patch) packages the minified desktop workbench, built-in extensions, and application metadata independently of the Electron download. Run these commands from the patched Code - OSS 1.150.0 checkout.

```sh
PNPM_CONFIG_FROZEN_LOCKFILE=true pnpm install --frozen-lockfile
pnpm run gulp vscode-qnx-app
```

The output is `CodeOSS-1.150.0-qnx-app` beside the checkout. It opened a local JavaScript file with Electron 43.8.13 on macOS. The addon builder accepts Electron’s extracted `include/node` directory for the 1.150.0 SQLite, logging, and watchdog modules. Run the staging command from this port’s workspace after building the addons and ripgrep.

```sh
python3 build/stage-code-oss-app.py .work/CodeOSS-1.150.0-qnx-app out \
  out/code-oss-1.150.0-bb10-payload \
  --kerberos-addon out/kerberos-modern-app-runtime.node
```

The staged application preserves 95 built-in extensions and includes six ARM addons and ripgrep. The workbench uses the keyboard events reported by QNX Screen. Native keyboard layout enumeration, the Microsoft authentication broker, and the sandbox runtime still need QNX implementations. Passport deployment requires a linked Electron 43.8.13 build for BB10.

The [QNX debug adapter patch](patches/code-oss/1.150.0-bb10-debug-adapter.patch) lets extensions declare an ARM/QNX adapter under `contributes.debuggers[].qnx`. The workbench resolves the adapter paths relative to the extension and uses the platform-independent adapter contribution when the QNX override is absent.

The [QNX task configuration patch](patches/code-oss/1.150.0-bb10-task-platform.patch) lets shared workspaces use a `qnx` override in `tasks.json` for platform-specific commands, arguments, working directories, and problem matchers.

The [offline workbench probe](probe/workbench-offline.cjs) runs through `--extensionTestsPath` in a local workspace. Set `BB10_WORKBENCH_TEST_ROOT` to that folder's path when opening multiple folders. It checks editor saves, file search, an extension panel that loads a local script, and integrated terminal execution. These checks passed with stock Electron 43.8.13 on macOS and the workbench proxy pointed at a closed loopback port. A Passport run should report `BB10_CODE_OSS_OFFLINE_OK` when all four checks pass.

</details>

### Kerberos proxy authentication

The [MIT Kerberos build](build/build-krb5.sh) cross-compiles the client GSSAPI libraries, TLS and PKINIT plugins, and ticket tools including `kinit`. It takes the MIT 1.22.3 release archive and a BB10 build of OpenSSL with static libraries and generated headers. The [Kerberos addon builder](build/build-node-kerberos.sh) links Code - OSS 1.150.0's `kerberos` 2.1.1 module against those libraries. Pass `--kerberos-addon` with that binary to the payload stager to replace the host module, and pass `--kerberos` with the Kerberos install directory to [Electron staging](build/stage-electron.py). [MIT Kerberos release](https://web.mit.edu/kerberos/krb5-1.22/) · [kinit reference](https://web.mit.edu/kerberos/krb5-1.22/doc/user/user_commands/kinit.html)

The launcher supplies the installed plugin directory and uses the app's `krb5.conf` followed by the system configuration when `KRB5_CONFIG` is unset. The compiled default ticket cache uses the app's temporary directory. Kerberos configuration and environment variables can still select a different cache. The [GSSAPI probe](probe/kerberos.c) passed on macOS and cross-linked for ARMv7/QNX. The Passport still needs to load the libraries and authenticate against a Kerberos realm. [MIT Kerberos configuration](https://web.mit.edu/kerberos/krb5-1.22/doc/user/user_config/kerberos.html)

The [Chromium 150 HTTP Negotiate patch](patches/chromium/150-bb10-http-negotiate.patch) loads the bundled MIT GSSAPI library. Both Chromium Negotiate source files cross-compiled for BB10, and the bundled library exports all nine GSSAPI functions used by Chromium. Before generating the Electron 43 build, link its build-local header directory to the BB10 Kerberos install. An explicit `bb10_kerberos_include_dir` in `args.gn` can select a different installation. Pass `--kerberos` with that installation when staging Electron so the native launcher can find the libraries and plugins.

```sh
ln -s "$PWD/out/krb5-bb10-app-runtime/include" \
  .work/electron43-bb10-build/src/out/BB10/qnx-kerberos-include
```

The [Berry Chromium HTTP Negotiate patch](patches/chromium/bb10-http-negotiate.patch) takes the same Kerberos headers. For that build, set `use_kerberos = true` and set `bb10_kerberos_include_dir` to the absolute path to the `include` directory. The active Berry bootstrap build uses its original feature settings.

<details>
<summary>Packaging history and runtime diagnostics</summary>

## BlackBerry packages

The [ARM launcher](packaging/electron-launcher.c) locates the installed Electron runtime and starts it from the app's writable sandbox. Runtime files and the local app stay together under the BAR's native assets. The staging command reads the runtime file list from the active GN build and stops if a listed distributable file is missing. The QNX Screen build uses the device’s EGL and GLES libraries. Its runtime manifest omits the same-named ANGLE libraries so the launcher’s library path resolves the device drivers.

```sh
tc=../cloud-projects/bb10-toolchain-arm64/out14-mac/bin/arm-unknown-nto-qnx8.0.0eabi
toolchain=../cloud-projects/bb10-toolchain-arm64
runtime_lib="$toolchain/out14/arm-unknown-nto-qnx8.0.0eabi/lib"
build_dir=.work/chromium-build/src/out/BB10
"$tc-gcc" -std=c11 -D_QNX_SOURCE -Wall -Wextra -Werror -O2 \
  packaging/electron-launcher.c -L "$toolchain/sysroot/armle-v7/usr/lib" \
  -lbps -o out/electron-launcher
"$tc-gcc" -std=c11 -D_QNX_SOURCE -D_FILE_OFFSET_BITS=64 -Wall -Wextra -Werror -O2 \
  packaging/bb10-spawn-helper.c -o out/bb10-spawn-helper
build/run-builder.sh gn desc out/BB10 //electron:electron_app runtime_deps \
  > out/electron-runtime-deps.txt
python3 build/stage-electron.py "$build_dir" out/electron-runtime-deps.txt \
  out/electron-launcher out/stage-code-oss --app out/code-oss-bb10-app --tools out/git-bb10 \
  --spawn-helper out/bb10-spawn-helper \
  --library "$runtime_lib/libstdc++.so.6" --library "$runtime_lib/libatomic.so.3" \
  --library "$toolchain/sysroot/armle-v7/lib/libgcc_s.so.1" \
  --library "$toolchain/sysroot/armle-v7/lib/libasound.so.2"
python3 build/package-bb10.py out/stage-code-oss out/CodeOSS.bar \
  --id org.codeoss.bb10 --name 'Code - OSS' --version 1.88.1 --author 'Code OSS BB10' \
  --permission access_shared --permission access_internet --permission record_audio
```

The packager produces a development-mode ARMv7 BAR with the BlackBerry NDK. It verifies the architecture in the manifest and checks that every staged file is present in the archive. It has produced a Screen diagnostic BAR and passed a nested runtime and app layout test. Packaging the actual Electron application requires the linked runtime and its snapshots.

After Electron 28 links, [the Electron 28 packaging script](build/package-electron28.sh) produces `out/Code.bar` with the workbench and `out/Electron28BB10.bar` with Electron's default desktop app. Pass `--code-oss-only` to package just the workbench and its runtime. The Passport deployment script accepts both BARs.

Before packaging, the script checks that the linked Electron executable exports the Node API and libuv symbols the bundled native addons import. [Node addon exports patch](patches/electron/bb10-node-addon-exports.patch)

The Code - OSS BAR puts `code-oss` and `node` commands on its application path. The `code-oss` command runs the workbench’s upstream CLI. Both commands use the packaged Electron binary in Node mode.

[Electron's BB10 URL handler](patches/electron/43-bb10-uri-invocation.patch) uses Berry's existing Navigator callback and emits Electron's `open-url` event for the scheme declared in the BAR. Code - OSS registers `code-oss:`. The Electron 43 probe registers `electron-bb10-probe:` and writes `BB10_ELECTRON_URI_OK` to `$HOME/bb10-electron-uri.log` after receiving `electron-bb10-probe://check`. The NDK generated the expected invocation filter in a test BAR. Browser handoff and cold-start delivery still need a Passport run. [BlackBerry invocation target sample](https://blackberry.github.io/Cascades-Samples/invoketarget.html)

For Electron 43, pass the dependency label through the scoped GN generation command with the Chromium 150 builder settings. The GN manifest includes the QNX crash handler and the Electron and Chromium license files. The BB10 build arguments enable `generate_about_credits` so the BAR contains the full Chromium credits. After Electron links, [the packaging script](build/package-electron43.sh) produces `out/Electron43BB10.bar` with Electron's default desktop app and `out/CodeOSS-1.150.0.bar` with the Code - OSS workbench. The Electron BAR is published as soon as its packaging finishes. Run `build/package-electron43.sh --probe` to package the Electron API smoke app separately.

```sh
printf '%s\n' //electron:electron_app > out/electron43-runtime-deps-targets.txt
build/run-builder.sh gn gen out/BB10 --root-target=//electron:electron_app \
  --root-pattern=//electron:electron_app \
  --runtime-deps-list-file="$PWD/out/electron43-runtime-deps-targets.txt"
build/build-file-picker.sh out/bb10-file-picker
"$tc-gcc" -std=c11 -D_QNX_SOURCE -D_FILE_OFFSET_BITS=64 -Wall -Wextra -Werror -O2 \
  packaging/bb10-spawn-helper.c -o out/bb10-spawn-helper
build/package-electron43.sh
```

Code - OSS 1.88.1 was installed on the rooted Passport with `barinstall.sh`. The installed Electron executable matched the linked ARMv7/QNX build by size and checksum. The Passport reported its display was inactive during the launch attempt. Foreground launch and editor interaction remain to be verified.

For a rooted Passport, use the device's `barinstall.sh` workflow. After installation, `python3 build/deploy-passport.py out/Code.bar --launch-only` requests a launch and waits for the matching Electron process to present a window. With the phone awake, use `--verify-only` to perform the same window check after tapping the app icon. Use `--check` for local BAR validation.

The Electron 28 and 43 file choosers use a separate ARMv7 Qt 4.8 process for Open, Open Folder, multiple file selection, and Save As. The helper links against BB10's Qt libraries and sends the selected local paths back to the browser process. The workbench continues to run in Electron's Chromium renderer. File chooser behavior on the Passport still needs device testing. [Qt 4.8 file dialog reference](https://sources.debian.org/data/main/q/qt4-x11/4%3A4.8.7%2Bdfsg-11/doc/html/qfiledialog.html)

The Electron 28 and 43 alert backends use BlackBerry Platform Services for confirmations, error boxes, and the About panel. They keep alert responses on a separate event channel from Screen input and handle checkboxes, caller-supplied icons, and cancellation. They also connect `setBadgeCount` to Navigator's badge indicator. Native dialog behavior still needs a Passport run. [Electron 28 alert patch](patches/electron/bb10-native-alerts.patch) · [Electron 43 alert patch](patches/electron/43-bb10-message-box.patch) · [BlackBerry alert dialog documentation](https://docs.waitberry.com/native/documentation/ui/dialogs_toasts/index.html)

The [Electron 43 relauncher](patches/electron/43-bb10-relauncher.patch) keeps the replacement process waiting on a QNX Unix-domain socket until the original Electron process exits. The host [handshake probe](probe/relaunch.cc) checks committed relaunches, abandoned requests, and readiness timeouts. Its ARMv7 BAR writes `BB10_RELAUNCH_HANDSHAKE_OK` to `$HOME/bb10-relaunch.log` after passing the same checks with QNX `spawn()`. Run the full Electron probe with `--bb10-relaunch-smoke` to exercise the application restart and look for `bb10-electron-relaunch.log` in the probe's user-data directory. [QNX socketpair documentation](https://developers.qnx.com/developers/docs/6.4.0/neutrino/lib_ref/s/socketpair.html) · [QNX spawn documentation](https://www.qnx.com/developers/docs/6.5.0SP1.update/com.qnx.doc.neutrino_lib_ref/s/spawn.html)

The Electron 28 and 43 notification presenters post local notifications to BlackBerry Hub and report the service's acceptance or failure to Electron. Their BARs declare `post_notification` and embed the invocation targets used to route Hub clicks back to Electron. BB10 controls the sound and presentation. Delivery, click handling, and dismissal still need a Passport run. [Electron 28 notification patch](patches/electron/bb10-native-notifications.patch) · [Electron 43 notification patch](patches/electron/43-bb10-notifications.patch) · [BlackBerry notifications guidance](https://developer.blackberry.com/devzone/files/design/bb10/UI_Guidelines_BlackBerry_10.pdf#page=61)

The [standalone notification probe](probe/notification.c) in `out/ElectronNotificationProbe.bar` submits a local Hub item using the same SDK API. The service's acceptance writes `BB10_NOTIFICATION_SERVICE_OK` to `$HOME/bb10-notification.log`.

The [Chromium process launch patch](patches/chromium/150-bb10-process-launch.patch) uses the QNX descriptor-map spawn API for base process launches and output capture. When a child needs a different working directory or a custom executable search path, the packaged helper applies the settings before replacing itself with the desired program. The helper passed host checks for the working directory, argument vector, inherited environment, and missing executable status. This path still needs Passport verification. [QNX process creation](https://www.qnx.com/developers/docs/6.5.0SP1.update/com.qnx.doc.neutrino_prog/process.html)

The [Node 24 child process patch](patches/node/24-bb10-child-process.patch) uses QNX descriptor maps for libuv. The packaged helper sets the child working directory and credentials, resolves executables with the child's environment, and reports launch failures before the caller starts waiting for an exit event. The [ARMv7 probe](probe/uv-child-process-qnx.c) checks custom environment and executable search, standard output and an extra inherited descriptor, detached sessions, and launch errors. A successful Passport run of `out/ElectronUVChildProcessProbe.bar` writes `BB10_UV_CHILD_PROCESS_OK` to `$HOME/bb10-uv-child-process.log`. [QNX spawn reference](https://www.qnx.com/developers/docs/6.5.0SP1.update/com.qnx.doc.neutrino_lib_ref/s/spawn.html)

The [Chromium recursive deletion patch](patches/chromium/150-bb10-file-deletion.patch) uses the same helper to traverse directories on BB10. The helper changes its own working directory using open directory descriptors and removes symbolic links without descending into their targets. The helper cross-compiles for ARMv7. The traversal checks ran on macOS and still need Passport verification. [QNX fchdir reference](https://www.qnx.com/developers/docs/6.5.0SP1.update/com.qnx.doc.neutrino_lib_ref/f/fchdir.html)

The [Chromium 150 audio patch](patches/chromium/150-bb10-audio.patch) uses Berry's OpenAL playback and QNX Sound Architecture capture. The package includes the QSA library required by the capture backend and declares the BB10 microphone permission. Playback, capture, and routing still need a Passport run.

The [Screen window patch](patches/chromium/150-bb10-screen-window-controls.patch) routes keyboard and touch events to their Screen window and connects Electron's `prevent-display-sleep` requests to the QNX window idle property. It applies the request to new windows and restores normal idle handling after the last lock is released. The [Electron window patch](patches/electron/43-bb10-native-window-controls.patch) connects modal input blocking, window stacking, and pointer passthrough to the BB10 window backend. These behaviors still need a Passport run. [QNX Screen properties](https://www.qnx.com/developers/docs/6.5.0SP1.update/com.qnx.doc.screen/topic/screen_8h_1Screen_Property_Types.html)

The Screen backend creates one application window to own the Navigator group, then joins each Electron window to that group as a child. Chromium gets activation changes from Navigator's foreground state and Screen's group keyboard focus. The backend maps logical Chromium bounds to panel pixels and resizes each window's presentation surface. It saves normal bounds for restore and preserves the prior maximize state when leaving fullscreen. The bounds and state code cross-compiled for ARMv7/QNX and passed host checks for panel scaling, restoration, and resize failures. It still needs a Passport run. [QNX Screen window positioning](https://www.qnx.com/developers/docs/6.6.0.update/com.qnx.doc.screen/topic/manual/cscreen_window_position.html)

The [EGL startup patch](patches/chromium/150-bb10-egl-startup.patch) opens the Screen connection before Chromium initializes the EGL display and loads the Passport's native EGL and GLES libraries in dependency order. [QNX EGL initialization](https://www.qnx.com/developers/docs/6.6.0.update/com.qnx.doc.screen/topic/manual/tscreen_rendering_text.html)

The [Viz presentation patch](patches/chromium/150-bb10-viz-screen-presentation.patch) sends each browser window's Screen group to Viz. Viz joins that group with an embedded Screen window that owns EGL or software rendering buffers. The browser handles the Screen creation event to set the embedded window's placement and visibility. Both rendering paths still need a full build and a Passport run. [QNX window groups](https://www.qnx.com/developers/docs/6.6.0.update/com.qnx.doc.screen/topic/screen_create_window_group.html), [QNX window property permissions](https://www.qnx.com/developers/docs/6.6.0.update/com.qnx.doc.screen/topic/manual/cscreen_window_properties.html)

The [Ozone lifecycle patch](patches/chromium/150-bb10-ozone-lifecycle.patch) creates the Screen window manager and surface factory when Chromium constructs the platform. This removes competing lazy initialization from the UI and GPU paths. Shutdown unregisters BPS events before destroying the UI's Screen context.

## Runtime probes

Build the QNX Screen and EGL probe with the adjacent macOS-hosted cross-toolchain:

```sh
mkdir -p out
tc=../cloud-projects/bb10-toolchain-arm64/out14-mac/bin/arm-unknown-nto-qnx8.0.0eabi
"$tc-gcc" -std=c11 -D_QNX_SOURCE -Wall -Wextra -Werror \
  probe/screen.c -lscreen -lEGL -o out/screen-probe
"$tc-readelf" -h -d out/screen-probe
```

On the Passport, the probe prints `BB10_SCREEN_EGL_OK` when both QNX Screen and the EGL display initialize.

The [Electron shell patch](patches/electron/bb10-shell-platform.patch) routes external URLs and file opens through BB10 Navigator and plays the system notification sound for `shell.beep()`. Reveal in folder asks Navigator to open the parent directory. The application Trash keeps the moved item and a record of its original location under `$HOME/.local/share/Trash`. Moves use a filesystem rename and report an error when the destination is on another volume. The shell source cross-compiled for Electron 28 and 43. Navigator handling, file manager behavior, and the supported URL schemes still need device tests. [BlackBerry invocation example](https://developer.blackberry.com/files/webcasts/native_webcast.pdf#page=6) · [Trash specification](https://specifications.freedesktop.org/trash/latest/)

The [Credential Manager probe](probe/credential-store.c) tests a possible backend for Electron's `safeStorage`. It creates an application-owned credential with a fixed test value, reopens it from an opaque handle, compares the returned value, and deletes the entry. It writes operation status codes to `$HOME/bb10-credential-store.log` and prints `BB10_CREDENTIAL_STORE_OK` when all operations succeed. The probe cross-linked for ARMv7/QNX and is packaged as `out/ElectronCredentialStoreProbe.bar`. Service access from a development-mode BAR still needs a Passport run. [BlackBerry 10 Native SDK release notes](https://docs.waitberry.com/native/downloads/releasenotes.html)

To rebuild the BAR, use the cross-toolchain defined above.

```sh
mkdir -p out/stage-credential-store-probe
"$tc-gcc" -std=c11 -D_QNX_SOURCE -Wall -Wextra -Werror -O2 \
  probe/credential-store.c -lcredential -lpps \
  -o out/stage-credential-store-probe/credential-store-probe
python3 build/package-bb10.py out/stage-credential-store-probe \
  out/ElectronCredentialStoreProbe.bar --entry credential-store-probe \
  --id org.codeoss.bb10.credentialprobe --name 'Electron Credential Store Probe' \
  --version 1.0.0 --author 'Code OSS BB10' \
  --permission access_shared --permission access_internet
```

The [Crashpad process reader](patches/chromium/bb10-crashpad-reader.patch) reads process and thread records, memory maps, and ARM integer and VFP registers through BB10 procfs. Threads without a floating-point context still return their integer registers. Chromium 150 builds the reader with the [QNX Crashpad utilities and local crash database](patches/chromium/150-bb10-crashpad-platform.patch). The [ARMv7 reader probe](probe/crashpad-qnx.cc) checks those operations and compares a known value in its stopped child's VFP registers. The device test is packaged as `out/ElectronCrashpadReaderProbe.bar`. A successful Passport run writes `BB10_CRASHPAD_PROCESS_READER_OK` to `$HOME/bb10-crashpad-reader.log`. Errors go to `$HOME/bb10-crashpad-reader-errors.log`. [QNX procfs documentation](https://qnx.com/developers/docs/6.6.0_anm11_wf10/com.qnx.doc.neutrino.prog/topic/process_proc_filesystem.html)

The [ARM context capture patch](patches/chromium/150-bb10-crashpad-arm-capture.patch) saves the calling thread's integer and VFP registers in the BB10 SDK's `mcontext_t` layout. ARM emulation verified the capture in ARM and Thumb code, including returns between instruction sets. The reader probe now also checks the local stack pointer, return address, and a known VFP value on the Passport.

The [QNX thread snapshot](patches/chromium/150-bb10-crashpad-thread-snapshot.patch) gives Crashpad its standard register and stack interfaces for a stopped thread. It records the thread name, priority, and TLS address and bounds stack reads by both the thread's allocation and the readable memory mapping. The snapshot sources cross-compiled with Chromium's ARMv7 settings. The reader probe also checks the name of its stopped child thread. [QNX thread information](https://www.qnx.com/developers/docs/6.5.0SP1.update/com.qnx.doc.neutrino_cookbook/s3_procfs.html)

The [QNX process snapshot](patches/chromium/150-bb10-crashpad-process-snapshot.patch) assembles threads, process times, address ranges, system information, and ELF modules for the minidump writer. When supplied with a signal frame, it uses the faulting thread's original registers for the exception stream and stack snapshot. The writer uses the established generic Unix platform identifier and keeps the QNX release in the system build string. [Breakpad minidump format](https://chromium.googlesource.com/breakpad/breakpad/+/master/src/google_breakpad/common/minidump_format.h)

The [QNX minidump capture target](patches/chromium/150-bb10-crashpad-minidump-capture.patch) stops the target with procfs, records the minidump in the local database, and resumes the target. Its diagnostic raises a signal in a child, writes a report, and reads it back to check the process ID, signal, and saved ARM registers. The diagnostic and the production crash handler both linked as ARMv7/QNX executables with the [minidump platform patch](patches/chromium/150-bb10-crashpad-minidump-platform.patch) and [link dependency patch](patches/chromium/150-bb10-crashpad-link-deps.patch). They still need a Passport run. [QNX process control](https://www.qnx.com/developers/docs/6.5.0SP1.update/com.qnx.doc.neutrino_prog/process.html)

The [Chromium crash startup patch](patches/chromium/150-bb10-crashpad-startup.patch) starts `bin/crashpad_handler_qnx` as a separate process and sends saved signal frames through QNX native messages. The worker checks the local sender's process and thread IDs from the kernel. The [Electron crash-reporter patch](patches/electron/43-bb10-crashpad-startup.patch) enables this path when `crashReporter.start()` is called and passes the database path to newly launched Electron child processes. [QNX message passing](https://www.qnx.com/developers/docs/6.5.0SP1.update/com.qnx.doc.neutrino_lib_ref/m/msgsend.html)

The [Crashpad uploader patch](patches/chromium/150-bb10-crashpad-upload.patch) lets the browser's handler scan the shared report database and honor Electron's upload URL, consent, rate limiting, and compression settings. HTTPS uses the CA bundle packaged in the runtime and verifies the server's identity. Electron staging can take the bundle from the bundled Git runtime or from `--crashpad-ca`. Report capture and upload still need Passport verification.

The [sandbox capability probe](probe/sandbox.c) runs a diagnostic child with the same BAR permissions as the Code - OSS bootstrap app. The child checks whether BB10 lets it lock out `spawn()` and `fork()` and change its filesystem root. It tests a temporary file before and after the root change, reads the file again through the mapped descriptor, and checks whether IPv4 socket creation remains available. The program writes each result and its error code to `$HOME/bb10-sandbox-probe.log`. The output measures individual OS controls. Chromium renderer isolation still requires a policy and a Passport test. [QNX process manager abilities](https://qnx.com/developers/docs/6.6.0_anm11_wf10/com.qnx.doc.neutrino.lib_ref/topic/p/procmgr_ability.html) · [QNX chroot documentation](https://www.qnx.com/developers/docs/6.5.0SP1/neutrino/lib_ref/c/chroot.html)

```sh
mkdir -p out/stage-sandbox-probe
"$tc-gcc" -std=c11 -D_QNX_SOURCE -Wall -Wextra -Werror -O2 \
  probe/sandbox.c -lsocket -o out/stage-sandbox-probe/sandbox-probe
python3 build/package-bb10.py out/stage-sandbox-probe out/ElectronSandboxProbe.bar \
  --entry sandbox-probe --id org.codeoss.bb10.sandboxprobe \
  --name 'Electron Sandbox Probe' --version 1.0.0 --author 'Code OSS BB10' \
  --permission access_shared --permission access_internet
```

The [libuv patch](patches/libuv/bb10-compat.patch) lets libuv 1.44.2 cross-build against the BB10 SDK. It handles the errno alias, older system page layout, and unavailable process APIs. Process priority and resident memory queries return `UV_ENOSYS` when the required APIs are absent. A full port still needs working implementations for those queries.

```sh
# Apply patches/libuv/bb10-compat.patch to a clean libuv v1.44.2 checkout first.
cmake -S .work/libuv -B out/libuv -G Ninja \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_SYSTEM_NAME=QNX \
  -DCMAKE_SYSTEM_PROCESSOR=armv7 -DCMAKE_C_COMPILER="$PWD/$tc-gcc" \
  -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF
cmake --build out/libuv --target uv_a
"$tc-gcc" -std=c11 -D_QNX_SOURCE -Wall -Wextra -Werror \
  -I.work/libuv/include probe/libuv.c out/libuv/libuv_a.a -lsocket -o out/libuv-probe
```

On the Passport, the libuv probe prints `BB10_LIBUV_TIMER_OK` after the timer and event loop have run.

The Electron probe loads a local HTML file, starts a renderer with context isolation and sandboxing, and calls the Node-powered main process over preload IPC. It prints `ELECTRON_BB10_IPC_OK` with the runtime versions and main-process memory. Pass `--bb10-smoke` for a hidden window that exits after reporting. Launch without that flag to check keyboard input. The textarea shows the text BB10 produces. The last event displays the physical key code and modifiers. For example, check that a letter retains the same `Key` code on press and release with and without Shift. The [Chromium keyboard patch](patches/chromium/bb10-physical-keyboard.patch) uses the Screen scan code when available and retains Berry’s symbol-based mapping as the fallback. [QNX Screen keyboard events](https://qnx.com/developers/docs/7.0.0/com.qnx.doc.screen/topic/manual/cscreen_input-events.html)

```sh
.work/host-electron/Electron.app/Contents/MacOS/Electron probe/main.cjs --bb10-smoke
```

The [physical keyboard patch](patches/chromium/bb10-physical-keyboard.patch) lets both Chromium ports dispatch Screen's function keys, modifier keys, keypad Enter, and other action keys. It uses USB scan codes to recover action keys when Screen does not provide a recognized symbol and carries repeat and lock states into Chromium events. It handles AltGr separately and uses a valid key cap to recover Ctrl shortcuts that Screen delivers as ASCII control bytes. The keyboard probe shows the translated key, physical code, modifiers, and repeat state. [QNX Screen event properties](https://www.qnx.com/developers/docs/6.6.0.update/com.qnx.doc.screen/topic/manual/screen_event_property_types.html)

The Electron smoke probe checks the preload's reported sandbox and context-isolation state, rejects access to the Node filesystem module, and checks for Node globals in the page. It passed on macOS with stock Electron 28.2.0 and rejected a host run with the renderer sandbox disabled. The Screen and libuv probes cross-linked for ARM32/QNX. The Passport still needs to run the probes and verify kernel-enforced renderer isolation, physical keyboard input, and memory use.

</details>

## License

The original BlackBerry 10 port code and patches are available under the [MIT License](LICENSE). Upstream code and bundled components retain their own licenses and copyright notices. Both the Electron runtime archive and Code BAR include the port license at `native/runtime/LICENSE.bb10`.

## Credits

Special thanks to **sw7ft** for [Berry Browser’s Chromium port](https://github.com/sw7ft/chromium-for-bb10). Electron 28 on BlackBerry 10 builds on that Chromium 120 tree, including its QNX Screen graphics backend and its BB10 patches for V8 and Skia.

Several other community projects made this port possible.

- **luka-dev** provided the [QNX ARMv7 Rust target and standard library patches](https://github.com/luka-dev/qnx65-armv7-toolchain/tree/baa45224f18ae6b13c2e9c77c6663bb8181eb6a1/rust) used to build ripgrep for workspace search.
- **BerryFarm** developed [Berry Much OS](https://github.com/BerryFarm/berrymuch). **sw7ft** continued that work with [BerryCore](https://github.com/sw7ft/BerryCore), whose command-line tools Code can use through its optional terminal profile.

[CyberBerry](https://www.patreon.com/cw/CyberBerry)’s VNC client inspired Code’s on-screen modifier keys, and its Android compatibility work informed how Code reads gestures from the Passport’s touch-sensitive keyboard. Its GCC 14.3.0 cross-toolchain compiles Electron and the native BB10 helpers.

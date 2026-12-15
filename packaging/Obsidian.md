# Obsidian for BlackBerry 10

Unofficial development build for a rooted BlackBerry Passport running BB10 10.3.1 or later. It pairs [Obsidian desktop 1.5.12](https://github.com/obsidianmd/obsidian-releases/releases/tag/v1.5.12) with the ARMv7 QNX Electron 28.2.0 runtime.

On Passport, Chromium renders at 1440 × 1440 with a 2× scale to preserve the 720 × 720 layout. The Classic keeps its native 720 × 720 resolution.

## Build on macOS

Use Node.js with npm, Python 3.9+, Docker and the same BlackBerry toolchain and NDK image as the Electron build. From the repository root, build the Electron runtime with the BB10 native panel, portrait, keypad, input health, frame recovery, frame limit, partial copy and surface acknowledgement patches. Run the first command if the [runtime archive](../README.md#electron-28-runtime) is missing or predates those patches.

```sh
build/package-electron28.sh --runtime-only
build/package-obsidian.sh
shasum -a 256 -c out/Obsidian.bar.sha256
```

Set `BB10_OBSIDIAN_RUNTIME` to the path of a compatible Electron runtime archive to rebuild against that specific runtime.

The default build ID is 23. Increment `BUILD_ID` for subsequent device updates. The build downloads and checksums the Linux release in ignored `.work/obsidian/`, applies the [bootstrap patch](../patches/obsidian/1.5.12-bb10.patch) and [removes the desktop updater](../build/remove-obsidian-updater.py), and packages the modified editor archive and original remote bridge. The Linux executable and native add-ons are excluded. Keep the upstream files and generated BAR out of Git.

## Try it on a Passport

Run `build/deploy-obsidian.sh` from the project root with the Passport tunnel on port 6666. This uses `out/passport-ssh.sh` and the adjacent `../cloud-projects/bb10-dev-guide/barinstall.sh`. For LAN deployment or live monitoring, set `BB10_OBSIDIAN_SSH` to a trusted SSH wrapper for the device. After a confirmed install it removes verified Obsidian staging BARs up through the installed version, keeping the installer’s current package. It then launches the app and checks for a visible frame. Grant shared file access. Obsidian opens in portrait orientation. Start with a test vault and keep backups. The BB10 runtime lacks Chromium's renderer sandbox. Only open trusted vaults and enable plugins you trust.

On first launch the app tries to create Documents/Obsidian in shared storage. If it already exists or creation fails, use **Open folder as vault** to select a writable folder. Settings and logs live under `$HOME/obsidian` in the application sandbox. The BAR requests Internet access for the built-in Sync plugin. No remote vault is selected by the port. Install a new BAR to upgrade Obsidian. The desktop updater, its settings and its notifications are removed. Native font discovery, creation-time overrides and Windows transparency are omitted.

Create a note, type a link such as `[[Passport]]`, follow it and enter text. Minimize and restore, close the app and reopen it. Check both notes in File Manager and verify keyboard input, scrolling and the folder picker on the device.

## Cloud notes

Back up your notes first. Use one sync method per vault to avoid conflicting edits. Use separate folders in Documents for different services.

### Obsidian Sync on the phone

With a paid Obsidian Sync account, sign in under **Settings → General**, turn on **Sync** in **Core plugins**, then select **Sync → Remote vault → Choose**. Choose an existing remote vault and review what will sync before starting. Start in an empty local vault when downloading existing notes. Leave community plugins and plugin settings out of sync. See the [official setup instructions](https://obsidian.md/help/sync/setup). This version's authenticated sync on QNX still needs verification.

### Community sync plugins

For other providers, use **Settings → Community plugins → Turn on community plugins → Browse** in a test vault. [Remotely Save](https://github.com/remotely-save/remotely-save) 0.5.25 displayed Dropbox, OneDrive and WebDAV options in a temporary desktop test of this package. Account authorization and transfers remain unverified on BB10. Check plugin compatibility with Obsidian 1.5.12 and back up your vault before syncing.

## Appearance

The macOS build uses Swift and Core Graphics to place the original Obsidian icon on the text-free background in `ports/obsidian-1.5.12/splash.png` at 1440 and 720 pixels. Base color scheme offers Dark (default) and Light. Vaults set to follow the system on another device use Dark on BB10. Opening the vault leaves the saved preference intact.

Tap **?** or use **Open help** in the command palette to see the in-app quick guide and documentation links.

## Control strip

Use the bottom strip for Ctrl, Alt, Shift, Tab, Esc and navigation keys. Tap a modifier and then a keyboard key to send a shortcut. Swipe the strip sideways to reach additional keys.

Tap the keyboard icon to switch to mouse mode. Slide one finger over the Passport keyboard to move the pointer. Tap with one finger to click or two fingers to right-click. Slide two fingers to scroll. To drag, tap the left-button icon at the end of the strip, move the pointer, then tap it again to release. Tap the mouse icon to return to keyboard mode. The strip and editor reposition together after the on-screen keyboard settles.

The port uses Code’s QNX IPC recovery and input observer. The focused window also requests a frame every two seconds so a missed input event cannot prevent the check. If a frame remains pending across three responsive timer ticks in a visible window, Electron recreates the rendering surface without reloading the vault. Diagnostic logs record press counts, frame counts and timing, with no typed characters or pointer coordinates.

## Community plugins

The Browse window shows 16 plugins per page. Search and sorting use the whole directory. The directory and download statistics come directly from the upstream sources. If statistics are unavailable, the directory still opens without download counts.

## Host regression test

With the repository's macOS Electron 28.2.0 installed at `.work/host-electron/Electron.app`, run `build/check-obsidian.sh`. It extracts the app from the BAR into a temporary home, writes a note through the Obsidian editor, reopens it after restarting, and verifies that a fresh profile shows the picker for an existing vault. It also checks strip shortcuts, mouse mode, the drag latch, the keyboard inset, and mouse and touch selection in the Appearance dropdown. This test does not exercise QNX, BB10 permissions or physical input.

With the patched Chromium checkout available, run `python3 build/check-obsidian-render.py`, `python3 build/check-obsidian-input.py`, `python3 build/check-pointer-target.py` and `python3 build/check-keyboard-insets.py` to exercise keyboard focus, interrupted touch sequences and layout with simulated BB10 events. On the Passport, use `build/watch-obsidian.sh` while alternating between Settings and the editor. Verify that tapping a text field brings up the keyboard, that dismissing it restores the full editor and that touch still works after minimizing mid-gesture.

The catalog regression uses synthetic entries by default. To test a directory snapshot, set `BB10_TEST_CATALOG` to an absolute directory containing `community-plugins.json` and `community-plugin-stats.json` before running `build/check-obsidian.sh`. The test uses a temporary profile, switches pages and searches for a fixture appended to the directory. It does not install plugins.

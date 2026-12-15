# Desktop apps on BlackBerry 10

**Code** edits projects. **Obsidian** organizes notes. Each app bundles its own copy of the same Electron port, so either can run offline on a BlackBerry Passport.

![Code and Obsidian each use Electron 28.2.0. Chromium draws the interface, Node.js handles local files, and the QNX port connects both apps to BlackBerry 10.](architecture.svg)

## From a swipe to the screen

1. **Input** — The QNX adapter maps a swipe on the Passport’s touch-sensitive keyboard to pointer movement, scrolling, or caret movement.
2. **Rendering** — Chromium lays out the interface at 720 × 720 and draws at 2× scale. Text stays sharp at 1440 × 1440 without shrinking the controls.
3. **Display** — Obsidian tracks changes for each screen buffer. A blinking caret can update a small area while QNX presents the complete frame.

## When Code connects over SSH

The editor stays on the phone. The remote host runs the project terminal, workspace extensions, and build tools. Obsidian can keep working with local Markdown files throughout.

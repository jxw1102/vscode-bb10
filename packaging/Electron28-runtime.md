# Electron 28.2.0 for BlackBerry 10

Development runtime for ARMv7 QNX. The launcher, Electron binary, shared libraries, Chromium assets, native helpers and licenses are under `native/`. Code and user settings are packaged separately.

Only run trusted applications and content. This port uses the BlackBerry application sandbox. The Chromium renderer sandbox is unavailable and the launcher passes `--no-sandbox`. Native Node modules require ARMv7 QNX builds compatible with this Electron version.

The original BB10 port code is MIT licensed. See [LICENSE.bb10](native/runtime/LICENSE.bb10). Keep the upstream license files with the runtime when distributing an application.

## Package an app

1. Copy your Electron app into `native/runtime/resources/app/` with its `package.json` and main script. Alternatively place a packaged `app.asar` and its unpacked dependencies in `native/runtime/resources/`.
2. Optionally add an 86×86 PNG as `native/icon.png`.
3. With Python 3.9 or later and Docker running, change the example metadata below and run the command from this directory. The script uses the BB10 NDK image `delaya73/bbndk:latest` by default. Set `BB10_NDK_IMAGE` to use a local equivalent.

```sh
python3 package-bb10.py native MyApp.bar --id org.example.myapp \
  --name MyApp --author Example --version 1.0.0 --build-id 1
```

Add `--permission access_internet` for network access. The resulting BAR uses development mode. Keep the executable bits on `native/launcher` and `native/runtime/electron`. Runtime API coverage and physical device testing are incomplete.

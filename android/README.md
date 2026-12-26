# SJP Entertainment Android apps

Two Android variants are built from the same hosted SJP Entertainment site:

- Mobile: standard Android launcher.
- TV: Android TV / Google TV Leanback launcher category; touchscreen is optional.

Both currently load https://sjpentertainment.github.io/ in an online WebView. Internet access is required.

## Build
Run the GitHub Actions workflow **Build SJP Entertainment Android Apps** manually, or push changes under android/. Download the workflow artifact `sjp-entertainment-android-apks`.

The workflow currently produces debug APKs for device testing. Public Play Store distribution requires a signed release build, store listing assets, privacy/data-safety declarations, and testing on physical Android and Android TV devices.

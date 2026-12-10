# Android recovery checklist

Freeze original UI and APK. Do not replace production with debug builds.

- [x] Development branch and initial successful compiler run
- [ ] Verify isolated test APK compilation and installation
- [ ] Restore original PNGs, launcher and web manifest
- [ ] Compare original assets and behavior
- [ ] Verify local persistence, backup, restore, import/export and Drive backup
- [ ] Establish stable release signing and migration
- [ ] Investigate prior record recovery
- [ ] Implement PC-03 permissions, radio identification, read, backup, edit and verified write
- [ ] Implement supported telemetry AutoFill, timestamps, speech, comments, separate services, repeater entry, search and reports
- [ ] Physical radio and phone testing
- [ ] Synchronize Drive and GitHub; archive and approve stable release

Original native wrapper and signing key unavailable. USB enumeration is not radio programming. Do not uninstall existing app to test.

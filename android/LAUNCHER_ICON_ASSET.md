# Approved launcher icon — Eight North HamLog

Source artwork: **HamLog Radio Tower Emblem.png**, approved Rev 1.0.

Archived master artwork in 8N HamLog Drive:
https://drive.google.com/file/d/1_bSs5ZffKvjJDI6g6wS7XPxtlILexuBt/view

The Android app icon must use the exact approved artwork (silver tower, red RF waves, EIGHT NORTH/HamLog lettering, gold bordered black badge). No generic Android robot or placeholder launcher icon is permitted.

Implementation:
- Manifest sets android:icon and android:roundIcon to @mipmap/ic_launcher.
- res/mipmap-{mdpi,hdpi,xhdpi,xxhdpi,xxxhdpi}/ic_launcher.png include intact legacy versions.
- res/mipmap-anydpi-v26/ic_launcher.xml uses the padded approved artwork as an adaptive foreground, plus a dark-maroon background.
- Test and release variants share the same icon resources.
- Retain these files in all future Android builds and revisions.

Build validation: inspect final APK for icon resources and check the app launcher on-device after installation.

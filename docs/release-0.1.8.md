Fixes for Android phones. On Windows and Linux this version works the same as 0.1.7, so you do not need to update there.

**Fixed on Android phones**
- **The browser opens by itself** when you start the app. If Android does not allow it, the app shows how to open the address yourself
- **Blender starts in Termux.** In 0.1.7 it was installed but could not run. It is still experimental: it has opened and drawn a small test model on a phone, not a whole car yet

**Install or update on a phone**

1. Install **Termux** from [F-Droid](https://f-droid.org/packages/com.termux/) or its [GitHub page](https://github.com/termux/termux-app/releases).
2. Paste this into Termux, and allow it to use your files when Android asks:

```
curl -L https://github.com/sxdot/car-mod-maker/releases/download/v0.1.8/car-mod-maker-0.1.8-termux.tar.gz | tar xz
bash car-mod-maker/install.sh
```

3. Start it with `car-mod-maker`. Keep Termux running, and press **Quit** in the app when you are done.

New cars from 3D models need Blender: `bash car-mod-maker/install.sh --blender` installs it, and repairs the one from 0.1.7. It takes about 1 GB.

**On a computer**
- **Windows:** unpack the ZIP and open `car-mod-maker.exe`. Windows may warn about an unknown publisher, because the program is not signed.
- **Linux:** unpack the archive and start `car-mod-maker` in its folder.

New here? The [beginner's guide](https://github.com/sxdot/car-mod-maker/blob/main/docs/beginners-guide.md) makes one car from start to finish. What you can change in finished mods is in the [0.1.7 notes](https://github.com/sxdot/car-mod-maker/releases/tag/v0.1.7).

**Good to know**
- This is an early version. Changed mods have not been driven in the game yet: try yours before you share it, and keep the old ZIP.
- Only share a car if its maker allows it.

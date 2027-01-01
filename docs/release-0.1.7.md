You can now change almost everything about a car mod that is already made, even if it was not made with this app.

**Finished mods**
- **Details:** name, price, dealer page and pictures, sizes, weight, engine, torque curve, gears, tyres, donor car and paints
- **Materials, lamps, exhaust pipes and smoke:** on the car in 3D
- **JPEG textures to PNG:** one button. The games show JPEG textures as plain white
- What you do not change stays as it was, and each car can go back to how it came

**New cars and finished mods**
- **Engine type:** V6, flat-4, W16, 1 to 4 rotors and more, with valves, displacement and breathing. These are the words the menus show: power, torque and the engine sound decide how it drives and sounds
- **Parts (GT4 R-Spec 1.2.0 or newer):** choose what the car is sold with and what the tune shop sells, with prices. NA tuning, turbo and supercharger go together in any mix
- **Suspension settings (GT4):** springs, ride height, camber, toe, anti-roll bars and dampers
- **Tyre sizes** front and rear are checked as you type them

**On an Android phone (new, experimental)**

1. Install **Termux** from [F-Droid](https://f-droid.org/packages/com.termux/) or its [GitHub page](https://github.com/termux/termux-app/releases).
2. Paste this into Termux, and allow it to use your files when Android asks:

```
curl -L https://github.com/sxdot/car-mod-maker/releases/download/v0.1.7/car-mod-maker-0.1.7-termux.tar.gz | tar xz
bash car-mod-maker/install.sh
```

3. Start it with `car-mod-maker`. It opens in the phone's browser. Keep Termux running, and press **Quit** in the app when you are done.

Finished mods are copied to **Download/CarModMaker**. Changing finished mods works in full, but the lists of donor cars and engine
sounds need the game tools, which a phone does not have: type a donor's label yourself. New cars from 3D models need Blender.
`bash car-mod-maker/install.sh --blender` installs it in a small Linux of its own. That is experimental, slow, and takes about 1 GB.

New here? The [beginner's guide](https://github.com/sxdot/car-mod-maker/blob/main/docs/beginners-guide.md) makes one car from start to finish.

**To make a new car you also need** Blender 4.2 or newer, GT3 Revisited and GT4 Revisited, and your own disc images of both games.

**Start it**
- **Windows:** unpack the ZIP and open `car-mod-maker.exe`. Windows may warn about an unknown publisher, because the program is not signed.
- **Linux:** unpack the archive and start `car-mod-maker` in its folder.

**Good to know**
- This is an early version. Changed mods have not been driven in the game yet: try yours before you share it, and keep the old ZIP.
- The shape of a finished mod's 3D model cannot be changed. Start a new car for that.
- GT3 Revisited has no settings for parts and suspension.
- Only share a car if its maker allows it.

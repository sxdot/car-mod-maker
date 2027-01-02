# Car Mod Maker

Make a car mod for **GT3 Revisited** and **GT4 Revisited** from a 3D model, by pointing and clicking. It uses no AI and
needs the internet only for uploading. You choose the wheels, paint and lamps on the car in a 3D view, fill in the real
car's figures, and get one ZIP for each game.

> Early version (0.1). Always look at the finished car in the game before you share it.

**New here?** The [beginner's guide](https://github.com/sxdot/car-mod-maker/blob/main/docs/beginners-guide.md) makes one car from
start to finish, with a picture of every step.

## What you need

- **Blender 4.2 or newer** ([blender.org](https://www.blender.org)). It runs in the background: you never have to open it.
- **`gt3tool`** and **`gt4tool`**, in the `bin` folder of a current GT3 Revisited and GT4 Revisited.
- Your own **Gran Turismo 3** and **Gran Turismo 4** disc images. They supply the donor cars. Nothing from them goes into a mod.
- A 3D model: `.glb`, `.gltf`, `.fbx`, `.obj`, `.dae`, `.blend`, Assetto Corsa's `.kn5`, or a `.zip` with one inside.
  For `.kn5`, first add the *KN5 Tools* extension in Blender (Edit > Preferences > Get Extensions).

## Start it

Download the app for Windows or Linux from the [releases page](https://github.com/sxdot/car-mod-maker/releases), unpack
it and start `car-mod-maker` in its folder. It needs no Python. Windows may warn about an unknown publisher, because the
program is not signed.

Or run it from this source, with Python 3.11 or newer:

```bash
python3 -m pip install -r requirements.txt
```

```bash
python3 car-mod-maker.py
```

It opens in a window of its own (Edge or Chrome) or in your browser. Open **Settings** once and choose Blender, the tools and the discs.

## The six steps

1. **Wheels.** Check that the arrow points ahead of the nose. Mark the tyres, rims and brakes, and remove shadows and stands.
   If a wheel is one piece, click it and press **Split tyre from rim**. A slider moves the cut, and you can undo it.
   A model without wheels works too: press **This model has no wheels**, and check the stand-in wheels in the arches.
   On any car, **Add a wheel model…** puts on wheels from another 3D model, now or later.
2. **Materials.** Say what is paint, glass, chrome, lamp or plain. The app guesses from the names in the model.
3. **Details.** The real car's wheelbase (needed), weight, engine, gears, tyres and colours, and a donor car from each disc.
   Sizes you leave empty come from the model, everything else from the donor. The best matches are at the top of the list.
   The **torque curve calculator** shows the engine's curve. Drag its points, or type in a dyno sheet's torque or power.
4. **Lamps, exhaust.** Convert the body, then check the lamps the app found and add missing ones by clicking on them.
   Place the exhaust pipes the same way, one or a pair, and choose where they point.
5. **Sound, smoke** (optional). The engine sound of any car on your discs, or your own engine and exhaust loops, other sounds, and exhaust smoke. See below.
6. **Liveries, kits** (optional). Painted liveries, and body kits in the same mod. GT4 R-Spec shows them in the dealer as
   one car with paint jobs and a kit choice.
7. **Finish.** Makes the dealer pictures and both ZIPs, and checks them with the game tools. From here you can also take
   screenshots in both games and upload to gtmods.site.

Everything is saved as you go, in `CarMods` in your home folder unless you choose another place.

## On an Android phone

1. Install **Termux** from [F-Droid](https://f-droid.org/packages/com.termux/) or its [GitHub page](https://github.com/termux/termux-app/releases).
2. Paste this into Termux, and allow it to use your files when Android asks:

```
curl -L https://github.com/sxdot/car-mod-maker/releases/download/v0.1.8/car-mod-maker-0.1.8-termux.tar.gz | tar xz
bash car-mod-maker/install.sh
```

3. Start it with `car-mod-maker`. It opens in the phone's browser. Keep Termux running, and press **Quit** in the app when you are done.

Finished mods are copied to **Download/CarModMaker**. Changing finished mods works in full, but the lists of donor cars and engine
sounds need the game tools, which a phone does not have: type a donor's label yourself. New cars from 3D models need Blender.
`bash car-mod-maker/install.sh --blender` installs it in a small Linux of its own. That is experimental, slow, and takes about 1 GB.

## Changing a finished mod

**Import a mod (.zip)…** on the first page opens a car mod that is already made, with this app or without it. It needs no
Blender, and a disc only to choose donor cars and engine sounds.

- **Details:** name, price, dealer page and pictures, sizes, engine, torque curve, gears, tyre sizes, donor and paints.
- **Parts, suspension** (GT4 R-Spec): what the car comes with, what the tune shop sells and for how much, and the suspension's
  settings. NA tuning, turbo and supercharger go together in any mix.
- **Materials:** what is paint, glass, metal or a lamp. **Convert them to PNG** mends JPEG textures, which the games show white.
- **Lamps, exhaust:** move and add lamps and exhaust pipes, and give the car smoke.
- **Liveries:** paint your own, or turn separate cars with the same body into liveries of one car.

What you do not change stays as it was, also what the app does not know. Each car can go back to how it came. The new ZIP has the
name of the old one and takes its place. The shape of the 3D model cannot be changed: for that, start a new car.

## Sound and smoke

Engine and exhaust sounds are made from short recordings, each held at steady revs. End each file's name with its revs
(`exhaust_03000.wav`) or type them in. Plain WAV files up to 48 kHz work as they are. FLAC, Ogg, MP3 and other WAV files
need [ffmpeg](https://ffmpeg.org). **Make them and listen** plays the result from idle to the highest revs.

| | GT3 Revisited | GT4 Revisited | GT4 R-Spec |
|---|---|---|---|
| Engine and exhaust sound | yes | yes | yes |
| Turbo whistle, blow-off, gear whine, backfire | no | no | 1.2.0 or newer |
| Exhaust flames where you put the pipes | no | 0.3.0 or newer | yes |
| Exhaust smoke | no | no | versions that know `[exhaust_smoke]` |

Online, other players hear your engine sound only in GT4 R-Spec, or if they have the mod too.

## Screenshots and uploading

Screenshots start each game for a few seconds, with only this car as a mod. Your own mods and saves are not touched.

Uploading uses your own gtmods.site account. Your password goes only to the site and is never saved. Nothing is sent
until you press **Upload**, and a mod you upload is public. If you already have the car there, it gets a new version.

## Livery Creator (development preview)

Open **Livery Creator** in the header or from the Liveries pages to edit a GLB without changing the source. Paint colours, projected decals, racing numbers, stripes, text, layers and editable JSON projects are supported. Native texture replacement remains the original workflow. See [workspace guide and limitations](LIVERY-INTEGRATION.md).

## What it cannot do yet

- **A wheel that is one piece with the car's body** has to be cut off in Blender first. The app splits only wheels that
  are parts of their own.
- Pop-up headlamps, air brakes and extra liveries have no buttons. They work if you write them into `car.toml`
  (see [carkit/README.md](carkit/README.md)), and the app keeps them.
- The torque curve goes exactly through the peak figures you give. Between them it is an estimate.

## Projects and carkit

A project is a folder with carkit's own `car.toml`, so carkit can work on it too, and the app opens projects made with
carkit. `carmaker.json` beside it holds what was picked in the app. If you edit `car.toml` by hand, your version wins: the
app then keeps your rules and only adds to them. The first time it rewrites a hand-made `car.toml`, the original is kept
as `car.toml.before-app`, because comments are lost.

`carkit/` is a copy of the one in [car-mod-kit](https://github.com/sxdot/car-mod-kit). Copy the folder again to update it.

## For developers

| File | What it does |
|---|---|
| `carmaker/guess.py` | the first guesses: wheels, materials, front |
| `carmaker/project.py` | the project: `car.toml`, materials, lamps, what is still missing |
| `carmaker/donors.py` | the cars on the discs, best match first |
| `carmaker/jobs.py` | the long steps, through carkit and Blender |
| `carmaker/blender/split_wheels.py` | cuts one-piece wheels into tyre and rim |
| `carmaker/arches.py` | finds the wheel arches of a model without wheels |
| `carmaker/blender/own_wheels.py` | stand-in tyres, and rims from another model |
| `carmaker/looks.py` | liveries and body kits, put into the packed mods |
| `carmaker/finished.py` | a finished mod that is changed or gets liveries |
| `carmaker/inifile.py`, `lamplines.py` | the games' .ini files and lamp lines, changed without losing the rest |
| `carmaker/tuning.py` | parts, suspension and tyre sizes |
| `carmaker/glbtex.py` | the textures of a finished `.glb`, with the keys the games know them by |
| `carmaker/lampfit.py` | brings found lamps out to their glass |
| `carmaker/sounds.py`, `soundpack.py` | the engine sounds; `soundpack.py` is a copy from the R-Spec Sound Maker |
| `carmaker/curves.py` | the torque curve calculator |
| `carmaker/site.py` | uploading to gtmods.site |
| `carmaker/server.py` | the local server; only this computer can reach it, and only with the key in its address |
| `carmaker/web/` | the pages and the 3D view |

Tests (no Blender or discs needed): `python3 -m unittest discover -s tests`. GitHub builds the Linux and Windows apps
(`.github/workflows/build.yml`).

## Licences

Car Mod Maker and carkit: LGPL-3.0-or-later ([LICENSE](LICENSE), [COPYING](COPYING)). three.js and
`soundpack.py`: MIT ([licenses](licenses)).
Only share a car if its model's licence allows it, and keep its author's credit.

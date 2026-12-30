# Car Mod Maker

Make a car mod for **GT3 Revisited** and **GT4 Revisited** from a 3D model, by pointing and clicking. It uses no AI and
works without an internet connection. You choose the wheels, paint and lamps on the car in a 3D view, fill in the real
car's figures, and get one ZIP for each game.

> Early version (0.1). Always look at the finished car in the game before you share it.

## What you need

- **Blender 4.2 or newer** ([blender.org](https://www.blender.org)). It runs in the background: you never have to open it.
- **`gt3tool`** and **`gt4tool`**, in the `bin` folder of a current GT3 Revisited and GT4 Revisited.
- Your own **Gran Turismo 3** and **Gran Turismo 4** disc images. They supply the donor cars. Nothing from them goes into a mod.
- A 3D model: `.glb`, `.gltf`, `.fbx`, `.obj`, `.dae`, `.blend`, Assetto Corsa's `.kn5`, or a `.zip` with one inside.
  For `.kn5`, first add the *KN5 Tools* extension in Blender (Edit > Preferences > Get Extensions).

## Start it

With Python 3.11 or newer:

```bash
python3 -m pip install -r requirements.txt
```

```bash
python3 car-mod-maker.py
```

It opens in a window of its own (Edge or Chrome) or in your browser. The packaged app needs no Python: start
`car-mod-maker` in its folder. Open **Settings** once and choose Blender, the tools and the discs.

## The five steps

1. **Wheels.** Check that the arrow points ahead of the nose. Mark the tyres, rims and brakes, and remove shadows and stands.
2. **Materials.** Say what is paint, glass, chrome, lamp or plain. The app guesses from the names in the model.
3. **Details.** The real car's wheelbase (needed), weight, engine, gears, tyres and colours, and a donor car from each disc.
   Sizes you leave empty come from the model, everything else from the donor. The best matches are at the top of the list.
4. **Lamps.** Convert the body, then check the lamps the app found and add missing ones by clicking on them.
5. **Finish.** Makes the dealer pictures and both ZIPs, and checks them with the game tools.

Everything is saved as you go, in `CarMods` in your home folder unless you choose another place.

## What it cannot do yet

- **A model where tyre and rim are one part with one material** has to be split in Blender first. The app can only tell
  them apart by part or by material.
- Pop-up headlamps, air brakes and extra liveries have no buttons. They work if you write them into `car.toml`
  (see [carkit/README.md](carkit/README.md)), and the app keeps them.
- It takes no pictures inside the games and does not upload.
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
| `carmaker/server.py` | the local server; only this computer can reach it, and only with the key in its address |
| `carmaker/web/` | the pages and the 3D view |

Tests (no Blender or discs needed): `python3 -m unittest discover -s tests`. GitHub builds the Linux and Windows apps
(`.github/workflows/build.yml`).

## Licences

Car Mod Maker and carkit: LGPL-3.0-or-later ([LICENSE](LICENSE), [COPYING](COPYING)). three.js: MIT ([licenses](licenses)).
Only share a car if its model's licence allows it, and keep its author's credit.

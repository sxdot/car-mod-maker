# Your first car, step by step

This guide makes one car from start to finish: a 1990 Mercedes-Benz 190 E Evolution II, for both games. Follow it once
with this car, then do the same with your own.

You need no experience with 3D programs. Most of the work is clicking on the car and looking up its real figures. The
waiting is done by the computer: about ten minutes in total on an ordinary laptop, and more on a slow one.

![The finished car in GT4 Revisited](guide/finished-gt4-day.jpg)

**On this page:** [Get ready](#1-get-ready) · [Start a car](#2-start-a-car) · [Wheels](#3-wheels) ·
[Materials](#4-materials) · [Details](#5-details) · [Lamps and exhaust](#6-lamps-and-exhaust) ·
[Sound and smoke](#7-sound-and-smoke-optional) · [Finish](#8-finish) · [When something is wrong](#when-something-is-wrong)

## 1. Get ready

You need four things on your computer:

1. **Car Mod Maker** from the [releases page](https://github.com/sxdot/car-mod-maker/releases). Unpack it and start
   `car-mod-maker` in its folder. Windows may warn about an unknown publisher, because the program is not signed.
2. **Blender 4.2 or newer** from [blender.org](https://www.blender.org). You never have to open it. The app uses it in
   the background.
3. **GT3 Revisited** and **GT4 Revisited**.
4. **Your own disc images** of Gran Turismo 3 and Gran Turismo 4.

Open **Settings** at the top right and choose each file with **Browse…**. The two tools, `gt3tool` and `gt4tool`, are in
the `bin` folder of each game. Every line should say **Found** in green.

![Settings, with every program and disc found](guide/settings.jpg)

You also need a 3D model of a car. The one in this guide is free:
[Mercedes 190E EVO 1982 3D Model Free](https://sketchfab.com/3d-models/mercedes-190e-evo-1982-3d-model-free-15e5576f4b724f2db357165caed3492b)
by Betier Models. Sign in to Sketchfab, press **Download 3D Model** and take the **GLB** file.

> **Choosing your own model.** Check its licence first. *CC Attribution* (CC BY) lets you share the car if you name the
> model's author. Do not share cars made from models that were taken out of other games. A `.glb` file works best.

## 2. Start a car

Type the car's name with its year, choose the model with **Browse…**, and press **Start**. The app reads the model, which
takes a few seconds.

![A new car, with its name and model filled in](guide/new-car.jpg)

You do not have to save. Everything is kept as you go, and your car is listed here the next time.

## 3. Wheels

The games put their own tyres on the car and turn the rims, so the app has to know which parts are wheels. It marks them
by itself. You only check them:

- The **orange arrow** points ahead of the nose. If it does not, press **Turn round** or **Quarter turn**.
- The **rims are yellow**, the **tyres dark** and the **brakes purple**. The body is grey.

![The wheels are marked: yellow rims, dark tyres, purple brakes](guide/wheels.jpg)

This car is right already. If a part of yours is not, click it on the car and press what it really is, such as **Rim**.
**Also choose the same part on the other wheels** saves you doing it four times. Mark shadows, floors and stands as **Remove**.

If tyre and rim are one single piece, click the wheel and press **Split tyre from rim**.

## 4. Materials

Every colour here stands for a material. The app guesses from the names in the model, and some guesses are wrong. On this
car the grille, mirrors and door handles are red, which means *tail lamp*:

![The first guesses: the grille, mirrors and handles are wrongly red](guide/materials-first.jpg)

Click the grille and choose **Plain** under **It is**. Everything of the same material changes with it. The chosen
material is shown in orange:

![The grille's material is chosen and set to Plain](guide/materials-fix.jpg)

Change these for the Mercedes. You can also pick them from the list on the right:

| Material | Set it to | Why |
|---|---|---|
| `Car_Plastic_Detail` and `Car_Plastic_Detail_Ext_Door` | Plain | grille, mirrors, handles and seals are not lamps |
| `black` | Plain | black trim must not take the paint's colour |
| `gauge_emissive` | Plain | these are the dials inside |
| `Car_turn_light` | Glass, seen through *By its picture (soft)* | the front indicators |
| `Car_Windows_All_black` | Glass, seen through *Almost clear* | the glass over the headlamps |

**The rear glass** needs a colour, or it looks white in the game. Press **Back**. Click the red glass (or choose
`Car_backlight_glass_red` and `Car_backlight_glass_red.001` in the list) and set it to **Glass**, seen through **Dark**, with a
dark red **Colour**. Do the same with orange for `Car_backight_glass_orange`.

![The red rear glass, with its own colour](guide/lens-colour.jpg)

**The lamps behind that glass** use the same material as the headlamps, so the app shows them yellow. They must become tail
lamps, but the headlamps must not change:

1. Click each piece of rear glass and press **Hide selected**, until you see the yellow lamps bare.
2. Tick **Change one part only, not everything of the same material**.
3. Click each yellow part and set it to **Tail or brake lamp**.
4. Untick the box, and press **Show hidden** above the car.

Quick rules for your own car:

- **Paint** is only what should change with the dealer's colours.
- **Livery** is for bodies with stripes, numbers or sponsors in their picture.
- Not sure? **Plain** keeps the part as it looks in the model.

## 5. Details

Look up the real car, for example on Wikipedia or in an old brochure, and fill in what you find. Only the **wheelbase** is
always needed: the app scales the whole car by it.

![The real car's name and sizes](guide/details.jpg)

For the Mercedes:

| | |
|---|---|
| Name in the game, maker, year, country | 190 E Evolution II, Mercedes-Benz, 1990, Germany |
| Price | 68000 |
| Wheelbase, weight, weight on the front | 2665 mm, 1340 kg, 53 % |
| Length, width, height | 4487, 1706, 1361 mm |
| Front and rear track | 1451, 1451 mm |
| Power | 235 PS at 7200 rpm |
| Torque | 245 Nm at 5000 rpm |
| Highest rpm, breathing, top speed | 7700, No turbo, 250 km/h |
| Driven wheels, final drive | Rear, engine in front (FR), 3.27 |
| Gear ratios | 3.86 2.18 1.38 1.00 0.80 |
| Tyres, front and rear | 225/45R17 |

**Donor cars.** Each mod borrows the engine sound, suspension and everything you left empty from a car on the disc. Press
**Choose from the GT4 disc…** and take a car that is much like yours. The best matches are at the top. Here they are the
Mercedes itself in GT4 and the Toyota Altezza RS200 in GT3.

![Donor cars from GT4, best match first](guide/donor.jpg)

**Torque curve.** The app draws it from the power and torque figures. You can leave it as it is. If you have a dyno sheet,
open the **Torque curve calculator** and type it in, or drag the orange points.

![The torque curve calculator](guide/torque.jpg)

At the bottom, add the **paint colours** (this car has Blue-Black Metallic `#1A1C24` and Astral Silver Metallic `#A9ACB0`) and
check the **credits**. The app takes the author and licence from the model when they are in the file.

## 6. Lamps and exhaust

Press **Convert the body** and wait a few minutes. The car then has its real size, and the app shows the lamps it found.

It may say that the width or height differs from the real car. That is fine here: the mirrors and the aerial are counted. If
the *length* is far off, check the wheelbase.

**Put the lamps on the glass.** The app often places them on the reflector, behind the glass, where their glow is weak or
hidden. Choose a lamp in the list, press **Move**, and click the glass in front of it. The other side follows by itself. **Face
straight** points it ahead.

![Moving a headlamp onto its glass](guide/lamp-move.jpg)

Two headlamps and two tail lamps on each side are enough for this car. **Delete** the ones that are left over, and add a missing
one with the buttons under **Add a lamp**.

**Place the exhaust.** Press **Back**, then **Add one pipe**, and click the end of the pipe. This car has two pipes next to each
other, so do it twice. For a car with one pipe on each side, use **Add a pair**. GT4 shows flames here on hard upshifts.

![Tail lamps on the glass, and both pipes placed](guide/exhaust.jpg)

## 7. Sound and smoke (optional)

Skip this step for your first car. It then sounds like its donor.

![The Sound and smoke step](guide/sound.jpg)

Later you can add your own engine recordings here, and smoke for GT4 R-Spec. The
[main guide](../README.md#sound-and-smoke) explains what each game can play.

## 8. Finish

Press **Make the mods**. The app takes the dealer pictures, packs one ZIP for each game, and checks both with the games' own
tools. You want to see **Both game tools accept the mods**.

![The finished mods and their pictures from the games](guide/finish.jpg)

Now press **Take screenshots**. The app starts each game for a few seconds, by day and at night. Look at all eight:

| | |
|---|---|
| ![GT3 by day](guide/finished-gt3-day.jpg) | ![GT3 at night](guide/finished-gt3-night.jpg) |
| ![GT4 from behind](guide/finished-gt4-rear.jpg) | ![GT4 at night](guide/finished-gt4-night.jpg) |

- Do the wheels sit in the arches, with nothing missing?
- Is the paint only where it should be?
- Do the lamps glow at night, front and rear?

If something is off, go back to its step, change it, and press **Make them again**. After a change to wheels or materials, the
Lamps step asks you to convert again. Your lamps and pipes stay where they are.

**Play it.** Press **Open their folder**. In the game, open **Settings**, then **Mods**, and add the ZIP, or use GT Mod Manager.

**Share it.** Press **Upload to gtmods.site…** and sign in with your own account. Everyone can download
it once it is published, so drive the car first. Please do not upload the Mercedes from this guide, or the site fills up with
copies of it.

## When something is wrong

| What you see | What to do |
|---|---|
| The car is tiny, huge or too long | Details: check the wheelbase, in millimetres. |
| The car drives backwards | Wheels: **Turn round**, then convert again. |
| The game shows the donor's wheels | Wheels: no rim is marked. Click a rim and press **Rim**. |
| The wheels are doubled, or a tyre does not turn | Wheels: a wheel part is still marked as body. |
| The whole car, trim included, changes colour | Materials: something is Paint that should be Plain. |
| The car never changes colour | Materials: set the body's material to **Paint**. If its colour is in its picture, tick **Leave out its picture**. |
| Windows are solid, or the grille has no holes | Materials: set the glass to **Glass**. For the grille, choose seen through **By its picture (holes, grilles)**. |
| Lamps do not glow, or only from one side | Lamps: move them onto the glass and press **Face straight**. |
| Lamps look white by day | Materials: give their glass a colour. |
| GT4 does not take pictures | Settings: GT4 Revisited needs the original disc, GT4 R-Spec needs a Spec II disc. |
| A step stops with an error | Press **Messages** at the bottom. The last lines say what went wrong. |

Still stuck? [Open an issue](https://github.com/sxdot/car-mod-maker/issues) with a picture of the screen and those last lines.

---

The example car is based on "[Mercedes 190E EVO 1982 3D Model Free](https://sketchfab.com/3d-models/mercedes-190e-evo-1982-3d-model-free-15e5576f4b724f2db357165caed3492b)"
by [Betier Models](https://sketchfab.com/betier), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). It was
converted for the games. Mercedes-Benz is a trademark of Mercedes-Benz Group AG. This is a fan project and is not connected to
Mercedes-Benz, Sony or Polyphony Digital.

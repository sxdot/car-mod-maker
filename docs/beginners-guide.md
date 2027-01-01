# Your first car, step by step

This guide makes one car from start to finish: a 1990 Mercedes-Benz 190 E Evolution II, for both games. Follow it once
with this car, then do the same with your own.

You need no experience with 3D programs. Most of the work is clicking on the car and looking up its real figures. The
waiting is done by the computer: about ten minutes in total on an ordinary laptop, and more on a slow one.

![The finished car in GT4 Revisited](guide/finished-gt4-day.jpg)

**On this page:** [Get ready](#1-get-ready) · [Start a car](#2-start-a-car) · [Wheels](#3-wheels) ·
[Materials](#4-materials) · [Details](#5-details) · [Lamps and exhaust](#6-lamps-and-exhaust) ·
[Sound and smoke](#7-sound-and-smoke-optional) · [Liveries and body kits](#8-liveries-and-body-kits-optional) · [Finish](#9-finish) · [When something is wrong](#when-something-is-wrong)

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

**Your model has no wheels?** Press **This model has no wheels**. The app puts plain stand-in wheels into the wheel arches. Press
**Look from the side** and check that each one sits in the middle of its arch. If not, move the sliders. Take care with the front
and rear sliders, because the distance between the axles sets the size of the whole car. The Mercedes does not need this.

**You want other wheels?** Press **Add a wheel model…** and choose a 3D model of one wheel. It works on any car, and you can also
come back and do it later. If the model still has its tyre on, choose **Tyre and rim are one piece: cut it off**. If you see the back of the
wheel, press **Turn its face round**. Without a wheel model, a car without rims wears those of its donor car.

![A car without wheels, with stand-in tyres and a wheel model of its own](guide/own-wheels.jpg)

## 4. Materials

Every colour here stands for a material. The app guesses from the names in the model. Most guesses are right, but look at the
car from all sides. Here the front indicators are yellow, which means *headlamp*:

![The first guesses: only the front indicators are wrong here](guide/materials-first.jpg)

Click an indicator. Under **It is**, choose **Glass**, and under **Seen through**, choose **By its picture (soft)**. Everything of
the same material changes with it. The chosen material is shown in orange:

![The indicators' material is chosen and set to Glass](guide/materials-fix.jpg)

The glass over the headlamps should be clearer. Choose `Car_Windows_All_black` in the list on the right and set **Seen through** to
**Almost clear**.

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

**Hiding things** makes it easier to reach what lies behind them. It only changes the view, never the mod:

- Click the eye beside a part or material in the list to hide it or show it again.
- Choose something on the car and press **Hide selected** (or the H key). **Show only selected** (Shift+H) hides all the rest.
- **Show hidden** (Alt+H) brings everything back.

Quick rules for your own car:

- **Paint** is only what should change with the dealer's colours.
- **Livery** is for bodies with stripes, numbers or sponsors in their picture.
- Want to use skins made for the original model, such as Assetto Corsa's? Set the body to **Livery**, and do not tick
  **Leave out its picture**. See [step 8](#8-liveries-and-body-kits-optional).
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
| Reverse gear ratio | leave it empty if you cannot find it |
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

**Engine type.** Layout (V6, flat-4, 3 rotor...), valves and displacement are words for the menus. The power, torque and rpm figures
decide how the engine pulls, and the engine sound in the Sound step how it sounds.

**Parts, suspension** is the next step, and optional. It is for GT4 R-Spec only:

- **When new** chooses a part the car is sold with. NA tuning, a turbo kit and a supercharger can all be on it together.
- **The tune shop sells** decides what can be bought. Choose **Only the parts ticked below** for a list of your own, with prices.
- If the donor car cannot have a part in the game, name a car that can under **Car that lends parts**.
- **Suspension settings** take the value as sold, and a least and a most if the player may change it.

## 6. Lamps and exhaust

Press **Convert the body** and wait a few minutes. The car then has its real size, and the app shows the lamps it found.

It may say that the width or height differs from the real car. That is fine here: the mirrors and the aerial are counted. If
the *length* is far off, check the wheelbase.

**Check the lamps.** The yellow dots are headlamps and the red dots are tail lamps. Look at the front and the back. Each dot
should sit on the glass of a real lamp, as it does here:

![The lamps the app found, on their glass](guide/lamps-found.jpg)

This car needs no change. If a lamp of yours is in the wrong place, choose it in the list, press **Move**, and click the right
spot on the car. The other side follows by itself. **Face straight** points it ahead. **Delete** the ones that are not lamps, and
add a missing one with the buttons under **Add a lamp**. Two on each side, front and rear, are enough for most cars.

**Place the exhaust.** Press **Back**, then **Add one pipe**, and click the end of the pipe. This car has two pipes next to each
other, so do it twice. For a car with one pipe on each side, use **Add a pair**. GT4 shows flames here on hard upshifts.

![Tail lamps on the glass, and both pipes placed](guide/exhaust.jpg)

## 7. Sound and smoke (optional)

Skip this step for your first car. It then sounds like its donor.

![The Sound and smoke step](guide/sound.jpg)

Later you can add your own engine recordings here, and smoke for GT4 R-Spec. The
[main guide](../README.md#sound-and-smoke) explains what each game can play.

**Another car's engine sound.** The easy way: press **Choose…** beside GT3 or GT4, look for a car, press **Listen**, and then
**Use**. If your donor car has no turbo, choose a sound without one too, or the exhaust may stay silent.

## 8. Liveries and body kits (optional)

GT4 R-Spec shows both in the dealer as part of one car: liveries are listed after its paints, and a bar above the cars changes the body kit.
GT3 Revisited and GT4 Revisited do not sell liveries in the dealer, and list every kit as a car of its own.

![One car in the R-Spec dealer, with a choice of body kits](guide/kits.jpg)

**Liveries**

1. Make the mods once in **Finish**, then come back and press **Get the textures**.
2. Press **Open their folder**. Copy the picture you want to paint, and paint on the copy.
3. Type a name, press **Add a livery**, and choose your picture under the texture it belongs to.
4. Make the mods again.

**Skins from Assetto Corsa**

1. In **Materials**, click the body and set it to **Livery, decals**. If you see a warning there, press **Keep its picture**.
   Paint without its picture gets a new texture layout, and no skin for the original model fits that.
2. Make the mods, then press **Get the textures**, or **Read the textures again** if you did that before.
3. Add a livery. Under the body's texture press **Painted picture…** and choose the skin's `.dds` file as it is.
4. Do the same for its other pictures, such as the windows. Tick **Show all textures** if you do not see them.
5. Make the mods again.

Go by what the pictures show, because the file names differ from Assetto Corsa's. Do not rename the pictures in the folder. The
skin must be for the same version of the car. If you turn a skin into a PNG yourself, save it without transparency, or it can
look faint in the game.

**A mod that is already made**

You do not need its project or Blender, and the ZIP you import is not changed.

1. On the first page press **Import a mod (.zip)…** and choose the mod. With more than one car in it, choose the car at the top.
2. Change what you like in **Details**, **Parts, suspension**, **Materials** and **Lamps, exhaust**. Empty fields come from the donor.
3. If **Materials** says that textures cannot be shown, press **Convert them to PNG**.
4. In **Liveries**, paint new ones, or take them from other cars: press **From this mod…** or **From another mod (.zip)…** and tick
   the cars. They must have the same body. Look closely at any picture marked *May not fit: check it*.
5. In **Finish** you can untick cars that are liveries now. Anyone who owns one loses it from the garage until the old mod is back.
6. Press **Make the mod**. The ZIP has the old name and takes the old mod's place when you install it.

In GT4 R-Spec 1.2.0 or newer, buy the car new to see its liveries. They come after its paints.

**Body kits**

1. Type a name such as `Kit B` and press **Start a new kit**. The app makes a copy of your car as a project of its own.
2. Press **Open** beside it. Mark parts it does not have as **Remove**, give it other wheels, or change its figures.
3. Go back with **Open the main car**, and make the mods there. This also makes the kits, so it takes longer.

If the kit is a different 3D model, make it as a car of its own first. Then press **Add a finished car as a kit…** in the main car.

## 9. Finish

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
| The game shows the donor's wheels | Wheels: no rim is marked. Click a rim and press **Rim**, or press **Add a wheel model…**. |
| The model has no wheels | Wheels: press **This model has no wheels**. |
| The wheels are doubled, or a tyre does not turn | Wheels: a wheel part is still marked as body. |
| The whole car, trim included, changes colour | Materials: something is Paint that should be Plain. |
| The car never changes colour | Materials: set the body's material to **Paint**. If its colour is in its picture, tick **Leave out its picture**, but skins made for the original model will then not fit. |
| A skin does not line up with the car | Materials: set the body to **Livery, decals** and press **Keep its picture** if you see it. Make the mods, read the textures again and choose the skin again. |
| A livery looks faint | Its picture is partly see-through. Choose the `.dds` itself, or save the PNG without transparency. |
| Windows are solid, or the grille has no holes | Materials: set the glass to **Glass**. For the grille, choose seen through **By its picture (holes, grilles)**. |
| Lamps do not glow, or only from one side | Lamps: move them onto the glass and press **Face straight**. |
| Lamps look white by day | Materials: give their glass a colour. |
| GT4 does not take pictures | Settings: GT4 Revisited needs the original disc, GT4 R-Spec needs a Spec II disc. |
| A part is there twice, or parts show up that are hidden in Blender | A `.blend` comes in with everything in it. Wheels: mark what you do not want as **Remove**. |
| A step stops with an error | Press **Messages** at the bottom. The last lines say what went wrong. |

Still stuck? [Open an issue](https://github.com/sxdot/car-mod-maker/issues) with a picture of the screen and those last lines.

---

The example car is based on "[Mercedes 190E EVO 1982 3D Model Free](https://sketchfab.com/3d-models/mercedes-190e-evo-1982-3d-model-free-15e5576f4b724f2db357165caed3492b)"
by [Betier Models](https://sketchfab.com/betier), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). It was
converted for the games. Mercedes-Benz is a trademark of Mercedes-Benz Group AG. This is a fan project and is not connected to
Mercedes-Benz, Sony or Polyphony Digital.

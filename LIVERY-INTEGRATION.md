# R-Spec Livery Creator V0.3 — Mod Maker integration preview
**Pull request review build, 2 January 2027. Not an official Sxdot release.**

Upstream: [Sxdot Car Mod Maker](https://github.com/sxdot/car-mod-maker), main HEAD at retrieval, commit e0ca5c78daeec16a15cb4d041e974123872e6263 (v0.1.8). Contribution branch: `feature/livery-creator`. No upstream push, PR, release, upload or executable patch.

## Run the supplied test build

1. Extract the complete archive on a desktop or in a Termux-accessible folder. Python 3.11+ is required (upstream uses tomllib); install the official dependencies: `python -m pip install -r requirements.txt`. On Android use the same Termux/Python and dependency setup as official Mod Maker 0.1.8, and give Termux access to shared storage if importing from Downloads.
2. Run `python run-livery-preview.py --no-window`, then open the printed localhost address **including its fragment** in a browser. On desktop omit --no-window to use Mod Maker's ordinary app-window launcher. The preview has its own configuration and car-project directory. It does not install a native game mod.
3. Click **Livery Creator** in the header, or **Open Livery Creator** in the existing liveries pages. Try the supplied racing demo, or Import GLB. Open an imported Mod Maker project and use **Load current Mod Maker car** for an authenticated read-only source handoff.
4. Choose a material, edit its paint, then add a number, stripe, text or image and tap the mesh. Save .rslivery alongside that exact original GLB. Return to Mod Maker via the header; the current editor session is retained.
5. Export GLB to make an ordinary independent decorated model; if desired, use Mod Maker's existing New Car workflow to import that downloaded GLB into a **new** project. Inspect role assignments before conversion. Existing project folders/models are not overwritten. The editor's experimental UV overlay PNG is a transparent decal-only overlay; it is not a finished texture and must never be selected blindly in Mod Maker's native texture replacement interface. Use the existing native workflow for complete compatible replacement textures.

No npm build is necessary to run the supplied web assets. No internet is needed by the editor at runtime; upstream features that need external tools retain their existing requirements. Do not press the official Upload button unless separately authorised.

## Architecture and review notes

- Python server and original Mod Maker viewer/navigation/state/jobs remain intact. A dedicated full-size workspace is mounted on demand within the same local application window; the editor is framed to isolate its Three.js version and CSS from the upstream viewer. Navigation back retains the editor, and the host's own job status remains available.
- The server serves exactly three additional static files by the existing flat file whitelist. The editor page alone permits same-origin framing, data URL asset fetches and WebAssembly compilation for Meshopt. No general unsafe-eval, CORS or arbitrary file API. The existing host key is passed in the iframe fragment. The source endpoint uses the existing localhost Host and key checks and chooses only the active project's own GLB or its generated view, or the finished car's original view; no caller path, no writes. Non-GLB source formats use the upstream generated GLB where available. 160 MiB read cap. Separate native project data is untouched.
- Original V0.2.1 project schema, projection math, affine UV plan and adapters remain in `livery-creator/src/core`, `src/adapters`, `contracts`. No native data format assumed. Native target IDs, stable mesh/material/UV mapping and export/load hooks require Sxdot's specifications.
- Direct conversion is deliberately not automated: export/import creates a new project and needs normal upstream material roles, wheel detection, physics and donor review. Existing texture/livery build UI and ZIP pipeline remain unchanged. Decal overlay export is not a full texture composite. Decorated GLB exports can reserialize geometry, add decal meshes and lose unsupported source extensions or animations; use copies only.
- Mod Maker v0.1.8 remains LGPL-3.0 (upstream LICENSE, COPYING). Livery Creator standalone source retains GPL-3.0-or-later; independent modules and distribution notices remain with the editor. Three.js MIT. Sample racing model by kilianhoffmann13 (CC BY 4.0; LibreCorsa derivative); see livery-creator/docs/ASSET-CREDITS.md. Original Studio-01 sample CC0. Neither is a game rip. Credits remain in all copies.
- For development: from livery-creator, `npm ci`, `npm run build`, `node scripts/install-into-modmaker.mjs`. This rebuilds just the three editor web files. Python packaging spec already includes carmaker/web. No native engine selection or rewrite.

## Changes from V0.2.1
1. Dedicated workspace in Mod Maker navigation, existing livery workflow links, desktop and mobile palette harmonisation.
2. Authenticated read-only current-car handoff, exact source hash preserved.
3. Retained version-2 JSON, GLB and PNG downloads and all editing tools.
4. Separate source, regression scripts, screenshots and validation evidence.
5. Isolated launch script and local branch; no changes to Vintage Le Mans.

## Remaining gates
Native in-game editor and automatic native texture generation are not implemented. Actual conversion/build of new GT4 cars requires the official external tools and authorised game disc, and physical Android/Termux testing. No claim of native compatibility or Android device performance from emulation. Existing Blender 4.3.2 importer does not accept EXT_meshopt_compression; test report distinguishes that inherited limitation. The browser's Meshopt decoder does support the demo.

### Reproduce the regression run
Install Node.js (Vite 7 requires a supported modern Node), run `npm ci` and `npx playwright install chromium` in livery-creator, ensure Blender is installed, then run `python run-livery-regression.py` from the root. Optionally set CHROMIUM_PATH to an existing compatible Chromium executable. Tests start an isolated local server and temporary project/config folders. This is a host test, not a native GT4 test. The review folder contains captured screenshots and logs.

## Screenshots and validation
Actual [desktop workspace](docs/livery-creator/desktop.png) and [mobile touchscreen emulation](docs/livery-creator/mobile-emulated.png). See [validation results](docs/livery-creator/VALIDATION.md).

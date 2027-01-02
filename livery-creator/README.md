# R-Spec Livery Creator V0.3 — Mod Maker workspace
Free, open-source browser-based livery workshop. **Integrated development preview; not a native R-Spec mod or official release. See ../LIVERY-INTEGRATION.md for the host workflow.**

## Launch
Open `dist/R-Spec-Livery-Creator-V0.2.html` in a WebGL2 browser. The self-contained HTML embeds Three.js and the licensed race-car demo; no account, network or vehicle uploads required. Windows, Linux and macOS: Python 3 `python launch.py` is an optional local launcher. Android: extract the ZIP, install Python in Termux if necessary, navigate to the extracted folder and run `python launch.py --no-browser`; open http://127.0.0.1:8765/ in Chrome. Keep Termux running while editing. No APK supplied. Real-device validation is pending.

## Design a livery
1. Load the racing demo or import your own self-contained GLB (up to 160 MiB).
2. Drag to orbit; scroll or pinch to zoom. Use 3/4, front, side, rear, top presets, orbit and wireframe. Collapse either panel to maximise the view.
3. Select a paint material and tint via swatch, hex or colour selector.
4. Choose Number, Stripe, Text decal or Image (PNG/JPEG/WebP under 2 MB), then tap a visible surface. Adjust the layer dimensions, angle, opacity, colour and text. Re-place selects a new surface point; Duplicate, up/down, visibility and Delete alter the layer stack. Undo/Redo includes paint and layer changes.
5. Open UV & Texture to inspect UV0 and source texture. Layer PNG exports transparent source artwork; UV0 overlay PNG exports an experimental projected decal-only image for the selected surface material. It does not include base paint/texture, padding, or native encoding.
6. Save the editable .rslivery project. Reopen it with the identical source GLB; the hash is checked. The included example project uses the embedded LC-LMDh demo.
7. Export GLB produces a separate ordinary model with projected overlay meshes and alpha textures. No native GT4 livery package is generated. Source GLB stays intact.

## Build and tests
Node.js compatible with Vite 7 (20.19+ or 22.12+), npm. Run `npm ci`, `npm test`, `npm run build`. `npm run dev` for live development. Browser: `npx playwright install chromium`, `node tests/v02-browser.mjs`, `node tests/v02-touch.mjs`. Captures and test outputs go to dist/. Original CC0 Studio-01 fixture can be regenerated with Blender 4.3: `blender -b -t 2 --python scripts/make_demo.py`.
## Limits
Projection follows curved triangles within a single clicked mesh primitive, rejects reverse-facing triangles, can cross UV seams in the viewport, and preserves original UV0 for experimental decal-only export. Strong curvature, occlusion, discrete panels and overlapping/tiled UVs can cause clipping, distortion and misplaced texels. No guaranteed seamless multi-panel wrapping, baked full composite texture, texture dilation, native alpha formats, game import, undo persistence, physical Android testing or in-game performance guarantee. GLB overlay export reserializes geometry and may not preserve animations/compression. Draco/KTX2 unsupported. Keep original files. See docs/VALIDATION.md and docs/V02-ARCHITECTURE.md.
## License
Application GPL-3.0-or-later; Three.js MIT. Race-car demo by kilianhoffmann13, CC BY 4.0, LibreCorsa derivative; detailed attribution and license in docs/ASSET-CREDITS.md. Original CC0 Studio-01 regression asset. The demo is not a game rip or official Porsche/Gran Turismo product.

## Portable core
See docs/PORTABLE-CORE.md and contracts/project-v2.schema.json for the interchange contract and implementation boundary. The launch HTML filename remains V0.2 for launcher compatibility.

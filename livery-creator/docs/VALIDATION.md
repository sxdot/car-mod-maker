# V0.2 Development Preview — validation
2027-01-02 | Linux host, Node 24.24.0, Three.js 0.180.0, Vite 7.2.2, Playwright 1.56.1 Chromium software WebGL2.
## Confirmed results
- Production build and offline standalone HTML successful; embedded licensed LC-LMDh imports as 47 meshes, 90,300 triangles, 38 materials.
- Core/projection unit tests 5/5: GLB integrity, invalid GLB rejection, original BIN preserved for paint-only export, project/hash/index checks, curved triangle clipping across a synthetic UV island seam with retained distinct original UVs and reverse-facing triangle rejection.
- Desktop application test: material tint, undo/redo, number/stripe/text placement on actual racing model, scaling, rotation, custom color, re-place, duplicate, delete, layer order and hide/show, custom image file upload and placement, saved project reopening against hash-matched source. Example livery has three visible projected layers; side/3-4 captures are actual application pixels.
- Decorated GLB downloaded and parsed: includes three named Livery overlay nodes and source geometry. Original asset byte comparison passed.
- Transparent raster artwork PNG and experimental projected UV0 PNG downloaded. UV0 export reported 371 clipped triangles for selected paint material; 1024 x 1024 RGBA image inspected with nonzero alpha. Not a full baked paint texture.
- Collapsible panels, UV view, camera presets and no browser page errors in desktop test.
- Mobile-sized Chromium emulation (412 x 892, touch enabled): single finger orbit and two finger pinch changed actual rendered pixels; touch number placement, swatch selection, texture mode, no horizontal overflow. Physical Android device not tested.
- Python launcher HTTP 200, exact built HTML byte comparison, unknown path 404.
- Original demo source SHA-256 c755092796b7308f6d6dfd7ff112d985237baacf45765a7081722e90b596091d unchanged. V0.1 backup ZIP SHA-256 191ffb3d856dd830a63494f8d44624aa01f06fd0ae12a05fdf84926a392f186b unchanged.
## Known limitations and next checks
- Projection may distort across strong curves, hard edges and non-contiguous mesh primitives/materials. Current implementation clips to the targeted primitive, does not bridge adjacent primitives, and does not solve hidden surface occlusion. The synthetic seam test checks geometry/UV continuity analytically, not a universal guarantee of seam-free appearance.
- UV0 PNG is decal-only, not a native or full composited texture. UV overlaps, tiled UVs, texture transforms and island padding require author review and further work. No native texture formats or R-Spec ZIP generated. No GT4 engine testing.
- Mobile screenshots are captured in emulation, not on a phone; Android file picker, real GPU frame rate, memory, platform-specific downloads and Safari/iOS need testing. Large assets may perform poorly. No guarantee for arbitrary imported models.
- Original GLB source untouched; overlay GLB is a derived reserialized copy, may not preserve source animations/compression.
## Reproduce
npm ci; npm test; npm run build; npx playwright install chromium; node tests/v02-browser.mjs; node tests/v02-touch.mjs.
See accompanying logs and actual screenshots. Example project and layer PNGs are development data, not a native game mod.

## V0.2.1 architecture checkpoint (new regression)
- Original V0.2 archive SHA-256 matches delivered baseline, unchanged. Both sample source GLBs, original UI HTML and CSS are byte-identical.
- 8/8 Node tests passed, including clipping parity against original V0.2, projected UV affine mapping and project round-trip. Existing version 1 project test passed; mismatched source and out-of-range target rejected.
- New source rebuilt successfully with pinned Three.js/Vite; standalone HTML opens offline. Full existing Chromium desktop workflow passed, including all editing/undo/export flows. Original demo model remained unchanged; 371 clipped triangles in UV export.
- Chromium mobile touchscreen emulation passed orbit, pinch, placement, swatch, texture inspector and responsive width; physical Android hardware not tested.
- Seven desktop screenshots and both exported PNGs are byte-identical to the V0.2 results. See validation/byte-parity.txt; new captures in previews/core-refactor.
- Independent Python project inspection validated the original example, verified source SHA-256 and rejected wrong-source, invalid-mesh and invalid-opacity fixtures.
- Original V0.2 preview/validation artifacts above are retained as historical regression references; V0.2.1 logs use core-refactor-* filenames.
- No native game editor, native R-Spec texture/format implementation, or native-engine decision. Native cross-platform projection/rendering is a future implementation, not tested.

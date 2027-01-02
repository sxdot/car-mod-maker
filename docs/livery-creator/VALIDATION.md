# V0.3 contribution validation — 2 January 2027

Base: official Car Mod Maker main commit e0ca5c78daeec16a15cb4d041e974123872e6263 (V0.1.8), verified by Git remote readback.
Contribution: feature/livery-creator, one commit on that base. V0.3 prior branch and all standalone backups retained.

| Check | Result |
|---|---|
| Upstream unmodified Python suite | 55/55 pass |
| Contribution Python suite | 57/57 pass (55 unchanged + two livery endpoint regressions) |
| Browser-independent JS suite | 8/8 pass |
| Production Vite bundle | Pass; embedded demo causes chunk-size warning |
| Desktop browser | Pass: import, paint, number/stripe/text/image placement, moves and transforms, layer reordering, visibility, delete/duplicate, undo/redo, save/reopen, GLB/PNG/UV export and host workspace navigation |
| Chromium touchscreen emulation (412 × 892) | Pass: orbit, pinch zoom, decal placement, paint swatch, texture inspection, layout fit |
| Blender 4.3.2 host handoff | Pass: original uncompressed GLB imported through Mod Maker, original bytes returned via authenticated endpoint, tint GLB exported and reimported into new project, source hashes unchanged; all eight existing project steps visited |
| HTTP hardening | Pass: required key, invalid Host, bad GLB magic, size cap, fallback and external symlink rejection, page-specific CSP |
| Source integrity | Pass: supplied original models unchanged; prior checkpoints untouched |
| Physical Android / native GT4 | Not run; review and actual device testing required |

The generated editor bundle is required for node-free runtime; shader strings contain upstream third-party whitespace. New source, docs, fixtures and tests are included. Redundant rendered/exported GLB and PNG examples, dependencies, temporary projects, personal settings, build directories and old archives are excluded from Git. The two example GLBs are original fixtures required by the test and demo workflow; their asset licenses are documented in licenses/.

The compressed Porsche demo loads in the web editor. Blender 4.3.2 could not import EXT_meshopt_compression in the earlier integrated preview; the successful real import comparison uses the uncompressed Studio-01 fixture. This is an inherited importer limitation, not a claim of full game compatibility. Decorated GLB/PNG are not guaranteed native textures or mods; native in-game editor remains unimplemented. Physical Android WebGL and downloads, actual native conversion, frozen Windows/Linux distribution and native GT4 behaviour not validated in this run. Existing tests/packaged.py additionally checks the new static routes when run on a packaged app.

Toolchain: Python 3.12, Node 24, Three.js 0.180.0, Vite 7.2.2, Chromium 141, Blender 4.3.2. Reproduce via root run-livery-regression.py after installing dependencies as described in LIVERY-INTEGRATION.md. Original Mod Maker tests show an existing ResourceWarning in both baseline and candidate; all assertions pass.

Original file SHA-256:
- LC-LMDh.glb: c755092796b7308f6d6dfd7ff112d985237baacf45765a7081722e90b596091d
- Studio-01.glb: b4bf3771c609a1efe202d5464d8406452c5bc4c8bbced926444190609bd8bd87

No upstream push, PR or merge was performed. Native integration explicitly excluded.

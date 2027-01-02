# V0.2.1 architecture checkpoint — portable core

Sxdot's feedback: retain Python/Three.js/browser Mod Maker direction; no JavaScript assumption for an eventual in-game editor. No engine framework has been chosen, no game hooks or native texture encoder implemented.

## Separation
- `src/core/project-format.js`, `layer-model.js`, `index.js`: project JSON, validation, layer defaults, GLB header/paint patch and source hash. No DOM or Three.js. ID creation and hash use standard Web Crypto (also available in modern Node); native implementations may supply equivalent UUIDs and SHA-256.
- `src/core/projection.js`: reference math over plain numerical triangles, no Three.js or DOM. Clips against six projector planes, rejects reverse faces; interpolates original UVs and normals.
- `src/core/export-plan.js`: maps projected artwork to original UV0 triangles, yields affine transforms and clipping polygons. Independent of Canvas.
- `src/adapters/three-projection.js`: converts Three.js model geometry and camera hit into portable numbers; preview decal mesh and material construction.
- `src/adapters/canvas-artwork.js`, `canvas-export.js`: browser text/image rasterization and UV PNG compositing; these are adapters, not interchange definitions.
- `src/adapters/glb-export.js`: ordinary GLB export; contains no native R-Spec encoder.
- `src/main.js`: unchanged browser controls and UI binding, undo/redo, import, inspector, camera and downloads. Existing module import facades preserved.
- `launch.py`: same Python localhost launcher. No server-side asset upload.
- `contracts/project-v2.schema.json`: portable structural JSON Schema; source hash and dynamic index ranges require separate validation.
- `scripts/inspect_project.py`: read-only independent Python consumer confirms a project can be read without JavaScript. Requires optional `jsonschema` only; no runtime requirement for browser editor.
- `tests/fixtures/projection-v02.json`: golden numeric fixtures generated from the untouched original V0.2 algorithm; usable by any future implementation.

## Project interchange contract (unchanged v2)
JSON UTF-8, source name and lowercase SHA-256 of exact original GLB, colours indexed by original glTF material index as sRGB #RRGGBB (not linear), layer array bottom-to-top, visible bool, opacity [0,1], rotation degrees around local +Z, euler XYZ radians, three-component position and normal, normalized layer width/height relative to fitted vehicle radius (half original bounding-box diagonal), type number/stripe/decal/image, artwork colour/background/text or embedded image data URI, stable unique ID and label. V1 has no layer requirement; browser migration reads it as empty layers. The JSON Schema is for canonical emitted projects, not every historically permissive input.

**Important portability boundary:** current mesh index is the V0.2 Three.js scene traversal index, NOT a native GT4 object identifier or necessarily a glTF mesh number. Projection coordinates are editor world-space after alignment to ground and centring original bounding box, with identity wrapper; runtime should reproduce exact transform and primitive traversal or use an explicit source-to-native mapping. Never apply a saved layer to unrelated geometry merely because the index matches. Native stable IDs, coordinate conventions, texture addressing and LOD-specific mappings need Sxdot's specification. Version 2 remains intact; a future revision can add stable identifiers with migration after agreement.

Numeric projection takes iterable triangles of three vertices {world:[x,y,z],normal:[x,y,z],original:[u,v] or null}, returns clipped triangle vertices with the same fields plus projected:[u,v]. Projector orientation uses intrinsic XYZ Euler then local Z rotation; half extents [width*radius/2,height*radius/2,min(width,height)*radius/4]. Reject faces whose normalized projector-space normal z < 0.15. Clip in x,y,z, positive then negative plane, interpolate, triangulate as fan. UV draw plan maps artwork pixel coordinates [projected.u*512,(1-projected.v)*512] to destination [original.u*resolution,original.v*resolution], with six coefficients as Canvas affine convention [a,b,c,d,e,f]: x'=ax+cy+e, y'=bx+dy+f. Input coordinates are GLB UV0; overlapping, tiled or differently laid out native UVs need additional logic. Ordering and opacity match browser V0.2; text rasterizer uses browser fonts, so pixel identical native text requires shared vector artwork or baked layer PNGs. Current PNG is decal-only, not complete paint composite.

## Handover decision
Keep frontend and Python launcher; later Mod Maker can call the browser adapter or accept an editable project with the matching original asset and source/overlay PNG. Native editor may consume the same data contract or translate it through an agreed adapter, without embedding JS. Need an official stable target binding, texture/alpha/compression specification, sample native package, supported game hooks, memory limits and persistence semantics from Sxdot before proceeding. No claims of native compatibility or native framework selection.

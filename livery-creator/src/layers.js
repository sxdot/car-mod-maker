// Compatibility facade for existing V0.2 callers.
export {layerDefaults,makeLayer,validateLayers} from './core/layer-model.js';
export {loadImage,rasterLayer} from './adapters/canvas-artwork.js';
export {placementFromHit,clippedTriangles,projectLayer} from './adapters/three-projection.js';
export {bakeUVOverlay} from './adapters/canvas-export.js';

// SPDX-License-Identifier: GPL-3.0-or-later
export * from './project-format.js';
export * from './layer-model.js';
export * from './projection.js';
export * from './export-plan.js';
import {validProject} from './project-format.js';
import {validateLayers} from './layer-model.js';
export function decodeProject(document,sourceHash,materialCount,meshCount){
 return {colors:validProject(document,sourceHash,materialCount),layers:validateLayers(document.layers??[],meshCount)};
}

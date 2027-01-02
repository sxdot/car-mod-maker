// SPDX-License-Identifier: GPL-3.0-or-later
import * as THREE from 'three';
import {GLTFExporter} from 'three/addons/exporters/GLTFExporter.js';
import {patchGlb} from '../core/project-format.js';
export async function exportVehicle({buffer,colors,layers,root,refresh}){
 if(layers.some(l=>l.visible)){
  await refresh();
  root.updateMatrixWorld(true);
  return {out:await new GLTFExporter().parseAsync(root,{binary:true,onlyVisible:true,maxTextureSize:2048}),message:'Decorated GLB exported · projected geometry · not native'};
 }
 return {out:patchGlb(buffer,colors,hex=>new THREE.Color(hex).toArray()),message:'GLB copy exported · original untouched · not a native mod'};
}

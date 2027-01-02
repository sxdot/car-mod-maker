// SPDX-License-Identifier: GPL-3.0-or-later
import {rasterLayer} from './canvas-artwork.js';
import {numericTriangles} from './three-projection.js';
import {uvDrawPlan} from '../core/export-plan.js';
// Experimental transparent UV0 decal-overlay output. Overlapping or tiled source
// UVs may paint unintended islands. No base paint/texture or native encoding.
export async function bakeUVOverlay(layers,meshes,radius,targetMeshes,res=1024){
 const output=document.createElement('canvas');output.width=output.height=res;const g=output.getContext('2d');let count=0;
 for(const l of layers){if(!l.visible||!targetMeshes.includes(meshes[l.mesh]))continue;
 const tex=await rasterLayer(l);const layerCanvas=document.createElement('canvas');layerCanvas.width=layerCanvas.height=res;const c=layerCanvas.getContext('2d');
 for(const {destination,transform} of uvDrawPlan(numericTriangles(l,meshes[l.mesh],radius),res,512)){
  const [A,B,D]=destination;
  c.save();c.beginPath();c.moveTo(...A);c.lineTo(...B);c.lineTo(...D);c.closePath();c.clip();c.setTransform(...transform);c.drawImage(tex,0,0);c.restore();count++;
 }g.drawImage(layerCanvas,0,0);}
 return {canvas:output,triangles:count};
}

// SPDX-License-Identifier: GPL-3.0-or-later
import * as THREE from 'three';
import {clipProjection} from '../core/projection.js';
import {rasterLayer} from './canvas-artwork.js';
export function placementFromHit(hit,meshIndex,camera){const n=hit.face.normal.clone().transformDirection(hit.object.matrixWorld).normalize(),position=hit.point.clone();
 // Keep the projection's Y axis aligned with camera up projected onto the surface.
 const up=new THREE.Vector3(0,1,0).applyQuaternion(camera.quaternion);if(Math.abs(up.dot(n))>.98)up.set(0,0,1);const x=new THREE.Vector3().crossVectors(up,n).normalize(),y=new THREE.Vector3().crossVectors(n,x).normalize();const m=new THREE.Matrix4().makeBasis(x,y,n);const e=new THREE.Euler().setFromRotationMatrix(m,'XYZ');
 return {mesh:meshIndex,position:position.toArray(),normal:n.toArray(),euler:[e.x,e.y,e.z]}
}

// Convert renderer-specific geometry to world-space numeric triangles.
function* worldTriangles(target, fallbackNormal) {
 const g=target.geometry,p=g.attributes.position,n=g.attributes.normal,u=g.attributes.uv,ix=g.index;
 const nm=new THREE.Matrix3().getNormalMatrix(target.matrixWorld);
 for(let i=0,count=ix?.count??p.count;i+2<count;i+=3){
  const tri=[];
  for(let j=0;j<3;j++){
   const k=ix?ix.getX(i+j):i+j;
   tri.push({world:new THREE.Vector3().fromBufferAttribute(p,k).applyMatrix4(target.matrixWorld).toArray(),
    normal:n?new THREE.Vector3().fromBufferAttribute(n,k).applyNormalMatrix(nm).toArray():fallbackNormal,
    original:u?new THREE.Vector2().fromBufferAttribute(u,k).toArray():null});
  }
  yield tri;
 }
}
export function numericTriangles(layer,target,radius) {
 return clipProjection(layer,worldTriangles(target,layer.normal),radius);
}
export function clippedTriangles(layer,target,radius) {
 return numericTriangles(layer,target,radius).map(tri=>tri.map(v=>({
  world:new THREE.Vector3(...v.world),normal:new THREE.Vector3(...v.normal),
  original:v.original?new THREE.Vector2(...v.original):null,projected:new THREE.Vector2(...v.projected)
 })));
}
export async function projectLayer(layer,meshes,radius,order){
 const target=meshes[layer.mesh];if(!target||!layer.visible)return null;
 const triangles=clippedTriangles(layer,target,radius);if(!triangles.length)return null;
 const canvas=await rasterLayer(layer),texture=new THREE.CanvasTexture(canvas);texture.colorSpace=THREE.SRGBColorSpace;
 const p=[],n=[],uv=[];for(const tri of triangles)for(const v of tri){p.push(...v.world.clone().addScaledVector(v.normal,radius*(.0003+order*.00004)).toArray());n.push(...v.normal.toArray());uv.push(...v.projected.toArray())}
 const geometry=new THREE.BufferGeometry();geometry.setAttribute('position',new THREE.Float32BufferAttribute(p,3));geometry.setAttribute('normal',new THREE.Float32BufferAttribute(n,3));geometry.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));
 const mat=new THREE.MeshStandardMaterial({map:texture,transparent:true,alphaTest:.02,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-4-order,roughness:.65,metalness:0});
 const mesh=new THREE.Mesh(geometry,mat);mesh.name='Livery '+layer.label;mesh.renderOrder=20+order;mesh.userData.liveryLayerId=layer.id;return mesh
}

import {test} from 'node:test';import assert from 'node:assert/strict';import * as THREE from 'three';import {clippedTriangles} from '../src/layers.js';
test('projector clips curved UV-island seam, retains distinct original UVs and rejects reverse faces',()=>{
 // Two sloped front-facing triangles share an edge in geometry, but not in UV0.
 const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute([-1,-1,-.1,0,-1,0,0,1,0,0,-1,0,1,-1,-.1,0,1,0,0,1,-.1,1,-1,-.1,-1,-1,-.1],3));
 g.setAttribute('uv',new THREE.Float32BufferAttribute([0,0,.4,0,.4,1,.6,0,1,0,.6,1,0,0,1,0,.5,1],2));g.computeVertexNormals();
 const m=new THREE.Mesh(g);m.updateMatrixWorld(true);
 const layer={euler:[0,0,0],rotation:0,position:[0,0,0],normal:[0,0,1],width:1,height:1};
 const t=clippedTriangles(layer,m,1);assert.ok(t.length>=2);
 const v=t.flat();assert.ok(v.every(p=>p.projected.x>=-1e-6&&p.projected.x<=1+1e-6&&p.projected.y>=-1e-6&&p.projected.y<=1+1e-6));
 assert.ok(v.some(p=>p.original.x<.5));assert.ok(v.some(p=>p.original.x>.5));
 const seam=v.filter(p=>Math.abs(p.world.x)<1e-6);assert.ok(seam.some(p=>Math.abs(p.original.x-.4)<1e-6));assert.ok(seam.some(p=>Math.abs(p.original.x-.6)<1e-6));assert.ok(v.every(p=>p.normal.z>0));
});

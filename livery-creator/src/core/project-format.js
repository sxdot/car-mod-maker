// SPDX-License-Identifier: GPL-3.0-or-later
export const FORMAT='rspec-livery-project', VERSION=2, MAX_BYTES=160*1024*1024;
export function parseGlb(buffer){
 const v=new DataView(buffer); if(v.byteLength<20||v.byteLength>MAX_BYTES||v.getUint32(0,true)!==0x46546c67||v.getUint32(4,true)!==2||v.getUint32(8,true)!==v.byteLength)throw Error('Expected a valid GLB 2.0 file (maximum 160 MiB).');
 const chunks=[];let pos=12;while(pos<v.byteLength){if(pos+8>v.byteLength)throw Error('Truncated chunk');const length=v.getUint32(pos,true),type=v.getUint32(pos+4,true);if(length%4||pos+8+length>v.byteLength)throw Error('Invalid chunk length');chunks.push({type,bytes:new Uint8Array(buffer,pos+8,length)});pos+=8+length;}
 if(chunks[0]?.type!==0x4e4f534a)throw Error('Missing GLB JSON');
 const doc=JSON.parse(new TextDecoder().decode(chunks[0].bytes));if(doc.asset?.version!=='2.0')throw Error('GLTF 2.0 required');
 if([...(doc.buffers||[]),...(doc.images||[])].some(x=>x.uri&&!x.uri.startsWith('data:')))throw Error('External files are not supported. Export a self-contained GLB.');
 if((doc.extensionsRequired||[]).some(x=>['KHR_draco_mesh_compression','KHR_texture_basisu'].includes(x)))throw Error('Compressed mesh or texture extension not included in V0.2. Export uncompressed GLB.');
 return {doc,chunks};
}
export async function digest(buffer){return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',buffer))).map(v=>v.toString(16).padStart(2,'0')).join('')}
export function validProject(p,hash,materialCount){
 if(p?.format!==FORMAT||![1,VERSION].includes(p.version)||p.source?.sha256!==hash||!p.colors||typeof p.colors!=='object'||Array.isArray(p.colors))throw Error('Project version or source GLB does not match.');
 for(const [i,color] of Object.entries(p.colors)){if(!/^\d+$/.test(i)||Number(i)>=materialCount||!/^#[0-9a-f]{6}$/i.test(color))throw Error('Invalid material colour in project');}
 return {...p.colors}
}
export const makeProject=(source,colors,layers=[])=>({format:FORMAT,version:VERSION,source,colors:{...colors},layers});
export function patchGlb(buffer,colors,convert){
 const {doc,chunks}=parseGlb(buffer);
 for(const [i,hex] of Object.entries(colors)){
  const mat=doc.materials[i],p=mat.pbrMetallicRoughness??={};const a=p.baseColorFactor?.[3]??1;p.baseColorFactor=[...convert(hex),a];
 }
 const raw=new TextEncoder().encode(JSON.stringify(doc)),n=Math.ceil(raw.length/4)*4;const json=new Uint8Array(n);json.fill(32);json.set(raw);
 const list=[{type:chunks[0].type,bytes:json},...chunks.slice(1)],size=12+list.reduce((s,c)=>s+8+c.bytes.length,0),b=new ArrayBuffer(size),v=new DataView(b);
 v.setUint32(0,0x46546c67,true);v.setUint32(4,2,true);v.setUint32(8,size,true);let off=12;
 for(const c of list){v.setUint32(off,c.bytes.length,true);v.setUint32(off+4,c.type,true);new Uint8Array(b,off+8,c.bytes.length).set(c.bytes);off+=8+c.bytes.length;}return b;
}

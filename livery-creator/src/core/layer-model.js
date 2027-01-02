// SPDX-License-Identifier: GPL-3.0-or-later
export const layerDefaults={number:{label:'Race number',text:'27',color:'#10151b',background:'#f6f4e9',width:.35,height:.27},stripe:{label:'Racing stripe',text:'',color:'#ffb13d',background:'#ffffff',width:.22,height:.65},decal:{label:'Studio emblem',text:'R / SPORT',color:'#ffffff',background:'#ffffff',width:.38,height:.20},image:{label:'Custom decal',text:'',color:'#ffffff',background:'#ffffff',width:.35,height:.35}};
export function makeLayer(type,placement,image=''){return {...layerDefaults[type],type,opacity:1,rotation:0,visible:true,...placement,image,id:crypto.randomUUID()}}
export function validateLayers(value,meshCount){if(!Array.isArray(value)||value.length>80)throw Error('Invalid layer document');return value.map(l=>{
 const vec=x=>Array.isArray(x)&&x.length===3&&x.every(n=>Number.isFinite(n)&&Math.abs(n)<1e6);
 if(!layerDefaults[l.type]||typeof l.id!=='string'||!Number.isInteger(l.mesh)||l.mesh<0||l.mesh>=meshCount||!vec(l.position)||!vec(l.normal)||!vec(l.euler)||![l.width,l.height,l.opacity,l.rotation].every(Number.isFinite)||l.width<.02||l.width>2||l.height<.02||l.height>2||l.opacity<0||l.opacity>1||Math.abs(l.rotation)>360||!/^#[0-9a-f]{6}$/i.test(l.color)||!/^#[0-9a-f]{6}$/i.test(l.background)||typeof l.text!=='string'||l.text.length>24||typeof l.visible!=='boolean'||typeof l.label!=='string'||l.label.length>60||(l.type==='image'&&(!/^data:image\/(png|jpeg|webp);base64,/.test(l.image)||l.image.length>3e6)))throw Error('Invalid layer data');
 return {...l};
})}

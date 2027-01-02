import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
import demoURL from '../assets/LC-LMDh.glb?inline';
import {MeshoptDecoder} from 'three/addons/libs/meshopt_decoder.module.js';
import {exportVehicle} from './adapters/glb-export.js';
import {makeLayer,placementFromHit,projectLayer,rasterLayer,bakeUVOverlay} from './layers.js';
import {parseGlb,digest,decodeProject,makeProject} from './core/index.js';
import './style.css';
const $=id=>document.getElementById(id);
const view=$('view'),scene=new THREE.Scene();scene.background=new THREE.Color('#4b515d');
const renderer=new THREE.WebGLRenderer({antialias:true,alpha:false,preserveDrawingBuffer:false});renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));renderer.outputColorSpace=THREE.SRGBColorSpace;renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=.88;view.append(renderer.domElement);
const camera=new THREE.PerspectiveCamera(35,1,.01,2000),controls=new OrbitControls(camera,renderer.domElement);controls.enableDamping=true;controls.autoRotateSpeed=.85;controls.maxPolarAngle=Math.PI*.49;controls.minPolarAngle=.035;
const pmrem=new THREE.PMREMGenerator(renderer);const env=new RoomEnvironment();scene.environment=pmrem.fromScene(env,.06).texture;env.dispose();pmrem.dispose();
scene.add(new THREE.HemisphereLight(0xc4d8ff,0x4b4240,1.4));const key=new THREE.DirectionalLight(0xfff3df,2.0);key.position.set(-3,7,5);scene.add(key);const rim=new THREE.DirectionalLight(0xe1efff,1.1);rim.position.set(4,3,-6);scene.add(rim);
const floor=new THREE.Mesh(new THREE.PlaneGeometry(500,500),new THREE.MeshStandardMaterial({color:0x141921,roughness:.87,metalness:.05}));floor.rotation.x=-Math.PI/2;floor.position.y=-.025;scene.add(floor);
const grid=new THREE.GridHelper(60,60,0x56606d,0x424955);grid.position.y=-.012;grid.visible=false;scene.add(grid);
const canvas=document.createElement('canvas');canvas.width=canvas.height=128;const ctxt=canvas.getContext('2d'),grad=ctxt.createRadialGradient(64,64,5,64,64,62);grad.addColorStop(0,'rgba(0,0,0,0.7)');grad.addColorStop(1,'rgba(0,0,0,0)');ctxt.fillStyle=grad;ctxt.fillRect(0,0,128,128);const shadow=new THREE.Mesh(new THREE.PlaneGeometry(1,1),new THREE.MeshBasicMaterial({map:new THREE.CanvasTexture(canvas),transparent:true,depthWrite:false}));shadow.rotation.x=-Math.PI/2;shadow.position.y=-.006;scene.add(shadow);
let meshTargets=[],layers=[],selectedLayer=null,decals=new THREE.Group(),placement=null,layerSeq=0,frontAxis='x';
let root=null,source=null,buffer=null,doc=null,groups=new Map(),colors={},current=null,history=[],future=[],radius=3,centre=new THREE.Vector3(),mode='uv',wire=false,busy=false;
function status(s,error=false){$('status').textContent=s;$('status').classList.toggle('error',error)}
let dirty=true;const invalidate=()=>{dirty=true};controls.addEventListener("change",invalidate);
function resize(){let w=view.clientWidth,h=view.clientHeight;if(!w||!h)return;renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();invalidate()}
new ResizeObserver(resize).observe(view);resize();
renderer.setAnimationLoop(()=>{controls.update();if(dirty){dirty=false;renderer.render(scene,camera)}});
const loader=new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);function dispose(r){if(!r)return;const used=new Set();r.traverse(o=>{if(o.geometry)used.add(o.geometry);for(const m of [].concat(o.material||[])){for(const v of Object.values(m))if(v?.isTexture)used.add(v);used.add(m)}});used.forEach(x=>x.dispose?.());scene.remove(r)}
function preset(name){const offsets={hero:[-1.1,.68,1.25],front:[-1,.25,0],side:[0,.22,1],rear:[1,.25,0],top:[.001,1,.001]};const offset=new THREE.Vector3(...offsets[name]);if(frontAxis==='z'){const x=offset.x;offset.x=offset.z;offset.z=-x}offset.normalize().multiplyScalar(radius*3.25/(Math.min(1,camera.aspect)));camera.position.copy(centre).add(offset);controls.target.copy(centre);controls.update();document.querySelectorAll('[data-camera]').forEach(b=>b.classList.toggle('active',b.dataset.camera===name));$('viewname').textContent=name.toUpperCase()}
async function loadModel(data,name){
 if(busy)return;busy=true;status('Importing '+name+'…');
 try{
 const parsed=parseGlb(data),hash=await digest(data),gltf=await loader.parseAsync(data,'');
 let sceneRoot=gltf.scene,box=new THREE.Box3().setFromObject(sceneRoot);if(box.isEmpty())throw Error('No visible mesh geometry');let size=box.getSize(new THREE.Vector3());if(!Number.isFinite(size.length())||size.length()<=0)throw Error('Invalid geometry bounds');
 let newGroups=new Map(),triangles=0,meshes=0,newTargets=[];
 sceneRoot.traverse(o=>{if(!o.isMesh)return;newTargets.push(o);meshes++;triangles+=(o.geometry.index?.count??o.geometry.attributes.position.count)/3;
 for(const [slot,m] of [].concat(o.material).entries()){
 let id=gltf.parser.associations.get(m)?.materials;
 if(id===undefined){id=parsed.doc.materials?.findIndex(x=>x.name===m.name);if(id<0||id===undefined)continue;}
 if(!newGroups.has(id))newGroups.set(id,{id,name:parsed.doc.materials[id]?.name||'Material '+id,materials:new Set(),surfaces:[],original:m.color?.clone()??new THREE.Color(1,1,1)});
 const item=newGroups.get(id);item.materials.add(m);item.surfaces.push({mesh:o,geometry:o.geometry,slot,isMulti:Array.isArray(o.material)});
 }
 });
 const nextRoot=new THREE.Group();nextRoot.add(sceneRoot);sceneRoot.position.sub(box.getCenter(new THREE.Vector3()));sceneRoot.position.y+=size.y/2;nextRoot.updateMatrixWorld(true);
 dispose(root);root=nextRoot;scene.add(root);meshTargets=newTargets;layers=[];selectedLayer=null;decals=new THREE.Group();decals.name="Livery layers";root.add(decals);frontAxis=name==="LC-LMDh.glb"?"z":"x";clearPlacement();layerSeq++;renderLayerList();groups=newGroups;doc=parsed.doc;buffer=data;source={name,sha256:hash};colors={};history=[];future=[];current=null;wire=false;$('wire').classList.remove('active');controls.autoRotate=false;$('spin').classList.remove('active');
 centre.set(0,size.y*.46,0);radius=Math.max(size.length()/2,.1);camera.near=radius/1000;camera.far=radius*100;camera.updateProjectionMatrix();controls.minDistance=radius*.25;controls.maxDistance=radius*12;shadow.scale.set(size.x*1.28,size.z*1.35,1);floor.position.y=-radius*.005;grid.position.y=-radius*.003;shadow.position.y=-radius*.001;
 $('vehicle').textContent=name.replace(/\.glb$/i,'');$('stats').textContent=meshes+' meshes · '+Math.round(triangles).toLocaleString()+' triangles';$('materialCount').textContent=groups.size;renderList();const first=[...groups.values()].find(g=>/paint_primary/i.test(g.name))||[...groups.values()].find(g=>/body|paint/i.test(g.name))||groups.values().next().value;if(first)select(first.id);else clearInspector();preset('hero');invalidate();status('Imported · source preserved · '+hash.slice(0,12));refreshHistory();
 }catch(e){status(e.message,true)}finally{busy=false}
}
function renderList(){$('materials').replaceChildren();for(const g of [...groups.values()].sort((a,b)=>Number(/paint/i.test(b.name))-Number(/paint/i.test(a.name)))){const button=document.createElement('button');button.className='material'+(g.id===current?' active':'');button.dataset.material=g.id;const sw=document.createElement('i');sw.style.background=colors[g.id]||'#'+g.original.getHexString();const label=document.createElement('span');label.textContent=g.name;const info=document.createElement('small');info.textContent=g.surfaces.length+' surface(s)'+([...g.materials].some(m=>m.map)?' · TEXTURED':'');label.append(info);button.append(sw,label);button.onclick=()=>select(g.id);$('materials').append(button)}}
function clearInspector(){$('selected').textContent='No editable materials';$('details').textContent='The model has no indexed materials.';$('color').disabled=$('hex').disabled=true}
function select(id){current=id;renderList();refreshInspector()}
function refreshInspector(){const g=groups.get(current);if(!g)return;const m=[...g.materials][0],hex=colors[current]||'#'+g.original.getHexString();$('selected').textContent=g.name;$('color').disabled=$('hex').disabled=false;$('color').value=$('hex').value=hex;const tex=m.map?.image;const uv=g.surfaces.filter(x=>x.geometry.attributes.uv).length;
 $('details').textContent='Material '+g.id+' · '+g.surfaces.length+' surfaces | Metalness '+(m.metalness??0).toFixed(2)+' · Roughness '+(m.roughness??1).toFixed(2)+' | '+(tex?('Base texture '+tex.width+' × '+tex.height):'No base texture')+' | UV0 '+uv+'/'+g.surfaces.length+' surfaces | '+(m.transparent?'Transparent':'Opaque');
 drawUV();
}
function snapshot(){return {colors:{...colors},layers:structuredClone(layers)}}
function apply(next){invalidate();colors={...next.colors};layers=structuredClone(next.layers);if(!layers.some(l=>l.id===selectedLayer))selectedLayer=layers[0]?.id??null;drawLayers();renderLayerList();for(const g of groups.values())for(const m of g.materials){if(m.color)m.color.copy(colors[g.id]?new THREE.Color(colors[g.id]):g.original)}renderList();refreshInspector();refreshHistory()}
function setColor(hex){if(current===null||!/^#[\da-f]{6}$/i.test(hex))return;history.push(snapshot());future=[];apply({colors:{...colors,[current]:hex.toLowerCase()},layers});status('Edited '+groups.get(current).name+' · unsaved')}
function refreshHistory(){$('undo').disabled=!history.length;$('redo').disabled=!future.length;$('save').disabled=!source;$('export').disabled=!source;$('reset').disabled=current===null}
function drawUV(){const g=groups.get(current),c=$('uv'),ctx=c.getContext('2d');ctx.fillStyle='#10151d';ctx.fillRect(0,0,512,512);for(let y=0;y<8;y++)for(let x=0;x<8;x++){ctx.fillStyle=(x+y)%2?'#212a37':'#141b24';ctx.fillRect(x*64,y*64,64,64)}if(!g)return;const m=[...g.materials][0],img=m.map?.image;let drawn=0,total=0;
 if(img){try{ctx.globalAlpha=mode==='uv'?.32:1;ctx.drawImage(img,0,0,512,512);ctx.globalAlpha=1}catch{}}
 if(mode==='uv'){ctx.strokeStyle='#e9b75a85';ctx.lineWidth=.65;ctx.beginPath();for(const s of g.surfaces){const geo=s.geometry,uv=geo.attributes.uv;if(!uv)continue;const ix=geo.index,spans=s.isMulti?geo.groups.filter(x=>x.materialIndex===s.slot):[{start:0,count:ix?.count??uv.count}];for(const span of spans){total+=Math.floor(span.count/3);const step=Math.max(1,Math.ceil(span.count/3/10000));for(let i=span.start;i+2<span.start+span.count;i+=3*step){let a=ix?ix.getX(i):i,b=ix?ix.getX(i+1):i+1,d=ix?ix.getX(i+2):i+2;ctx.moveTo(uv.getX(a)*512,uv.getY(a)*512);ctx.lineTo(uv.getX(b)*512,uv.getY(b)*512);ctx.lineTo(uv.getX(d)*512,uv.getY(d)*512);ctx.closePath();drawn++;}}}ctx.stroke();ctx.strokeStyle='#cdd8e3';ctx.lineWidth=2;ctx.strokeRect(1,1,510,510);ctx.fillStyle='#ebeff5';ctx.font='15px monospace';ctx.fillText('0,0',8,20);ctx.fillText('1,1',476,500);}
 $('uvinfo').textContent=mode==='uv'?('UV0 · '+drawn.toLocaleString()+' / '+total.toLocaleString()+' triangles shown'+(drawn<total?' (sampled)':'')):(img?'Embedded base texture · original pixels':'No embedded base texture');
}
function download(name,data,type){const url=URL.createObjectURL(new Blob([data],{type})),a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),3000)}
$('import').onclick=()=>$('modelFile').click();$('modelFile').onchange=async e=>{const f=e.target.files[0];if(f){if(f.size>160*1024*1024)status('GLB exceeds 160 MiB',true);else await loadModel(await f.arrayBuffer(),f.name)}e.target.value=''};
async function demo(){await loadModel(await (await fetch(demoURL)).arrayBuffer(),'LC-LMDh.glb')}$('demo').onclick=demo;
$('open').onclick=()=>$('projectFile').click();$('projectFile').onchange=async e=>{try{if(!source)throw Error('Import original GLB first');const f=e.target.files[0];if(!f)return;const p=JSON.parse(await f.text()),next=decodeProject(p,source.sha256,doc.materials?.length??0,meshTargets.length);history.push(snapshot());future=[];apply(next);status('Project restored · source hash verified')}catch(err){status(err.message,true)}finally{e.target.value=''}};
$('save').onclick=()=>{download(source.name.replace(/\.glb$/i,'')+'.rslivery',JSON.stringify(makeProject(source,colors,layers),null,2),'application/json');status('Editable project saved · keep the original GLB')};
$('export').onclick=async()=>{try{if(!source)return;const {out,message}=await exportVehicle({buffer,colors,layers,root,refresh:drawLayers});status(message);download(source.name.replace(/\.glb$/i,'')+'-livery.glb',out,'model/gltf-binary')}catch(e){status(e.message,true)}};
$('color').onchange=e=>setColor(e.target.value);$('hex').onchange=e=>{if(/^#[\da-f]{6}$/i.test(e.target.value))setColor(e.target.value);else{status('Use a six-digit hex colour, e.g. #247F64',true);refreshInspector()}};
for(const hex of ['#dfdfdb','#bb3529','#b7a462','#247f64','#275b9e','#161a20']){const b=document.createElement('button');b.style.background=hex;b.title=hex;b.setAttribute('aria-label','Use '+hex);b.onclick=()=>setColor(hex);$('swatches').append(b)}
$('undo').onclick=()=>{if(history.length){future.push(snapshot());apply(history.pop());status('Undo')}};$('redo').onclick=()=>{if(future.length){history.push(snapshot());apply(future.pop());status('Redo')}};$('reset').onclick=()=>{if(current===null)return;history.push(snapshot());future=[];let c={...colors};delete c[current];apply({colors:c,layers});status('Original material restored')};
document.querySelectorAll('[data-camera]').forEach(b=>b.onclick=()=>preset(b.dataset.camera));$('spin').onclick=()=>{controls.autoRotate=!controls.autoRotate;$('spin').classList.toggle('active',controls.autoRotate)};$('wire').onclick=()=>{wire=!wire;$('wire').classList.toggle('active',wire);root?.traverse(o=>{if(o.isMesh)for(const m of [].concat(o.material))m.wireframe=wire});invalidate()};$('uvMode').onclick=()=>{mode='uv';$('uvMode').classList.add('active');$('texMode').classList.remove('active');drawUV()};$('texMode').onclick=()=>{mode='texture';$('texMode').classList.add('active');$('uvMode').classList.remove('active');drawUV()};$('downloadUV').onclick=()=>{if(current===null)return;mode='uv';drawUV();$('uv').toBlob(b=>download('UV-guide-'+current+'.png',b,'image/png'))};
// Layer controls: project snapshots include colours AND all layer properties.
function clearPlacement(){placement=null;view.classList.remove('placing');$('placementBanner').hidden=true;controls.enabled=true}
function beginPlacement(type,existing=null,image=''){if(!root)return;placement={type,existing,image};view.classList.add('placing');$('placementBanner').hidden=false;controls.enabled=false;status('Tap a visible exterior surface')}
function disposeDecal(o){o.geometry?.dispose();o.material?.map?.dispose();o.material?.dispose()}
async function drawLayers(){const seq=++layerSeq;const results=[];for(const [i,l] of layers.entries()){try{const m=await projectLayer(l,meshTargets,radius,i);if(m)results.push(m)}catch(e){status('Layer projection: '+e.message,true)}}if(seq!==layerSeq){results.forEach(disposeDecal);return}for(const o of [...decals.children]){decals.remove(o);disposeDecal(o)}for(const o of results)decals.add(o);invalidate()}
function changeLayers(next){history.push(snapshot());future=[];apply({colors,layers:next});status('Livery edited · '+next.length+' layers')}
function renderLayerList(){$('layerList').replaceChildren();$('layerCount').textContent=layers.length;for(const l of [...layers].reverse()){let row=document.createElement('div');row.className='layer-row';let b=document.createElement('button');b.className=l.id===selectedLayer?'active':'';b.textContent=l.label+(l.text?' · '+l.text:'');b.onclick=()=>{selectedLayer=l.id;renderLayerList()};let v=document.createElement('button');v.textContent=l.visible?'◉':'○';v.title=l.visible?'Hide layer':'Show layer';v.setAttribute('aria-label',v.title);v.onclick=()=>changeLayers(layers.map(x=>x.id===l.id?{...x,visible:!x.visible}:x));row.append(b,v);$('layerList').append(row)}
 const l=layers.find(x=>x.id===selectedLayer);$('layerEditor').hidden=!l;if(!l)return;$('layerText').value=l.text;$('layerText').disabled=!['number','decal'].includes(l.type);$('layerColor').value=l.color;$('layerColor').disabled=l.type==='image';$('layerBg').value=l.background;$('layerBg').disabled=l.type!=='number';for(const [key,id,out] of [['width','layerWidth','widthOut'],['height','layerHeight','heightOut'],['rotation','layerRotation','rotOut'],['opacity','layerOpacity','opacityOut']]){$(id).value=l[key];$(out).textContent=l[key].toFixed(key==='rotation'?0:2)}}
function editLayer(key,value){const l=layers.find(x=>x.id===selectedLayer);if(!l)return;changeLayers(layers.map(x=>x.id===l.id?{...x,[key]:value}:x))}
$('addNumber').onclick=()=>beginPlacement('number');$('addStripe').onclick=()=>beginPlacement('stripe');$('addDecal').onclick=()=>beginPlacement('decal');$('addImage').onclick=()=>$('imageFile').click();$('imageFile').onchange=async e=>{const f=e.target.files[0];if(!f)return;try{if(!['image/png','image/jpeg','image/webp'].includes(f.type)||f.size>2e6)throw Error('Choose PNG, JPG or WebP under 2 MB');const r=new FileReader();r.onload=()=>beginPlacement('image',null,r.result);r.readAsDataURL(f)}catch(e){status(e.message,true)}finally{e.target.value=''}};
$('cancelPlace').onclick=clearPlacement;let down=null;
renderer.domElement.addEventListener('pointerdown',e=>{if(placement)down=[e.clientX,e.clientY]});
renderer.domElement.addEventListener('pointerup',e=>{if(!placement||!down||Math.hypot(e.clientX-down[0],e.clientY-down[1])>12)return;try{const rect=renderer.domElement.getBoundingClientRect(),p=new THREE.Vector2((e.clientX-rect.left)/rect.width*2-1,-(e.clientY-rect.top)/rect.height*2+1),ray=new THREE.Raycaster();ray.setFromCamera(p,camera);const hit=ray.intersectObjects(meshTargets,false)[0];if(!hit){status('No surface hit; tap the body',true);return}const pos=placementFromHit(hit,meshTargets.indexOf(hit.object),camera),ex=placement.existing;let next;if(ex){selectedLayer=ex;next=layers.map(l=>l.id===ex?{...l,...pos}:l)}else{if(layers.length>=80)throw Error('Layer limit reached');const l=makeLayer(placement.type,pos,placement.image);selectedLayer=l.id;next=[...layers,l]}clearPlacement();changeLayers(next)}catch(err){status(err.message,true)}});
for(const [id,key,fn] of [['layerText','text',String],['layerColor','color',String],['layerBg','background',String],['layerWidth','width',Number],['layerHeight','height',Number],['layerRotation','rotation',Number],['layerOpacity','opacity',Number]])$(id).onchange=e=>editLayer(key,fn(e.target.value));
$('moveLayer').onclick=()=>{const l=layers.find(x=>x.id===selectedLayer);if(l)beginPlacement(l.type,l.id)};
$('duplicateLayer').onclick=()=>{const l=layers.find(x=>x.id===selectedLayer);if(!l||layers.length>=80)return;const c={...structuredClone(l),id:crypto.randomUUID(),label:l.label+' copy'};selectedLayer=c.id;changeLayers([...layers,c])};
$('deleteLayer').onclick=()=>changeLayers(layers.filter(l=>l.id!==selectedLayer));
function reorder(d){let list=[...layers],i=list.findIndex(l=>l.id===selectedLayer),j=i+d;if(i<0||j<0||j>=list.length)return;[list[i],list[j]]=[list[j],list[i]];changeLayers(list)}
$('raiseLayer').onclick=()=>reorder(1);$('lowerLayer').onclick=()=>reorder(-1);
$('exportLayerPNG').onclick=async()=>{const l=layers.find(x=>x.id===selectedLayer);if(!l)return;const c=await rasterLayer(l);c.toBlob(b=>download('decal-'+l.id+'.png',b,'image/png'));status('Layer artwork PNG exported')};
$('exportUVOverlay').onclick=async()=>{try{const g=groups.get(current);if(!g)throw Error('Select a material first');const result=await bakeUVOverlay(layers,meshTargets,radius,g.surfaces.map(s=>s.mesh));if(!result.triangles)throw Error('No visible layers on selected material with UV0');result.canvas.toBlob(b=>download('UV0-overlay-'+current+'.png',b,'image/png'));status('Experimental UV0 decal overlay exported · '+result.triangles+' clipped triangles')}catch(e){status(e.message,true)}};
for(const [id,cl] of [['toggleLibrary','hide-library'],['toggleInspector','hide-inspector']])$(id).onclick=()=>{const hidden=$('workspace').classList.toggle(cl);$(id).setAttribute('aria-expanded',String(!hidden));setTimeout(resize,0)};
if(innerWidth<=970){$('workspace').classList.add('hide-library');$('toggleLibrary').setAttribute('aria-expanded','false')}
// Integrated read-only handoff; portable project data remains independent.
if (location.pathname === '/livery.html' && window.parent !== window && location.hash) {
  $('fromModMaker').hidden = false;
  $('handoff').hidden = false;
  $('fromModMaker').onclick = async () => {
    if (busy) return;
    if ((layers.length || Object.keys(colors).length) && !confirm('Replace the current editor project? Save it first if needed.')) return;
    try {
      const key = decodeURIComponent(location.hash.slice(1));
      const r = await fetch('/file/livery-source?key=' + encodeURIComponent(key), {cache:'no-store'});
      if (!r.ok) throw Error((await r.json()).error || 'No car available');
      await loadModel(await r.arrayBuffer(), 'Mod-Maker-car.glb');
    } catch (e) { status(e.message, true); }
  };
}
demo();

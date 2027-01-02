import {chromium} from 'playwright';import fs from 'node:fs';import assert from 'node:assert/strict';import path from 'node:path';import {parseGlb,digest} from '../src/project.js';
const browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{}),args:['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
const ctx=await browser.newContext({viewport:{width:1440,height:900},acceptDownloads:true});const page=await ctx.newPage();const errs=[];page.on('pageerror',e=>errs.push(e.message));page.on('console',m=>{if(m.type()==='error')console.log('console',m.text().slice(0,250))});page.setDefaultTimeout(60000);
const html='file://'+path.resolve('dist/R-Spec-Livery-Creator-V0.2.html');await page.goto(html);await page.waitForFunction(()=>document.querySelector('#status').textContent.startsWith('Imported'));await page.waitForTimeout(300);
const original=fs.readFileSync('assets/LC-LMDh.glb');console.log(await page.locator('#stats').innerText(),await page.locator('#selected').innerText());
await page.screenshot({path:'dist/Preview-V02-Base.png'});
await page.getByRole('button',{name:'Use #275b9e',exact:true}).click();assert.equal(await page.locator('#hex').inputValue(),'#275b9e');
await page.locator('#undo').click();assert.notEqual(await page.locator('#hex').inputValue(),'#275b9e');await page.locator('#redo').click();
await page.getByRole('button',{name:'Side',exact:true}).click();
async function selectMaterial(id,color){await page.locator('[data-material="'+id+'"]').click();await page.locator('#hex').fill(color);await page.locator('#hex').press('Tab')}
await selectMaterial(24,'#e3a52c');await selectMaterial(25,'#f0eee3');await selectMaterial(2,'#173963');
const canvas=page.locator('#view > canvas');
async function place(id,x,y,count){await page.locator('#'+id).click();const c=await canvas.boundingBox();await page.mouse.click(c.x+c.width*x,c.y+c.height*y);await page.waitForFunction(n=>Number(document.querySelector('#layerCount').textContent)===n,count);await page.waitForTimeout(400)}
// Side panel, three separately projected layer types.
await place('addNumber',.74,.465,1);
await page.locator('#layerWidth').evaluate((e,v)=>e.value=v,'0.16');await page.locator('#layerWidth').dispatchEvent('change');await page.locator('#layerHeight').evaluate((e,v)=>e.value=v,'0.12');await page.locator('#layerHeight').dispatchEvent('change');
await page.locator('#layerText').fill('63');await page.locator('#layerText').press('Tab');
await page.screenshot({path:'dist/Preview-V02-Number.png'});await place('addStripe',.55,.57,2);
await page.locator('#layerWidth').evaluate((e,v)=>e.value=v,'0.12');await page.locator('#layerWidth').dispatchEvent('change');await page.locator('#layerHeight').evaluate((e,v)=>e.value=v,'0.30');await page.locator('#layerHeight').dispatchEvent('change');
await page.locator('#layerRotation').fill('65');await page.locator('#layerRotation').dispatchEvent('change');
await place('addDecal',.67,.56,3);
await page.locator('#layerText').fill('VELOCITY');await page.locator('#layerText').press('Tab');
await page.locator('#layerColor').fill('#f7db91');await page.locator('#layerColor').dispatchEvent('change');
await page.locator('#layerWidth').evaluate((e,v)=>e.value=v,'0.29');await page.locator('#layerWidth').dispatchEvent('change');
await page.locator('#layerHeight').evaluate((e,v)=>e.value=v,'0.12');await page.locator('#layerHeight').dispatchEvent('change');
await page.locator('#lowerLayer').click();assert.match(await page.locator('#layerList .layer-row').first().innerText(),/Racing stripe/);await page.locator('#raiseLayer').click();assert.match(await page.locator('#layerList .layer-row').first().innerText(),/VELOCITY/);
await page.locator('#moveLayer').click();let cc=await canvas.boundingBox();await page.mouse.click(cc.x+cc.width*.65,cc.y+cc.height*.55);await page.waitForTimeout(400);assert.equal(await page.locator('#layerCount').innerText(),'3');
await page.waitForTimeout(400);await page.screenshot({path:'dist/Preview-V02-Design.png'});
let png=page.waitForEvent('download');await page.locator('#exportLayerPNG').click();await (await png).saveAs('dist/demo-layer.png');assert.equal(fs.readFileSync('dist/demo-layer.png').subarray(1,4).toString(),'PNG');
await page.locator('#imageFile').setInputFiles('dist/demo-layer.png');await page.waitForFunction(()=>!document.querySelector('#placementBanner').hidden);await page.mouse.click(cc.x+cc.width*.41,cc.y+cc.height*.56);await page.waitForFunction(()=>document.querySelector('#layerCount').textContent==='4');await page.locator('#deleteLayer').click();assert.equal(await page.locator('#layerCount').innerText(),'3');
await page.locator('#duplicateLayer').click();assert.equal(await page.locator('#layerCount').innerText(),'4');await page.locator('#deleteLayer').click();assert.equal(await page.locator('#layerCount').innerText(),'3');
await page.locator('#undo').click();assert.equal(await page.locator('#layerCount').innerText(),'4');await page.locator('#redo').click();assert.equal(await page.locator('#layerCount').innerText(),'3');
await page.locator('#layerList .layer-row').first().getByRole('button',{name:'Hide layer'}).click();assert.ok(await page.getByRole('button',{name:'Show layer'}).count());await page.locator('#layerList .layer-row').first().getByRole('button',{name:'Show layer'}).click();
let d=page.waitForEvent('download');await page.locator('#save').click();let f=await d;await f.saveAs('dist/demo-v02.rslivery');const p=JSON.parse(fs.readFileSync('dist/demo-v02.rslivery','utf8'));assert.equal(p.version,2);assert.equal(p.layers.length,3);assert.ok(p.layers.find(l=>l.type==='number'&&l.text==='63'));
await page.locator('#demo').click();await page.waitForFunction(()=>document.querySelector('#status').textContent.startsWith('Imported'));assert.equal(await page.locator('#layerCount').innerText(),'0');
await page.locator('#projectFile').setInputFiles('dist/demo-v02.rslivery');await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('Project restored'));assert.equal(await page.locator('#layerCount').innerText(),'3');
await page.getByRole('button',{name:'Side',exact:true}).click();await page.waitForTimeout(300);await page.screenshot({path:'dist/Preview-V02-Restored.png'});
d=page.waitForEvent('download');await page.locator('#export').click();f=await d;await f.saveAs('dist/demo-v02-livery.glb');let b=fs.readFileSync('dist/demo-v02-livery.glb');const parsed=parseGlb(b.buffer.slice(b.byteOffset,b.byteOffset+b.length));assert.ok(parsed.doc.nodes.some(n=>n.name?.startsWith('Livery ')));console.log('decorated GLB exported; nodes:',parsed.doc.nodes.filter(n=>n.name?.startsWith('Livery ')).map(n=>n.name));
await page.getByRole('button',{name:'3/4',exact:true}).click();await page.waitForTimeout(250);await page.screenshot({path:'dist/Preview-V02-Hero.png'});await page.locator('#toggleLibrary').click();assert.equal(await page.locator('#workspace').evaluate(el=>el.classList.contains('hide-library')),true);await page.locator('#toggleInspector').click();assert.equal(await page.locator('#workspace').evaluate(el=>el.classList.contains('hide-inspector')),true);await page.waitForTimeout(300);await page.screenshot({path:'dist/Preview-V02-Fullscreen.png'});
await page.locator('#toggleInspector').click();await page.locator('#toggleLibrary').click();
await page.locator('.uv-section summary').click();await page.locator('#uv').scrollIntoViewIfNeeded();
let overlay=false;for(const id of [2,24,25]){await page.locator('[data-material="'+id+'"]').click();const uvDownload=page.waitForEvent('download',{timeout:4000}).catch(()=>null);await page.locator('#exportUVOverlay').click();await page.waitForFunction(()=>/overlay exported|No visible layers/.test(document.querySelector('#status').textContent));if((await page.locator('#status').innerText()).includes('overlay exported')){const uf=await uvDownload;assert.ok(uf);await uf.saveAs('dist/demo-uv-overlay.png');assert.ok(fs.statSync('dist/demo-uv-overlay.png').size>5000);console.log(await page.locator('#status').innerText());overlay=true;break;}}
assert.ok(overlay,'at least one painted material produces UV overlay');await page.screenshot({path:'dist/Preview-V02-UV.png'});
assert.deepEqual(fs.readFileSync('assets/LC-LMDh.glb'),original);
assert.deepEqual(errs,[]);console.log('PASS: import, tint, undo/redo, side camera, number/stripe/text decals, duplicate/delete, hide/show, save/reopen, decorated GLB export, collapsible panels, UV view, source unchanged');await browser.close();

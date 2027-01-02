import {chromium} from 'playwright';import fs from 'node:fs';import assert from 'node:assert/strict';import path from 'node:path';import {parseGlb,digest} from '../src/project.js';
const browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{}),args:['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
const ctx=await browser.newContext({viewport:{width:1440,height:900},acceptDownloads:true});const page=await ctx.newPage();const errs=[];page.on('pageerror',e=>errs.push(e.message));page.on('console',m=>{if(m.type()==='error')console.log('console',m.text().slice(0,250))});page.setDefaultTimeout(60000);
await page.goto(process.env.MM_URL);await page.getByRole('heading',{name:'Make a car mod from a 3D model'}).waitFor();await page.locator('#b-livery').click();await page.locator('#livery-frame').waitFor();const editor=await (await page.locator('#livery-frame').elementHandle()).contentFrame();await editor.locator('#status').waitFor();await editor.waitForFunction(()=>document.querySelector('#status').textContent.startsWith('Imported'));await page.waitForTimeout(300);
const original=fs.readFileSync('assets/LC-LMDh.glb');console.log(await editor.locator('#stats').innerText(),await editor.locator('#selected').innerText());
await page.screenshot({path:'../review/Preview-V03-Base.png'});
await editor.getByRole('button',{name:'Use #275b9e',exact:true}).click();assert.equal(await editor.locator('#hex').inputValue(),'#275b9e');
await editor.locator('#undo').click();assert.notEqual(await editor.locator('#hex').inputValue(),'#275b9e');await editor.locator('#redo').click();
await editor.getByRole('button',{name:'Side',exact:true}).click();
async function selectMaterial(id,color){await editor.locator('[data-material="'+id+'"]').click();await editor.locator('#hex').fill(color);await editor.locator('#hex').press('Tab')}
await selectMaterial(24,'#e3a52c');await selectMaterial(25,'#f0eee3');await selectMaterial(2,'#173963');
const canvas=editor.locator('#view > canvas');
async function place(id,x,y,count){await editor.locator('#'+id).click();const c=await canvas.boundingBox();await page.mouse.click(c.x+c.width*x,c.y+c.height*y);await editor.waitForFunction(n=>Number(document.querySelector('#layerCount').textContent)===n,count);await page.waitForTimeout(400)}
// Side panel, three separately projected layer types.
await place('addNumber',.74,.465,1);
await editor.locator('#layerWidth').evaluate((e,v)=>e.value=v,'0.16');await editor.locator('#layerWidth').dispatchEvent('change');await editor.locator('#layerHeight').evaluate((e,v)=>e.value=v,'0.12');await editor.locator('#layerHeight').dispatchEvent('change');
await editor.locator('#layerText').fill('63');await editor.locator('#layerText').press('Tab');
await page.screenshot({path:'../review/Preview-V03-Number.png'});await place('addStripe',.55,.57,2);
await editor.locator('#layerWidth').evaluate((e,v)=>e.value=v,'0.12');await editor.locator('#layerWidth').dispatchEvent('change');await editor.locator('#layerHeight').evaluate((e,v)=>e.value=v,'0.30');await editor.locator('#layerHeight').dispatchEvent('change');
await editor.locator('#layerRotation').fill('65');await editor.locator('#layerRotation').dispatchEvent('change');
await place('addDecal',.67,.56,3);
await editor.locator('#layerText').fill('VELOCITY');await editor.locator('#layerText').press('Tab');
await editor.locator('#layerColor').fill('#f7db91');await editor.locator('#layerColor').dispatchEvent('change');
await editor.locator('#layerWidth').evaluate((e,v)=>e.value=v,'0.29');await editor.locator('#layerWidth').dispatchEvent('change');
await editor.locator('#layerHeight').evaluate((e,v)=>e.value=v,'0.12');await editor.locator('#layerHeight').dispatchEvent('change');
await editor.locator('#lowerLayer').click();assert.match(await editor.locator('#layerList .layer-row').first().innerText(),/Racing stripe/);await editor.locator('#raiseLayer').click();assert.match(await editor.locator('#layerList .layer-row').first().innerText(),/VELOCITY/);
await editor.locator('#moveLayer').click();let cc=await canvas.boundingBox();await page.mouse.click(cc.x+cc.width*.65,cc.y+cc.height*.55);await page.waitForTimeout(400);assert.equal(await editor.locator('#layerCount').innerText(),'3');
await page.waitForTimeout(400);await page.screenshot({path:'../review/Preview-V03-Design.png'});
let png=page.waitForEvent('download');await editor.locator('#exportLayerPNG').click();await (await png).saveAs('../review/demo-layer.png');assert.equal(fs.readFileSync('../review/demo-layer.png').subarray(1,4).toString(),'PNG');
await editor.locator('#imageFile').setInputFiles('../review/demo-layer.png');await editor.waitForFunction(()=>!document.querySelector('#placementBanner').hidden);await page.mouse.click(cc.x+cc.width*.41,cc.y+cc.height*.56);await editor.waitForFunction(()=>document.querySelector('#layerCount').textContent==='4');await editor.locator('#deleteLayer').click();assert.equal(await editor.locator('#layerCount').innerText(),'3');
await editor.locator('#duplicateLayer').click();assert.equal(await editor.locator('#layerCount').innerText(),'4');await editor.locator('#deleteLayer').click();assert.equal(await editor.locator('#layerCount').innerText(),'3');
await editor.locator('#undo').click();assert.equal(await editor.locator('#layerCount').innerText(),'4');await editor.locator('#redo').click();assert.equal(await editor.locator('#layerCount').innerText(),'3');
await editor.locator('#layerList .layer-row').first().getByRole('button',{name:'Hide layer'}).click();assert.ok(await editor.getByRole('button',{name:'Show layer'}).count());await editor.locator('#layerList .layer-row').first().getByRole('button',{name:'Show layer'}).click();
let d=page.waitForEvent('download');await editor.locator('#save').click();let f=await d;await f.saveAs('../review/demo-v02.rslivery');const p=JSON.parse(fs.readFileSync('../review/demo-v02.rslivery','utf8'));assert.equal(p.version,2);assert.equal(p.layers.length,3);assert.ok(p.layers.find(l=>l.type==='number'&&l.text==='63'));
await editor.locator('#demo').click();await editor.waitForFunction(()=>document.querySelector('#status').textContent.startsWith('Imported'));assert.equal(await editor.locator('#layerCount').innerText(),'0');
await editor.locator('#projectFile').setInputFiles('../review/demo-v02.rslivery');await editor.waitForFunction(()=>document.querySelector('#status').textContent.includes('Project restored'));assert.equal(await editor.locator('#layerCount').innerText(),'3');
await editor.getByRole('button',{name:'Side',exact:true}).click();await page.waitForTimeout(300);await page.screenshot({path:'../review/Preview-V03-Restored.png'});
d=page.waitForEvent('download');await editor.locator('#export').click();f=await d;await f.saveAs('../review/demo-v02-livery.glb');let b=fs.readFileSync('../review/demo-v02-livery.glb');const parsed=parseGlb(b.buffer.slice(b.byteOffset,b.byteOffset+b.length));assert.ok(parsed.doc.nodes.some(n=>n.name?.startsWith('Livery ')));console.log('decorated GLB exported; nodes:',parsed.doc.nodes.filter(n=>n.name?.startsWith('Livery ')).map(n=>n.name));
await editor.getByRole('button',{name:'3/4',exact:true}).click();await page.waitForTimeout(250);await page.screenshot({path:'../review/Preview-V03-Hero.png'});await editor.locator('#toggleLibrary').click();assert.equal(await editor.locator('#workspace').evaluate(el=>el.classList.contains('hide-library')),true);await editor.locator('#toggleInspector').click();assert.equal(await editor.locator('#workspace').evaluate(el=>el.classList.contains('hide-inspector')),true);await page.waitForTimeout(300);await page.screenshot({path:'../review/Preview-V03-Fullscreen.png'});
await editor.locator('#toggleInspector').click();await editor.locator('#toggleLibrary').click();
await editor.locator('.uv-section summary').click();await editor.locator('#uv').scrollIntoViewIfNeeded();
let overlay=false;for(const id of [2,24,25]){await editor.locator('[data-material="'+id+'"]').click();const uvDownload=page.waitForEvent('download',{timeout:4000}).catch(()=>null);await editor.locator('#exportUVOverlay').click();await editor.waitForFunction(()=>/overlay exported|No visible layers/.test(document.querySelector('#status').textContent));if((await editor.locator('#status').innerText()).includes('overlay exported')){const uf=await uvDownload;assert.ok(uf);await uf.saveAs('../review/demo-uv-overlay.png');assert.ok(fs.statSync('../review/demo-uv-overlay.png').size>5000);console.log(await editor.locator('#status').innerText());overlay=true;break;}}
assert.ok(overlay,'at least one painted material produces UV overlay');await page.screenshot({path:'../review/Preview-V03-UV.png'});
assert.deepEqual(fs.readFileSync('assets/LC-LMDh.glb'),original);
// Return to the same Mod Maker session, then reenter; editor state survives.
await page.locator('#b-livery').click();await page.getByRole('heading',{name:'Make a car mod from a 3D model'}).waitFor();await page.screenshot({path:'../review/Preview-V03-ModMaker.png'});
await page.locator('#b-livery').click();assert.equal(await editor.locator('#layerCount').innerText(),'3');
assert.deepEqual(errs,[]);console.log('PASS: import, tint, undo/redo, side camera, number/stripe/text decals, duplicate/delete, hide/show, save/reopen, decorated GLB export, collapsible panels, UV view, source unchanged');await browser.close();

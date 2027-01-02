// SPDX-License-Identifier: GPL-3.0-or-later
const images=new Map();
export async function loadImage(data){if(images.has(data))return images.get(data);const im=new Image();im.src=data;await im.decode();images.set(data,im);return im}
export async function rasterLayer(layer){
 const c=document.createElement('canvas');c.width=c.height=512;const g=c.getContext('2d');g.clearRect(0,0,512,512);g.globalAlpha=layer.opacity;
 if(layer.type==='image'){const im=await loadImage(layer.image);g.drawImage(im,0,0,512,512)}
 if(layer.type==='stripe'){g.fillStyle=layer.color;g.fillRect(40,0,432,512)}
 if(layer.type==='number'){g.fillStyle=layer.background;g.beginPath();g.roundRect(34,48,444,416,55);g.fill();g.fillStyle=layer.color;g.textAlign='center';g.textBaseline='middle';g.font='900 330px Arial, sans-serif';let t=layer.text.slice(0,3);if(g.measureText(t).width>398)g.font='900 '+Math.floor(330*398/g.measureText(t).width)+'px Arial, sans-serif';g.fillText(t,256,260)}
 if(layer.type==='decal'){g.fillStyle=layer.color;g.textAlign='center';g.textBaseline='middle';g.font='italic 900 130px Arial, sans-serif';const t=layer.text||'R / SPORT';if(g.measureText(t).width>470)g.font='italic 900 '+Math.floor(130*470/g.measureText(t).width)+'px Arial';g.fillText(t,256,230);g.fillRect(60,335,392,12)}
 return c;
}

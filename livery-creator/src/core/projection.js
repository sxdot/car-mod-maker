// SPDX-License-Identifier: GPL-3.0-or-later
// Numeric reference implementation: no browser, Three.js, renderer or canvas.
const add=(a,b)=>a.map((v,i)=>v+b[i]);
const sub=(a,b)=>a.map((v,i)=>v-b[i]);
const mul=(a,s)=>a.map(v=>v*s);
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const unit=a=>mul(a,1/(Math.hypot(...a)||1));
const lerp=(a,b,t)=>a.map((v,i)=>v+(b[i]-v)*t);
const qmul=([x,y,z,w],[a,b,c,d])=>[x*d+w*a+y*c-z*b,y*d+w*b+z*a-x*c,z*d+w*c+x*b-y*a,w*d-x*a-y*b-z*c];
function orientation([x,y,z],rotation){
 const [a,b,c]=[x,y,z].map(v=>Math.cos(v/2)),[d,e,f]=[x,y,z].map(v=>Math.sin(v/2));
 const q=[d*b*c+a*e*f,a*e*c-d*b*f,a*b*f+d*e*c,a*b*c-d*e*f];
 const r=rotation*Math.PI/360;
 return qmul(q,[0,0,Math.sin(r),Math.cos(r)]);
}
function rotate(v,q){const u=q.slice(0,3),t=mul(cross(u,v),2);return add(add(v,mul(t,q[3])),cross(u,t))}
export function clipProjection(layer,triangles,radius){
 const q=orientation(layer.euler,layer.rotation), inv=[-q[0],-q[1],-q[2],q[3]],origin=layer.position;
 const half=[layer.width*radius/2,layer.height*radius/2,Math.min(layer.width,layer.height)*radius*.25],out=[];
 for(const tri of triangles){
  let poly=tri.map(v=>({p:rotate(sub(v.world,origin),inv),n:v.normal,uv:v.original}));
  if(unit(cross(sub(poly[1].p,poly[0].p),sub(poly[2].p,poly[0].p)))[2]<.15)continue;
  for(let axis=0;axis<3&&poly.length;axis++)for(const sign of [1,-1]){
   const result=[];
   for(let j=0;j<poly.length;j++){
    const A=poly[j],B=poly[(j+1)%poly.length],da=sign*A.p[axis]-half[axis],db=sign*B.p[axis]-half[axis];
    if(da<=0)result.push(A);
    if((da<=0)!==(db<=0)){
     const t=da/(da-db);
     result.push({p:lerp(A.p,B.p,t),n:unit(lerp(A.n,B.n,t)),uv:A.uv&&B.uv?lerp(A.uv,B.uv,t):null});
    }
   }
   poly=result;
  }
  for(let j=1;j+1<poly.length;j++)out.push([poly[0],poly[j],poly[j+1]].map(v=>({
   world:add(rotate(v.p,q),origin),normal:v.n,original:v.uv,projected:[.5+v.p[0]/(2*half[0]),.5+v.p[1]/(2*half[1])]
  })));
 }
 return out;
}

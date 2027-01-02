// SPDX-License-Identifier: GPL-3.0-or-later
// Portable triangle-to-texture affine draw plan; rasterization belongs to adapters.
export function* uvDrawPlan(triangles,res=1024,artSize=512){
 for(const tri of triangles){
  if(tri.some(v=>!v.original))continue;
  const [a,b,d]=tri.map(v=>[v.projected[0]*artSize,(1-v.projected[1])*artSize]);
  const [A,B,D]=tri.map(v=>[v.original[0]*res,v.original[1]*res]);
  const x1=b[0]-a[0],y1=b[1]-a[1],x2=d[0]-a[0],y2=d[1]-a[1],det=x1*y2-x2*y1;
  if(Math.abs(det)<1e-8)continue;
  const X1=B[0]-A[0],Y1=B[1]-A[1],X2=D[0]-A[0],Y2=D[1]-A[1];
  const m11=(X1*y2-X2*y1)/det,m12=(Y1*y2-Y2*y1)/det,m21=(X2*x1-X1*x2)/det,m22=(Y2*x1-Y1*x2)/det;
  yield {destination:[A,B,D],transform:[m11,m12,m21,m22,A[0]-m11*a[0]-m21*a[1],A[1]-m12*a[0]-m22*a[1]]};
 }
}

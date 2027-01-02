# Original, fictional 1960s-inspired coupe; no external model assets. CC0 demo.
import bpy, math
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
def mat(name,c,metal=0,rough=.4):
 m=bpy.data.materials.new(name);m.use_nodes=True
 p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*c,1);p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
 return m
paint=mat('Body paint',(0.64,.055,.025),.48,.27)
# neutral subtle texture embedded in original GLB, so tint editing works
im=bpy.data.images.new('Neutral paint base',width=128,height=128)
im.pixels=[v for y in range(128) for x in range(128) for v in (.89+0.035*math.sin(x*.1)*math.sin(y*.1),)*3+(1,)]
im.pack()
n=paint.node_tree.nodes.new('ShaderNodeTexImage');n.image=im
paint.node_tree.links.new(n.outputs['Color'],paint.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
glass=mat('Smoked glass',(.025,.07,.095),.4,.14); rubber=mat('Tyre rubber',(.018,.02,.022),0,.85); metal=mat('Satin alloy',(.45,.49,.52),.8,.25); lamp=mat('Headlamp lens',(.8,.85,.9),.2,.17); black=mat('Grille and trim',(.025,.028,.03),.2,.55); tail=mat('Tail lamp',(.55,.016,.02),.25,.24)
def mesh(name,verts,faces,m,uvs=None):
 me=bpy.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update();o=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(o);o.data.materials.append(m)
 for p in me.polygons:p.use_smooth=True
 if uvs:
  layer=me.uv_layers.new(name='UVMap')
  for l in me.loops:layer.data[l.index].uv=uvs[l.vertex_index]
 return o
# X longitudinal (front -X), Y width, Z up. Smooth cross-section lofts; quad topology.
def loft(name,sections,m,N=64,steps=6):
 verts=[];uv=[];faces=[]
 def interp(vals,t):
  i=min(len(vals)-2,int(t));f=t-i;a=vals[max(0,i-1)];b=vals[i];c=vals[i+1];d=vals[min(len(vals)-1,i+2)]
  return .5*((2*b)+(-a+c)*f+(2*a-5*b+4*c-d)*f*f+(-a+3*b-3*c+d)*f*f*f)
 K=(len(sections)-1)*steps+1
 for j in range(K):
  x,w,z,h=[interp([s[k] for s in sections],j/steps) for k in range(4)]
  for i in range(N+1):
   a=2*math.pi*i/N;verts.append((x,w*math.cos(a),z+h*math.sin(a)));uv.append((j/(K-1),i/N))
 for j in range(K-1):
  for i in range(N):
   a=j*(N+1)+i;faces.append((a,a+1,a+N+2,a+N+1))
 faces += [tuple(reversed(range(N))),tuple((K-1)*(N+1)+i for i in range(N))]
 o=mesh(name,verts,faces,m,uv)
 # normals outward
 bpy.context.view_layer.objects.active=o;o.select_set(True);bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.mesh.normals_make_consistent(inside=False);bpy.ops.object.mode_set(mode='OBJECT');o.select_set(False)
 return o
body=loft('Sculpted body shell',[(-2.12,.38,.40,.10),(-1.98,.68,.45,.18),(-1.65,.88,.49,.24),(-1.2,.89,.53,.27),(-.5,.79,.46,.25),(.35,.82,.46,.25),(1.15,.9,.50,.28),(1.75,.81,.50,.23),(2.03,.57,.46,.16),(2.12,.22,.45,.07)],paint)
cabin=loft('Glazed canopy',[(-.91,.26,.65,.035),(-.62,.52,.78,.16),(-.2,.59,.84,.29),(.38,.56,.86,.29),(.85,.47,.76,.19),(1.22,.05,.66,.03)],glass)
roof=loft('Painted roof spine',[(-.39,.24,1.025,.045),(-.2,.47,1.075,.075),(.2,.47,1.105,.065),(.48,.35,1.06,.055),(.75,.08,.94,.025)],paint)
def sphere(name,pos,scale,m):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=40,ring_count=20,location=pos);o=bpy.context.object;o.name=name;o.scale=scale;o.data.materials.append(m)
 for p in o.data.polygons:p.use_smooth=True
 return o
def cyl(name,pos,r,depth,m,axis='Y'):
 bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=r,depth=depth,location=pos,rotation=(math.pi/2,0,0) if axis=='Y' else (0,math.pi/2,0));o=bpy.context.object;o.name=name;o.data.materials.append(m)
 b=o.modifiers.new('Rounded edge','BEVEL');b.width=.015;b.segments=3;o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
for x in (-1.35,1.29):
 for y in (-.79,.79):
  s=1 if y>0 else -1
  # toroidal wheel tyres
  bpy.ops.mesh.primitive_torus_add(major_segments=64,minor_segments=20,location=(x,y,.34),rotation=(math.pi/2,0,0),major_radius=.265,minor_radius=.085)
  o=bpy.context.object;o.name='Tyre';o.scale.z=1.33;o.data.materials.append(rubber)
  for p in o.data.polygons:p.use_smooth=True
  cyl('Alloy rim',(x,y+s*.045,.34),.235,.10,metal)
  cyl('Hub recess',(x,y+s*.101,.34),.185,.018,black)
  for a in range(5):
   ang=a*2*math.pi/5
   o=sphere('Cast spoke',(x+.11*math.cos(ang),y+s*.115,.34+.11*math.sin(ang)),(.13,.019,.031),metal);o.rotation_euler.y=-ang
  cyl('Centre lock',(x,y+s*.127,.34),.065,.04,metal)
for y in (-.48,.48):
 sphere('Headlight',(-1.89,y,.54),(.17,.16,.11),lamp)
 sphere('Tail lamp',(1.99,y,.49),(.05,.115,.055),tail)
sphere('Front intake',(-2.07,0,.39),(.06,.35,.075),black)
bpy.ops.export_scene.gltf(filepath='assets/Studio-01.glb',export_format='GLB',export_apply=True)

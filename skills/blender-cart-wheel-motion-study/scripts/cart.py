"""Original four-wheel cart proxy with rigid translation and rolling-radius relation."""
import math,re
import bpy

def num(v,lo,hi):
    if type(v) not in (int,float) or not lo<=v<=hi or not math.isfinite(v):raise ValueError("Invalid finite number")
    return float(v)
def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:raise ValueError("Invalid integer")
    return v
def mat(name,color):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*color,1);p.inputs["Roughness"].default_value=.65
    return m
def mesh(c,name,parent,verts,faces,materials,slots=None,loc=(0,0,0)):
    data=bpy.data.meshes.new(name);data.from_pydata(verts,[],faces);data.update()
    o=bpy.data.objects.new(name,data);c.objects.link(o);o.parent=parent;o.location=loc
    for m in materials:data.materials.append(m)
    if slots:
        for p,s in zip(data.polygons,slots):p.material_index=s
    return o
def box(c,name,parent,half,loc,m):
    x,y,z=half;v=[(a*x,b*y,d*z) for d in (-1,1) for b in (-1,1) for a in (-1,1)]
    return mesh(c,name,parent,v,[(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)],[m],loc=loc)
def disk(c,name,parent,r,half_y,loc,materials,marked=True):
    # Cylinder around local Y; distinct marked face sectors visibly reveal rotation.
    n=64;v=[(r*math.cos(i*2*math.pi/n),y,r*math.sin(i*2*math.pi/n)) for y in (-half_y,half_y) for i in range(n)]
    a=len(v);v.append((0,-half_y,0));b=len(v);v.append((0,half_y,0))
    faces=[];slots=[]
    for i in range(n):
        j=(i+1)%n
        faces.extend([(a,i,j),(b,n+j,n+i),(i,n+i,n+j,j)])
        marker=1 if marked and (i//8)%4==0 else 0
        slots.extend((marker,marker,0))
    return mesh(c,name,parent,v,faces,materials,slots,loc)
def linear(o):
    action=o.animation_data.action;curves=getattr(action,"fcurves",None)
    if curves is None:
        curves=[]
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:curves.extend(bag.fcurves)
    for curve in curves:
        for p in curve.keyframe_points:p.interpolation="LINEAR"
def create_cart_study(collection,*,name="CartStudy",wheel_radius=.25,body_length=1.5,body_width=.75,
                       distance=2.0,frame_start=1,frame_end=96,create_plane=True):
    if not isinstance(collection,bpy.types.Collection) or collection.library is not None:raise ValueError("Explicit local collection required")
    if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,40}",name) is None:raise ValueError("Invalid name")
    r=num(wheel_radius,.1,.55);L=num(body_length,.8,2.6);w=num(body_width,.45,1.5);dist=num(distance,.3,8)
    first=integer(frame_start,1,100000);last=integer(frame_end,1,100000);span=last-first
    if type(create_plane) is not bool or not 12<=span<=360 or 2*r>=.64*L or dist/r/span>.35:raise ValueError("Invalid spacing or sampled movement")
    keys=("Root","Body","SideL","SideR","EndF","EndB","AxleF","AxleB","WheelFL","WheelFR","WheelBL","WheelBR","Plane")
    ids={k:f"{name}_{k}" for k in keys};mids=[name+"_WoodMat",name+"_WheelMat",name+"_MarkerMat",name+"_AxleMat",name+"_GroundMat"]
    if any(bpy.data.objects.get(x) or bpy.data.meshes.get(x) for x in ids.values()) or any(bpy.data.materials.get(x) for x in mids):raise ValueError("Existing data conflict")
    bodymat=mat(mids[0],(.39,.23,.12));wheelmat=mat(mids[1],(.12,.14,.14));markmat=mat(mids[2],(.67,.48,.23));axlemat=mat(mids[3],(.25,.29,.30))
    root=bpy.data.objects.new(ids["Root"],None);collection.objects.link(root)
    bed_z=2*r+.09;body=box(collection,ids["Body"],root,(L/2,w/2,.07),(0,0,bed_z),bodymat)
    for side,sign in (("L",-1),("R",1)):
        box(collection,ids["Side"+side],root,(L/2,.033,.11),(0,sign*(w/2-.033),bed_z+.18),bodymat)
    for side,sign in (("F",1),("B",-1)):
        box(collection,ids["End"+side],root,(.035,w/2,.11),(sign*(L/2-.035),0,bed_z+.18),bodymat)
    half_t=.16*r;wheel_y=w/2+half_t+.018;axle_x=.32*L;wheels=[];axles=[]
    for end,sgn in (("F",1),("B",-1)):
        axle=disk(collection,ids["Axle"+end],root,.14*r,wheel_y,(sgn*axle_x,0,r),[axlemat],False)
        axles.append(axle)
        for side,y_sign in (("L",-1),("R",1)):
            wheel=disk(collection,ids["Wheel"+end+side],root,r,half_t,(sgn*axle_x,y_sign*wheel_y,r),[wheelmat,markmat])
            wheel.rotation_mode="XYZ"
            wheel.rotation_euler=(0,0,0);wheel.keyframe_insert("rotation_euler",frame=first,group="Wheel rolling")
            wheel.rotation_euler=(0,dist/r,0);wheel.keyframe_insert("rotation_euler",frame=last,group="Wheel rolling")
            linear(wheel);wheels.append(wheel)
    root.location=(0,0,0);root.keyframe_insert("location",frame=first,group="Rigid cart travel")
    root.location=(dist,0,0);root.keyframe_insert("location",frame=last,group="Rigid cart travel");linear(root)
    plane=None
    if create_plane:
        g=mat(mids[4],(.24,.21,.17));side=w+1;margin=L+1
        plane=mesh(collection,ids["Plane"],None,[(-margin,-side,0),(dist+margin,-side,0),(dist+margin,side,0),(-margin,side,0)],[(0,1,2,3)],[g])
    return {"root":root,"body":body,"wheels":tuple(wheels),"axles":tuple(axles),"plane":plane,
            "radius":r,"distance":dist,"frame_start":first,"frame_end":last,"axle_spacing":2*axle_x,"wheel_spacing":2*wheel_y}

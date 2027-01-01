"""Original marked sphere, straight planar translation, and no-slip kinematic relation."""
import math
import re
import bpy

def number(value,lo,hi,label):
    if type(value) not in (int,float) or not lo<=value<=hi or not math.isfinite(value):
        raise ValueError(f"{label}: invalid number")
    return float(value)

def integer(value,lo,hi,label):
    if type(value) is not int or not lo<=value<=hi:raise ValueError(f"{label}: invalid integer")
    return value

def material(name,color):
    mat=bpy.data.materials.new(name);mat.diffuse_color=(*color,1);mat.use_nodes=True
    node=mat.node_tree.nodes.get("Principled BSDF")
    node.inputs["Base Color"].default_value=(*color,1);node.inputs["Metallic"].default_value=0
    node.inputs["Roughness"].default_value=.70
    return mat

def empty(collection,name,parent=None,location=(0,0,0)):
    obj=bpy.data.objects.new(name,None);collection.objects.link(obj)
    obj.parent=parent;obj.location=location;obj.empty_display_size=.06
    return obj

def mesh_object(collection,name,vertices,faces,materials,parent=None,face_indices=None):
    data=bpy.data.meshes.new(name);data.from_pydata(vertices,[],faces);data.update()
    obj=bpy.data.objects.new(name,data);collection.objects.link(obj);obj.parent=parent
    for mat in materials:data.materials.append(mat)
    if face_indices:
        for poly,slot in zip(data.polygons,face_indices):poly.material_index=slot
    return obj

def linear_action(obj):
    action=obj.animation_data.action
    curves=getattr(action,"fcurves",None)
    if curves is None:
        curves=[]
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:curves.extend(bag.fcurves)
    for curve in curves:
        for p in curve.keyframe_points:p.interpolation="LINEAR"

def create_rolling_study(collection,*,name="RollingStudy",radius=.35,distance=2.0,
                         speed=.6,fps=24,frame_start=1,direction=0,create_plane=True):
    """Create a newly marked sphere with linear coordinated rolling over Z=0."""
    if not isinstance(collection,bpy.types.Collection) or collection.library is not None:
        raise ValueError("Explicit local collection required")
    if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,40}",name) is None:
        raise ValueError("Invalid study name")
    radius=number(radius,.05,2,"radius");distance=number(distance,.1,10,"distance")
    speed=number(speed,.05,5,"speed");fps=integer(fps,12,60,"fps")
    first=integer(frame_start,1,100000,"frame_start")
    direction=math.radians(number(direction,-360,360,"direction"))
    if type(create_plane) is not bool:raise ValueError("create_plane must be boolean")
    span=math.ceil(distance*fps/speed)
    if not 2<=span<=1200 or first+span>100000:raise ValueError("Derived span outside supported range")
    last=first+span
    ids={s:f"{name}_{s}" for s in ("Root","RollAxis","Sphere","Plane")}
    mat_ids={s:f"{name}_{s}" for s in ("Teal","Cream","WarmAccent","Ground")}
    if any(bpy.data.objects.get(n) or bpy.data.meshes.get(n) for n in ids.values()) or any(bpy.data.materials.get(n) for n in mat_ids.values()):
        raise ValueError("Study name conflicts with existing data")
    teal=material(mat_ids["Teal"],(.085,.31,.40));cream=material(mat_ids["Cream"],(.78,.68,.45))
    accent=material(mat_ids["WarmAccent"],(.52,.20,.095))
    dx,dy=math.cos(direction),math.sin(direction)
    root=empty(collection,ids["Root"],location=(0,0,radius))
    axis=empty(collection,ids["RollAxis"],root);axis.rotation_euler=(0,0,direction)
    # Dense symmetric sphere geometry; distinct broad colored patches make rolling visible.
    rings=32;segments=48;verts=[(0,0,-radius)];faces=[];slots=[]
    for r in range(1,rings):
        phi=-math.pi/2+math.pi*r/rings
        for k in range(segments):
            a=2*math.pi*k/segments
            verts.append((radius*math.cos(phi)*math.cos(a),
                          radius*math.cos(phi)*math.sin(a),radius*math.sin(phi)))
    top=len(verts);verts.append((0,0,radius))
    for k in range(segments):
        nxt=(k+1)%segments
        faces.append((0,1+nxt,1+k));slots.append(2 if k<8 else 0)
        for r in range(rings-2):
            q=1+r*segments+k;p=1+r*segments+nxt
            faces.append((q,p,p+segments,q+segments))
            # Two offset belts with one asymmetrical warm accent, not a known logo.
            slots.append(2 if (5<=k<=11 and 10<=r<=19) else 1 if ((k//8+r//8)%3==0) else 0)
        start=1+(rings-2)*segments
        faces.append((start+k,start+nxt,top));slots.append(1 if k>=30 else 0)
    sphere=mesh_object(collection,ids["Sphere"],verts,faces,[teal,cream,accent],axis,slots)
    for poly in sphere.data.polygons:poly.use_smooth=True
    root.location=(0,0,radius);root.keyframe_insert("location",frame=first,group="Straight rolling path")
    root.location=(distance*dx,distance*dy,radius);root.keyframe_insert("location",frame=last,group="Straight rolling path")
    sphere.rotation_mode="XYZ"
    sphere.rotation_euler=(0,0,0);sphere.keyframe_insert("rotation_euler",frame=first,group="Rolling angle")
    sphere.rotation_euler=(0,distance/radius,0);sphere.keyframe_insert("rotation_euler",frame=last,group="Rolling angle")
    linear_action(root);linear_action(sphere)
    ground=None
    if create_plane:
        g=material(mat_ids["Ground"],(.20,.16,.12))
        margin=radius*2+.5;side=radius*2+.7
        verts=[]
        for along,cross in [(-margin,-side),(distance+margin,-side),(distance+margin,side),(-margin,side)]:
            verts.append((along*dx-cross*dy,along*dy+cross*dx,0))
        ground=mesh_object(collection,ids["Plane"],verts,[(0,1,2,3)],[g])
    return {"root":root,"axis":axis,"sphere":sphere,"plane":ground,"radius":radius,
            "distance":distance,"frame_start":first,"frame_end":last,"fps":fps,
            "actual_speed":distance*fps/span,"angle_radians":distance/radius}

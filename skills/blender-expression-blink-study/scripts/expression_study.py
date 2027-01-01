"""Original procedural cartoon face deformation study, with no external assets."""
import math
import random
import re
import bpy

def int_range(value, lo, hi, label):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(f"{label}: invalid integer")
    return value

def mesh_object(collection,name,verts,faces,material,face_materials=None):
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces);mesh.update()
    obj=bpy.data.objects.new(name,mesh);collection.objects.link(obj)
    for mat in material:mesh.materials.append(mat)
    if face_materials is not None:
        for poly,slot in zip(mesh.polygons,face_materials):poly.material_index=slot
    return obj

def material(name,color,roughness=.74):
    mat=bpy.data.materials.new(name);mat.diffuse_color=(*color,1)
    mat.use_nodes=True
    bsdf=mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value=(*color,1)
    bsdf.inputs["Metallic"].default_value=0
    bsdf.inputs["Roughness"].default_value=roughness
    return mat

def shape(obj,name,coords):
    key=obj.shape_key_add(name=name)
    for p,co in zip(key.data,coords):p.co=co
    return key

def keyframes(key,points):
    for f,value in points:
        key.value=value
        key.keyframe_insert("value",frame=f,group="Expression study weights")

def linear_interpolation(obj):
    action=obj.data.shape_keys.animation_data.action
    curves=getattr(action,"fcurves",None)
    if curves is None:
        curves=[]
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:curves.extend(bag.fcurves)
    for curve in curves:
        for point in curve.keyframe_points:point.interpolation="LINEAR"

def create_expression_study(collection,*,name="FaceStudy",seed=0,
                            frame_start=1,frame_end=96,blink_frames=(15,68),blink_half_width=3):
    """Create a fresh toy-like face study; never modify existing named data."""
    if not isinstance(collection,bpy.types.Collection) or collection.library is not None:
        raise ValueError("Explicit local collection required")
    if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,40}",name) is None:
        raise ValueError("Invalid study name")
    seed=int_range(seed,0,65535,"seed")
    first=int_range(frame_start,1,100000,"frame_start");last=int_range(frame_end,1,100000,"frame_end")
    half=int_range(blink_half_width,1,12,"blink_half_width")
    if not 12<=last-first<=600:raise ValueError("Animation span must be 12..600 frames")
    if type(blink_frames) not in (list,tuple) or len(blink_frames)>24:raise ValueError("Invalid blink list")
    prev=None
    for f in blink_frames:
        int_range(f,first+half,last-half,"blink center")
        if prev is not None and f-prev<=2*half:raise ValueError("Blink intervals overlap")
        prev=f
    object_ids=[f"{name}_{s}" for s in ("Head","EyeL","EyeR","Mouth","BrowL","BrowR")]
    material_ids=[f"{name}_{s}" for s in ("Skin","Ink","Sclera","Iris","Glint")]
    if any(bpy.data.objects.get(n) or bpy.data.meshes.get(n) for n in object_ids) or any(bpy.data.materials.get(n) for n in material_ids):
        raise ValueError("Study name conflicts with existing data")
    rng=random.Random(seed)
    skin=material(material_ids[0],(.47+rng.uniform(-.035,.035),.27,.14))
    ink=material(material_ids[1],(.035,.020,.016))
    sclera=material(material_ids[2],(.89,.85,.75),.62)
    iris=material(material_ids[3],(.095,.20+rng.uniform(-.015,.015),.12),.53)
    glint=material(material_ids[4],(.98,.96,.90),.40)
    # Closed ellipsoid head, explicit pole/ring topology, independent context-free geometry.
    a,b,c=.83,.43,.94
    rings=20;segments=40;verts=[(0,0,1.16-c)];faces=[]
    for r in range(1,rings):
        phi=-math.pi/2+math.pi*r/rings
        for k in range(segments):
            az=2*math.pi*k/segments
            verts.append((a*math.cos(phi)*math.cos(az),b*math.cos(phi)*math.sin(az),1.16+c*math.sin(phi)))
    top=len(verts);verts.append((0,0,1.16+c))
    for k in range(segments):
        faces.append((0,1+(k+1)%segments,1+k))
        for r in range(rings-2):
            q=1+r*segments+k; nxt=1+r*segments+(k+1)%segments
            faces.append((q,nxt,nxt+segments,q+segments))
        last_ring=1+(rings-2)*segments
        faces.append((last_ring+k,last_ring+(k+1)%segments,top))
    head=mesh_object(collection,object_ids[0],verts,faces,[skin])
    for poly in head.data.polygons:poly.use_smooth=True
    opening=[(first,0.0)]
    for center in blink_frames:
        opening.extend([(center-half,0.0),(center,1.0),(center+half,0.0)])
    opening.append((last,0.0))
    opening=sorted(dict(opening).items())
    eyes=[]
    for i,side in enumerate((-1,1)):
        center_x=side*.31;center_z=1.39
        eye_verts=[];eye_faces=[];ids=[]
        w=.191+rng.uniform(-.008,.008);h=.225+rng.uniform(-.010,.010)
        # Stacked elliptical discs facing camera at -Y, with small convex ring relief.
        def disc(x,z,y,rx,rz,slot):
            base=len(eye_verts);eye_verts.append((center_x+x,y-.008,center_z+z))
            n=32
            for j in range(n):
                q=2*math.pi*j/n
                eye_verts.append((center_x+x+rx*math.cos(q),y,center_z+z+rz*math.sin(q)))
            for j in range(n):
                eye_faces.append((base,base+1+j,base+1+(j+1)%n));ids.append(slot)
        disc(0,0,-.435,w*1.08,h*1.03,0)
        disc(0,0,-.449,w,h*.94,1)
        disc(.018,0,-.463,w*.55,h*.62,2)
        disc(.018,0,-.475,w*.27,h*.37,0)
        disc(-.018,.056,-.487,w*.115,h*.12,3)
        eye=mesh_object(collection,object_ids[i+1],eye_verts,eye_faces,[ink,sclera,iris,glint],ids)
        eye.shape_key_add(name="Basis")
        closed=[(x,y,center_z+(z-center_z)*.045) for x,y,z in eye_verts]
        blink=shape(eye,"Blink",closed);keyframes(blink,opening);linear_interpolation(eye)
        eyes.append(eye)
    # Expression ribbons. The keyframes alter visible vertices rather than eye/face object transforms.
    def ribbon(name,cx,y,cz,width,thick,kind):
        base=[];smile=[];concern=[];indices=[]
        for k in range(17):
            t=-1+2*k/16
            x=cx+t*width/2
            if kind=="mouth":
                neutral=cz-.016*(1-t*t)
                happy=cz+.084*t*t-.055
                worried=cz-.075*t*t+.045
            else:
                neutral=cz+.022*(1-t*t)
                happy=cz+.035+.055*(1-t*t)
                worried=cz+.055*(-t if cx>0 else t)-.015
            for side in (-1,1):
                offset=side*thick*(1-.4*abs(t))/2
                base.append((x,y,neutral+offset));smile.append((x,y,happy+offset));concern.append((x,y,worried+offset))
            if k:
                q=2*(k-1);indices.append((q,q+2,q+3,q+1))
        obj=mesh_object(collection,name,base,indices,[ink])
        obj.shape_key_add(name="Basis")
        a=shape(obj,"Smile",smile);b=shape(obj,"Concern",concern)
        # Ensure distinct neutral and expression beats at bounded span minimum 12 frames.
        times=[first,first+round((last-first)*.23),first+round((last-first)*.47),
               first+round((last-first)*.72),last]
        keyframes(a,list(zip(times,[0,1,0,0,0])))
        keyframes(b,list(zip(times,[0,0,0,1,0])))
        linear_interpolation(obj)
        return obj
    mouth=ribbon(object_ids[3],0,-.423,.84,.46,.047,"mouth")
    brows=[ribbon(object_ids[4],-.31,-.401,1.70,.31,.044,"brow"),
           ribbon(object_ids[5],.31,-.401,1.70,.31,.044,"brow")]
    return {"head":head,"eyes":tuple(eyes),"mouth":mouth,"brows":tuple(brows)}

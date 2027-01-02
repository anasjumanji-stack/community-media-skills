#!/usr/bin/env python3
"""Generate a small, strictly checked, original OBJ foliage mesh."""
import argparse
import hashlib
import json
import math
import random
import sys


def validate(data, anchors):
    """Validate the emitted subset, not arbitrary third-party OBJ files."""
    verts, faces = [], []
    for line in data.decode("ascii").splitlines():
        p = line.split()
        if not p or p[0] == "#":
            continue
        if p[0] == "v" and len(p) == 4:
            v = tuple(map(float, p[1:]))
            if not all(math.isfinite(x) for x in v):
                raise ValueError("nonfinite coordinate")
            verts.append(v)
        elif p[0] == "f" and len(p) == 4:
            faces.append(tuple(map(int, p[1:])))
        else:
            raise ValueError("unexpected OBJ record")
    if not verts or not faces:
        raise ValueError("empty mesh")
    graph = {i: set() for i in range(1, len(verts) + 1)}
    face_sets = set()
    for f in faces:
        if len(set(f)) != 3 or not all(i in graph for i in f):
            raise ValueError("invalid face index")
        key = tuple(sorted(f))
        if key in face_sets:
            raise ValueError("duplicate triangular face")
        face_sets.add(key)
        a, b, c = (verts[i - 1] for i in f)
        u, v = (tuple(j-i for i,j in zip(a,k)) for k in (b,c))
        cross = (u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0])
        if math.fsum(x*x for x in cross) <= 1e-16:
            raise ValueError("degenerate triangle")
        for i,j in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
            graph[i].add(j); graph[j].add(i)
    seen = {1}
    stack = [1]
    while stack:
        nxt = graph[stack.pop()] - seen
        seen.update(nxt)
        stack.extend(nxt)
    if len(seen) != len(verts):
        raise ValueError("disconnected or unused vertex")
    for root, first, tip, blade in anchors:
        if not all(i in graph for i in (root, first, tip, blade)):
            raise ValueError("attachment index missing")
        if first not in graph[root] or blade not in graph[tip]:
            raise ValueError("attachment edge missing")
    return {"vertices": len(verts), "faces": len(faces), "connected_components": 1,
            "attachment_edges": len(anchors)*2,
            "obj_sha256": hashlib.sha256(data).hexdigest()}


def generate(branches, seed):
    if not 3 <= branches <= 12 or not 0 <= seed <= 4294967295:
        raise ValueError("branches must be 3..12 and seed uint32")
    rng = random.Random(seed)
    verts, faces, anchors = [], [], []
    def add(v):
        verts.append(v); return len(verts)
    def tri(a,b,c):
        faces.append((a,b,c))
    sides = 6
    rings = []
    for level in range(branches+2):
        z = level * 0.18
        r = 0.046*(1-0.65*level/(branches+1))
        rings.append([add((r*math.cos(a*math.tau/sides)+0.009*math.sin(z*1.5),
                           r*math.sin(a*math.tau/sides), z)) for a in range(sides)])
    for r,s in zip(rings,rings[1:]):
        for k in range(sides):
            j=(k+1)%sides
            tri(r[k],r[j],s[j]); tri(r[k],s[j],s[k])
    for k in range(1,sides-1):
        tri(rings[0][0],rings[0][k+1],rings[0][k])
        tri(rings[-1][0],rings[-1][k],rings[-1][k+1])
    for level in range(1,branches+1):
        side=(2*level+rng.randrange(2))%sides
        root=rings[level][side]
        x,y,z=verts[root-1]
        theta=side*math.tau/sides+rng.uniform(-0.11,0.11)
        dx,dy=math.cos(theta),math.sin(theta)
        lx,ly=-dy,dx
        extent=rng.uniform(0.19,0.34)
        up=rng.uniform(0.07,0.17)
        cross=[]
        for k in range(sides):
            a=k*math.tau/sides
            off=0.013*math.cos(a)
            cross.append(add((x+extent*.58*dx+off*lx,y+extent*.58*dy+off*ly,
                              z+up*.58+0.013*math.sin(a))))
        tip=add((x+extent*dx,y+extent*dy,z+up))
        for k in range(sides):
            j=(k+1)%sides
            tri(root,cross[j],cross[k]); tri(cross[k],cross[j],tip)
        tx,ty,tz=verts[tip-1]
        half=rng.uniform(.045,.075)
        reach=rng.uniform(.11,.18)
        left=add((tx+reach*.52*dx+half*lx,ty+reach*.52*dy+half*ly,tz+.025))
        right=add((tx+reach*.52*dx-half*lx,ty+reach*.52*dy-half*ly,tz+.025))
        apex=add((tx+reach*dx,ty+reach*dy,tz+.062))
        tri(tip,left,apex); tri(tip,apex,right)
        anchors.append((root,cross[0],tip,left))
    out=["# Original connected foliage mesh"]
    out += ["v %.8f %.8f %.8f"%v for v in verts]
    out += ["f %d %d %d"%f for f in faces]
    data=("\n".join(out)+"\n").encode("ascii")
    receipt=validate(data,anchors)
    receipt.update({"seed":seed,"branches":branches,"anchors":anchors})
    return data,receipt


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--branches",type=int,default=7)
    p.add_argument("--seed",type=int,default=194)
    args=p.parse_args(argv)
    try:
        data,receipt=generate(args.branches,args.seed)
    except (ValueError,UnicodeError) as error:
        print(str(error),file=sys.stderr)
        return 2
    sys.stdout.buffer.write(data)
    print(json.dumps(receipt,separators=(",",":")),file=sys.stderr)
    return 0


if __name__=="__main__":
    raise SystemExit(main())

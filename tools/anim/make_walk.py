# Blender(bpy)로 사람 걷기 동작을 처음부터 만든다. 외부 동작 자료를 쓰지 않는다.
#   python make_walk.py -- <tools/models/src/Casual_Male.glb> <app/src/main/assets/pack_walk.js> [미리보기.png]
# 결과는 뼈마다 "기준 자세에서 돌아간 양(세계 좌표, glTF 축)"과 골반 · 발의 자리라, 뼈 축 방식이 달라도 그대로 옮길 수 있다.
import bpy, sys, math, json
from mathutils import Quaternion, Vector, Matrix
args = sys.argv[sys.argv.index('--') + 1:]; SRC, OUT = args[0], args[1]; PREVIEW = args[2] if len(args) > 2 else None
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=SRC)
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); sc = bpy.context.scene
sc.render.fps = 30; N = 27                      # 한 걸음 주기 0.9초
arm.animation_data_create()
for t in list(arm.animation_data.nla_tracks): arm.animation_data.nla_tracks.remove(t)
arm.animation_data.action = bpy.data.actions.new('WalkNew')
B = arm.pose.bones; REST = {b.name: (b.head_local.copy(), b.matrix_local.to_quaternion()) for b in arm.data.bones}
head = lambda n: REST[n][0]
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))     # 모형은 -Y 를 본다. 왼쪽이 +X
rot = lambda axis, a: Quaternion(axis, a)
# 다리 길이와 기준 발목
L1 = (head('LowerLeg.L') - head('UpperLeg.L')).length
ANK = {s: arm.data.bones['LowerLeg.' + s].tail_local.copy() for s in 'LR'}
L2 = (ANK['L'] - head('LowerLeg.L')).length
A, LIFT, STANCE = .40, .17, .60                 # 발이 앞뒤로 가는 거리의 절반, 드는 높이, 디딤 비율
smooth = lambda t: t * t * (3 - 2 * t)
def foot(p):                                    # 한 발의 (앞으로, 위로, 발끝 각도(+면 들림))
    if p < STANCE:
        u = p / STANCE; f = A - 2 * A * u; up = .045 * smooth(max(0, (p - .42) / (STANCE - .42)))
        pitch = .28 * (1 - smooth(min(1, u / .18))) - .5 * smooth(max(0, (u - .68) / .32))
    else:
        u = (p - STANCE) / (1 - STANCE); m = -2 * A / STANCE * (1 - STANCE)
        u2, u3 = u * u, u * u * u
        f = (2*u3 - 3*u2 + 1) * -A + (u3 - 2*u2 + u) * m + (-2*u3 + 3*u2) * A + (u3 - u2) * m
        up = .045 * (1 - smooth(min(1, u * 2))) + LIFT * math.sin(math.pi * u) ** 1.2
        pitch = -.5 + .78 * smooth(u)
    return f, up, pitch
def solve(hip, ankle):                          # 두 마디 다리: 허벅지와 정강이가 향할 방향(옆에서 본 면)
    d = ankle - hip; r = min(d.length, (L1 + L2) * .999); d.normalize()
    a = math.acos(max(-1, min(1, (L1*L1 + r*r - L2*L2) / (2 * L1 * r))))
    up_dir = rot(X, -a) @ d                     # 무릎이 앞(-Y)으로 나오는 쪽
    knee = hip + up_dir * L1; lo = (hip + d * r - knee).normalized()
    return up_dir, lo
def pose(p):
    D, T = {}, {}                               # D: 기준에서 돌린 양, T: 자리(있는 뼈만)
    w = 2 * math.pi * p
    bob = -.062 - .034 * math.cos(2 * w); sway = .035 * math.sin(w)
    T['Body'] = head('Body') + Vector((sway, 0, bob))
    yaw = .09 * math.cos(w)                     # 골반은 나가는 다리 쪽으로, 가슴은 반대로
    lean = rot(X, .06)
    D['Body'] = Quaternion()
    D['Hips'] = rot(Z, -yaw) @ rot(Y, .035 * math.sin(w))
    D['Abdomen'] = lean @ rot(Z, -yaw * .2)
    D['Torso'] = lean @ rot(X, .02 * math.cos(2 * w)) @ rot(Z, yaw * .8)
    D['Neck'] = rot(X, .045) @ rot(Z, yaw * .3)
    D['Head'] = rot(X, .02 - .03 * math.cos(2 * w - .6))
    for s, sign, off in (('L', 1, 0.0), ('R', -1, 0.5)):
        q = (p + off) % 1
        f, up, pitch = foot(q)
        ankle = Vector((ANK[s].x, ANK[s].y - f, ANK[s].z + up))
        hip = T['Body'] + (head('UpperLeg.' + s) - head('Body'))
        ud, ld = solve(hip, ankle)
        rest_u = (head('LowerLeg.' + s) - head('UpperLeg.' + s)).normalized(); rest_l = (ANK[s] - head('LowerLeg.' + s)).normalized()
        D['UpperLeg.' + s] = rest_u.rotation_difference(ud); D['LowerLeg.' + s] = rest_l.rotation_difference(ld)
        fq = rot(X, -pitch); D['Foot.' + s] = fq
        reach = hip + ud * L1 + ld * L2         # 실제로 닿는 발목
        T['Foot.' + s] = reach + fq @ (head('Foot.' + s) - ANK[s])
        # 팔: 수평(T) 자세를 내려 옆에 붙이고, 같은 쪽 다리와 반대로 흔든다
        swing = -.52 * math.cos(2 * math.pi * q - .25)       # +면 앞으로
        down = rot(Y, sign * 1.27)
        side = rot(Z, sign * 0.0)
        ua = rot(X, -swing) @ side @ down
        D['Shoulder.' + s] = rot(Z, yaw * .8) @ rot(Y, sign * .12)
        D['UpperArm.' + s] = ua
        bend = .28 + .34 * max(0, swing) / .52
        D['LowerArm.' + s] = rot(X, -(swing + bend)) @ down
        D['Fist.' + s] = rot(X, -(swing + bend + .08)) @ down
    return D, T
ORDER = []
def walk_tree(b):
    if b.name.startswith('PoleTarget'): return
    ORDER.append(b.name)
    for c in b.children: walk_tree(c)
for b in arm.data.bones:
    if b.parent is None: walk_tree(b)
# 키프레임
for fr in range(N + 1):
    sc.frame_set(fr); D, T = pose((fr / N) % 1)
    for n in ORDER:
        if n not in D: continue
        pb = B[n]; pb.rotation_mode = 'QUATERNION'; bpy.context.view_layer.update()
        loc = T.get(n, pb.head.copy())
        pb.matrix = Matrix.LocRotScale(loc, D[n] @ REST[n][1], Vector((1, 1, 1)))
        bpy.context.view_layer.update()
        pb.keyframe_insert('rotation_quaternion', frame=fr)
        if n in T: pb.keyframe_insert('location', frame=fr)
# Blender 가 계산한 결과를 다시 읽어 낸다
KEEP = [n for n in ORDER if n in pose(0)[0]]
rotv = {n.replace('.', ''): [] for n in KEEP}; posv = {n: [] for n in ('Body', 'FootL', 'FootR')}
def g_q(q): return [round(q.x, 5), round(q.z, 5), round(-q.y, 5), round(q.w, 5)]
def g_v(v): return [round(v.x, 5), round(v.z, 5), round(-v.y, 5)]
for fr in range(N + 1):
    sc.frame_set(fr); bpy.context.view_layer.update()
    for n in KEEP:
        q = B[n].matrix.to_quaternion() @ REST[n][1].inverted()
        a = rotv[n.replace('.', '')]; v = g_q(q)
        if a and sum(x * y for x, y in zip(a[-4:], v)) < 0: v = [-x for x in v]
        a.extend(v)
    for k, n in (('Body', 'Body'), ('FootL', 'Foot.L'), ('FootR', 'Foot.R')):
        posv[k].extend(g_v(B[n].head))
data = {'dur': N / 30, 'speed': round(2 * A / (STANCE * N / 30), 4), 'n': N + 1, 'leg': round(L1 + L2, 5), 'rot': rotv, 'pos': posv}
open(OUT, 'w').write('// tools/anim/make_walk.py 로 만든 걷기 동작(Blender). 손으로 고치지 않는다.\nwindow.PACK_WALK = ' + json.dumps(data, separators=(',', ':')) + ';\n')
print('OK bones', len(rotv), 'frames', N + 1, 'speed u/s', round(2 * A / (STANCE * N / 30), 3))
if PREVIEW:                                     # 옆모습 8장을 한 줄로
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 6; sc.render.resolution_x = 240; sc.render.resolution_y = 320; sc.render.film_transparent = False
    for o in bpy.data.objects:
        if o.name.startswith('Icosphere'): o.hide_render = True
    wd = bpy.data.worlds.new('w'); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes['Background'].inputs[0].default_value = (.6, .75, .9, 1)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = 3.6; cam.location = (8, 0, 1.6); cam.rotation_euler = (math.pi / 2, 0, math.pi / 2)
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(sun); sun.rotation_euler = (.6, .8, 0); sun.data.energy = 2.5
    for i in range(8):
        sc.frame_set(round(i * N / 8)); sc.render.filepath = PREVIEW.replace('.png', '_%d.png' % i); bpy.ops.render.render(write_still=True)

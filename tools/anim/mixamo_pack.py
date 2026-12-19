# Mixamo 에서 받은 동작(FBX, 스킨 없이)을 게임용 묶음으로 만든다.
#   /opt/bpy-venv/bin/python mixamo_pack.py -- <출력.glb> <게임 동작 이름>=<파일.fbx>[@첫 프레임-끝 프레임] ...
# 지금 묶음은 build_anim.sh 가 만든다. 파일 이름 뒤에 @14-38 처럼 적으면 그 구간만 쓴다
# 뼈 이름을 게임의 사람 뼈 이름으로 바꾸고 손가락 뼈는 지운 뒤, 동작마다 NLA 트랙 하나로 내보낸다. 게임이 이 뼈대의 동작을 주인공 뼈대에 옮겨 붙인다(rigBorrow)
import bpy, sys
out = sys.argv[sys.argv.index('--') + 1]; pairs = [a.split('=', 1) for a in sys.argv[sys.argv.index('--') + 2:]]
MAP = {'Hips': 'Hips', 'Spine': 'Abdomen', 'Spine1': 'Spine1', 'Spine2': 'Torso', 'Neck': 'Neck', 'Head': 'Head', 'LeftShoulder': 'ShoulderL', 'LeftArm': 'UpperArmL', 'LeftForeArm': 'LowerArmL', 'LeftHand': 'FistL', 'RightShoulder': 'ShoulderR', 'RightArm': 'UpperArmR', 'RightForeArm': 'LowerArmR', 'RightHand': 'FistR',
       'LeftUpLeg': 'UpperLegL', 'LeftLeg': 'LowerLegL', 'LeftFoot': 'FootL', 'LeftToeBase': 'ToeL', 'RightUpLeg': 'UpperLegR', 'RightLeg': 'LowerLegR', 'RightFoot': 'FootR', 'RightToeBase': 'ToeR'}
bpy.ops.wm.read_factory_settings(use_empty=True)
main = None; acts = []
for name, f in pairs:
    cut = None
    if '@' in f.rsplit('/', 1)[-1]: f, c = f.rsplit('@', 1); cut = [int(v) for v in c.split('-')]
    before = set(bpy.data.objects); nact = set(bpy.data.actions); bpy.ops.import_scene.fbx(filepath=f)
    arm = [o for o in bpy.data.objects if o not in before and o.type == 'ARMATURE'][0]; act = [a for a in bpy.data.actions if a not in nact][0]; act.name = name
    for b in arm.data.bones:
        k = b.name.split(':')[-1]; b.name = MAP.get(k, 'x_' + k)          # 이 뼈대에 물린 동작의 경로도 함께 바뀐다
    acts.append((name, act, cut))
    if main is None: main = arm
    else:
        for o in [o for o in bpy.data.objects if o not in before]: bpy.data.objects.remove(o, do_unlink=True)
bpy.context.view_layer.objects.active = main; main.select_set(True); bpy.ops.object.mode_set(mode='EDIT')
for eb in [e for e in main.data.edit_bones if e.name.startswith('x_')]: main.data.edit_bones.remove(eb)
bpy.ops.object.mode_set(mode='OBJECT')
ad = main.animation_data or main.animation_data_create(); ad.action = None
for name, act, cut in acts:
    tr = ad.nla_tracks.new(); tr.name = name; st = tr.strips.new(name, int(act.frame_range[0]), act)
    if cut: st.action_frame_start, st.action_frame_end = cut; st.frame_start = 1; st.frame_end = 1 + cut[1] - cut[0]
    try:
        if act.slots: st.action_slot = act.slots[0]
    except Exception as e: print('SLOT', e)
    print('CLIP', name, tuple(act.frame_range))
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_animations=True, export_animation_mode='NLA_TRACKS', export_force_sampling=True, export_frame_step=2, export_optimize_animation_size=True, export_materials='NONE', export_yup=True)
print('EXPORT OK')

#!/bin/sh
# Mixamo 에서 받은 동작(FBX, 스킨 없이)을 pack_anim.js 로 묶는다. 원본 FBX 는 저장소에 넣지 않는다(재배포 불가).
#   build_anim.sh <FBX 가 있는 폴더> <작업 폴더> <pack_anim.js 경로>
# 게임 동작 이름 = Mixamo 파일. 맞는 동작은 맞는 순간 앞뒤만 잘라 쓴다
M=$1; W=$2; OUT=$3; HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p "$W"
/opt/bpy-venv/bin/python -I "$HERE/mixamo_pack.py" -- "$W/mixamo.glb" "Idle=$M/Breathing Idle.fbx" "Walk=$M/Walking.fbx" "Run=$M/Running.fbx" "Shoot_OneHanded=$M/Gunplay (1).fbx" "SwordSlash=$M/Sword And Shield Slash.fbx" "RecieveHit=$M/Walking Hit Reaction.fbx@3-21" "Defeated=$M/Defeated.fbx" 2>&1 | grep -E "CLIP|EXPORT|Error"
python3 -I -c "
import base64, sys
open(sys.argv[2], 'w').write(\"window.PACK_ANIM = { mixamo: '\" + base64.b64encode(open(sys.argv[1], 'rb').read()).decode() + \"' };\n\")" "$W/mixamo.glb" "$OUT"
ls -la "$OUT"

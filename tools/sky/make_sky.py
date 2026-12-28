# 낮 하늘 HDRI(등장방형, 선형 고명암)를 직접 만들어 pack_sky.js 로 묶는다. 외부 사진 · 자료를 쓰지 않는다.
#   python make_sky.py <app/src/main/assets/pack_sky.js> [미리보기.png]     (numpy, Pillow 필요)
# 한 장의 PNG 에 위쪽 절반은 색, 아래쪽 절반은 밝기 배수(0..8)를 담는다(RGBM). 게임의 셰이더가 다시 곱해 읽는다.
import sys, io, base64, json
import numpy as np
from PIL import Image
W, H, EL0, EL1 = 2048, 320, -3.0, 60.0
rng = np.random.default_rng(7)
G = rng.random((64, 64, 64)).astype(np.float32)
def noise(x, y, z):
    xi, yi, zi = [np.floor(v).astype(np.int64) for v in (x, y, z)]
    xf, yf, zf = x - xi, y - yi, z - zi
    xf, yf, zf = [f * f * (3 - 2 * f) for f in (xf, yf, zf)]
    def g(a, b, c): return G[(xi + a) % 64, (yi + b) % 64, (zi + c) % 64]
    a = g(0,0,0)*(1-xf) + g(1,0,0)*xf; b = g(0,1,0)*(1-xf) + g(1,1,0)*xf
    c = g(0,0,1)*(1-xf) + g(1,0,1)*xf; d = g(0,1,1)*(1-xf) + g(1,1,1)*xf
    return (a*(1-yf) + b*yf)*(1-zf) + (c*(1-yf) + d*yf)*zf
def fbm(x, y, z, n=5):
    s, a, f, t = 0, 1, 1, 0
    for i in range(n):
        s = s + a * noise(x*f + i*7.3, y*f + i*3.1, z*f + i*5.7); t += a; a *= .52; f *= 2.03
    return s / t
el = np.radians(np.linspace(EL1, EL0, H))[:, None] * np.ones((1, W))
az = np.linspace(-np.pi, np.pi, W, endpoint=False)[None, :] * np.ones((H, 1))
dx, dy, dz = np.cos(el)*np.sin(az), np.sin(el), -np.cos(el)*np.cos(az)
up = np.clip(dy, 0, 1)
zen, mid, hor = np.array([.10, .32, .80]), np.array([.25, .56, .95]), np.array([.52, .76, 1.02])
t1 = np.clip(up / .22, 0, 1)[..., None]; t2 = np.clip((up - .22) / .6, 0, 1)[..., None]
sky = (hor*(1-t1) + mid*t1)*(1-t2) + zen*t2
# 구름: 머리 위 평면에 놓인 것처럼 지평선 쪽으로 갈수록 납작해진다
k = 1 / (np.clip(dy, 0, 1) + .16); px, pz = dx*k*1.5, dz*k*1.5
wx = fbm(px*.9 + 11, pz*.9, dy*2, 4); base = fbm(px + wx*1.6, pz + wx*1.6, dy*4)
puff = fbm(dx*9 + 31, dy*22, dz*9, 5)                               # 지평선의 뭉게구름
m1 = np.clip((base - .50) / .17, 0, 1); m2 = np.clip((puff - .465 - np.clip(dy - .06, 0, 1)*1.9) / .10, 0, 1) * np.clip((dy - .005)/.04, 0, 1)
m = np.clip(np.maximum(m1 * np.clip(dy/.10, 0, 1), m2), 0, 1); m = m*m*(3 - 2*m)
lit = fbm(px*2.3 + wx, pz*2.3 - .25, dy*6 + .3, 4)
shade = np.clip((lit - .38)*2.6, 0, 1)[..., None]
cloud = np.array([.62, .70, .88])*(1-shade) + np.array([1.75, 1.66, 1.55])*shade
col = sky*(1-m[..., None]) + cloud*m[..., None]
# 뒤쪽(남쪽) 높은 곳의 해: 고명암 값
sun = np.array([np.sin(.6)*np.cos(.75), np.sin(.75), np.cos(.6)*np.cos(.75)])
cs = np.clip(dx*sun[0] + dy*sun[1] + dz*sun[2], 0, 1)
col = col + (cs**900 * 6 + cs**24 * .35)[..., None] * np.array([1.0, .9, .7])
col = np.clip(col, 0, 7.99).astype(np.float32)
M = np.clip(np.ceil(np.maximum(col.max(axis=2), 1e-4) / 8 * 255) / 255, 1/255, 1)
c8 = np.clip(np.sqrt(col / (M[..., None]*8)) * 255 + .5, 0, 255).astype(np.uint8)
m8 = np.repeat((M*255 + .5).astype(np.uint8)[..., None], 3, axis=2)
img = Image.fromarray(np.concatenate([c8, m8], axis=0), 'RGB')
b = io.BytesIO(); img.save(b, 'PNG', optimize=True)
rows = lambda lo, hi: [round(float(v), 4) for v in col[(el[:, 0] >= np.radians(lo)) & (el[:, 0] <= np.radians(hi))].mean(axis=(0, 1))]
open(sys.argv[1], 'w').write('// tools/sky/make_sky.py 가 만든 HDRI 하늘. 손으로 고치지 않는다.\nwindow.PACK_SKY = ' + json.dumps({'el0': EL0, 'el1': EL1, 'zenith': rows(30, 60), 'horizon': rows(0, 8), 'png': 'data:image/png;base64,' + base64.b64encode(b.getvalue()).decode()}) + ';\n')
print('png', len(b.getvalue()), 'max', float(col.max()), 'zenith', rows(30, 60), 'horizon', rows(0, 8))
if len(sys.argv) > 2:
    Image.fromarray((np.clip(col[:, 512:1536] / (1 + np.clip(col[:, 512:1536] - .8, 0, None)), 0, 1) ** (1/2.2) * 255).astype(np.uint8)).save(sys.argv[2])

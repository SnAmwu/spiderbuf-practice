"""网易易盾拼图验证码 v2.28.5 协议端全链复刻（2026-12-19 实测 result:true + validate 非空）

链路: getconf(取dt) → [浏览器播种: dt/irToken/fp 一次性种子] → get(取图+token) 
      → 缺口识别(Canny+mask边缘匹配, offset=-6) → 轨迹生成 → check

加密算法（core-optimi.m25b40.v2.28.5.min.js 逆向，运行时断点 oracle 对拍 MATCH）:
  xorEncode(key, plain) = b64_3a(xors(stb(plain), stb(key)))    ← 轨迹/字段内层
  aes(msg) = rand4 + 64B块链 → b64_MB 编码                       ← d/p/f/ext 外层
    块链: pre变换(03,76)(06,da)(02,96)(05,5c) → xors(key) → shifts(cur) → xors(cur)
          → sbox双层 → 输出块; cur=输出块
    明文 = stb(msg) + crc32hex(8B) + 补零 + 4B长度

check data 结构（type=2 jigsaw, onMouseUp@7104）:
  d   = aes(":".join(xorEncode(token, "x,y,dt,2") for 每步))   ← 采样50
  m   = ""
  p   = aes(xorEncode(token, str((drag终点+20)/width*100)))     ← 拼图left百分比
  f   = aes(xorEncode(token, ",".join(trackPoint)))             ← 轨迹点flat
  ext = aes(xor_encode(token, f"mouseDown数,轨迹段数"))

坐标校准（浏览器地面真值）:
  拼图初始 left=20px, left = dragX + 20
  target_dragX = gap_x - 20;  p_pct = (target+20)/320*100
  gap_x = Canny边缘模板匹配x - 6（mask 边缘环法）
"""
import base64, random, time, json, re
from urllib.parse import quote
import cv2, numpy as np
import curl_cffi.requests as requests

# ===== 常量（v2.28.5 core-optimi 运行时断点提取）=====
SBOX = bytes.fromhex("a7be3f3933fa8c5fcf86c4b6908b569ba1e26c1a6d7cfbf60ae4b00e074a194dac4b73e7f898541159a39d08183b76eedee3ed341e6685d2357440158394b1ff03a9004cbbb5ca7dcb7f41489a16e03dcc9c71eb3c9796685b1d01b4d56193a6e1f1a2470445c191ae49c5d82765dc82c350f263387a24a502fcbf442e2dddaad0e936d9ea22b89275307b42518fbc3a626ba806d4ecd6d725f50cc8c72fefa4551ccd6fc9b2b7ab954f815c7264c6e51f4eaf99885a79892b1b60a0b3526e57ba5d178d370958847eb9fd28f9ce0bc023f4148a2adfe632126769057043d3bd8eda0df7872629f3809ef05310e83113216afe202c460fc23e789f77d1addb5e")
SEED_KEY = "fd6a43ae25f74398b61c03c83be37449"
PRE_OPS = [(3, 0x76), (6, 0xda), (2, 0x96), (5, 0x5c)]
ALPHA_3A = ['i','/','x','1','X','g','U','0','z','7','k','8','N','+','l','C','p','O','n','P','r','v','6',chr(92),'q','u','2','G','j','9','H','R','c','w','T','Y','Z','4','b','f','S','J','B','h','a','W','s','t','A','e','o','M','I','E','Q','5','m','D','d','V','F','L','K','y']
ALPHA_MB = "MB.CfHUzEeJpsuGkgNwhqiSaI4Fd9L6jYKZAxn1/Vml0c5rbXRP+8tD3QTO2vWyo"
STD = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
A2S_3A = str.maketrans(''.join(ALPHA_3A) + '3', STD + '=')
S2A_3A = str.maketrans(STD + '=', ''.join(ALPHA_3A) + '3')
A2S_MB = str.maketrans(ALPHA_MB + '7', STD + '=')
S2A_MB = str.maketrans(STD + '=', ALPHA_MB + '7')

def tb(x):
    x = (x + 128) & 0xff
    return x - 128
def xor(a, b): return tb((a & 0xff) ^ (b & 0xff))
def xors(a, b): return [xor(a[i], b[i % len(b)]) for i in range(len(a))]
def shift(a, b): return tb(a + b)
def pad64(b):
    if not b: return [0]*64
    if len(b) >= 64: return list(b[:64])
    return [b[i % len(b)] for i in range(64)]
def stb(s):
    e = quote(s)
    out, i = [], 0
    while i < len(e):
        if e[i] == '%': out.append(int(e[i+1:i+3], 16)); i += 3
        else: out.append(tb(ord(e[i]))); i += 1
    return out
def sbox_map(a): return [SBOX[16*(((x & 0xff) >> 4) & 0xf) + ((x & 0xff) & 0xf)] for x in a]
def gen_crc32(data):
    table = []
    for n in range(256):
        c = n
        for _ in range(8):
            c = (0xEDB88320 ^ (c >> 1)) if (c & 1) else (c >> 1)
        table.append(c)
    c = 0xFFFFFFFF
    for b in data:
        c = (c >> 8) ^ table[(c ^ (b & 0xff)) & 0xFF]
    c ^= 0xFFFFFFFF
    return f"{c:08x}"

def b64_en_3a(bs): return base64.b64encode(bytes(x & 0xff for x in bs)).decode().translate(S2A_3A)
def b64_de_3a(s):
    t = s.translate(A2S_3A)
    t += '=' * ((4 - len(t) % 4) % 4)
    return base64.b64decode(t)
def b64_en_mb(bs): return base64.b64encode(bytes(x & 0xff for x in bs)).decode().translate(S2A_MB)
def b64_de_mb(s):
    t = s.translate(A2S_MB)
    t += '=' * ((4 - len(t) % 4) % 4)
    return base64.b64decode(t)

def _pre(blk):
    a = list(blk)
    for op, arg in PRE_OPS:
        b = tb(arg)
        r = []
        for i, x in enumerate(a):
            if op == 1: r.append(xor(x, b))
            elif op == 2: r.append(shift(x, b))
            elif op == 3: r.append(xor(x, tb(b + i)))
            elif op == 4: r.append(shift(x, tb(b + i)))
            elif op == 5: r.append(xor(x, tb(b - i)))
            elif op == 6: r.append(shift(x, tb(b - i)))
            else: r.append(x)
        a = r
    return a

def xor_encode(key_str, plain):
    a = stb(plain); b = stb(key_str)
    return b64_en_3a(xors(a, b))

def aes(msg, rand4=None):
    if rand4 is None:
        rand4 = [tb(random.randint(0, 255)) for _ in range(4)]
    mb = stb(msg)
    crc = stb(gen_crc32(mb))
    total = mb + crc
    n = len(total)
    padlen = (64 - (n % 64) - 4) if (n % 64) <= 60 else (128 - (n % 64) - 4)
    padded = total + [0]*padlen + [tb((n>>24)&0xff), tb((n>>16)&0xff), tb((n>>8)&0xff), tb(n & 0xff)]
    key = pad64(xors(pad64(stb(SEED_KEY)), pad64(rand4)))
    out = list(rand4)
    cur = key
    for i in range(0, len(padded), 64):
        blk = padded[i:i+64]
        t = xors(_pre(blk), key)
        t = [tb(t[j] + cur[j % len(cur)]) for j in range(len(t))]
        t = xors(t, cur)
        c = sbox_map(sbox_map(t))
        out += c
        cur = pad64(c)
    return b64_en_mb(out)

def find_gap(bg_bytes, fg_bytes, offset=-6):
    """缺口识别: front 的 alpha 轮廓 Canny 边缘环 vs bg Canny 边缘, TM_CCORR_NORMED"""
    bg_bgr = cv2.imdecode(np.frombuffer(bg_bytes, np.uint8), cv2.IMREAD_COLOR)
    fg_r = cv2.imdecode(np.frombuffer(fg_bytes, np.uint8), cv2.IMREAD_UNCHANGED)
    alpha = fg_r[:, :, 3]
    ys, xs = np.where(alpha > 0)
    y0, y1, x0, x1 = ys.min(), ys.max()+1, xs.min(), xs.max()+1
    mask = ((alpha[y0:y1, x0:x1] > 128) * 255).astype(np.uint8)
    mask_edge = cv2.Canny(mask, 50, 150)
    bg_edge = cv2.Canny(bg_bgr, 100, 200)
    res = cv2.matchTemplate(bg_edge, mask_edge, cv2.TM_CCORR_NORMED)
    return cv2.minMaxLoc(res)[3][0] + offset

def jsonp_parse(text):
    m = re.search(r'\((\{.*\})\);?\s*$', text, re.S)
    return json.loads(m.group(1)) if m else None

# ===== 全链 =====
def solve_with_seed(seed_params, ua, proxies=None):
    """seed_params: 浏览器播种的 get 请求参数 dict（dt/irToken/fp 一次性）"""
    p = dict(seed_params)
    s = requests.Session(impersonate="chrome", proxies=proxies)
    s.headers.update({'User-Agent': ua, 'Referer': 'https://dun.163.com/'})
    p['callback'] = '__JSONP_p' + str(random.randint(100, 999))
    r = s.get("https://c.dun.163.com/api/v3/get", params=p, timeout=15)
    data = jsonp_parse(r.text).get('data')
    if not data:
        return {'ok': False, 'err': 'seed expired: ' + r.text[:80]}
    token, bg, front = data['token'], data['bg'][0], data['front'][0]
    bg_img = s.get(bg, timeout=15).content
    fg_img = s.get(front, timeout=15).content
    gap = find_gap(bg_img, fg_img)
    target = gap - 20  # dragX 终点（拼图初始 left=20）
    track_pts, trace = [], []
    now = 0
    for i in range(1, 21):
        x = round(target * i / 20)
        now += 45 + int(random.random() * 6)
        pts = [x, 0, now, 2]
        track_pts.append(pts)
        trace.append(xor_encode(token, ','.join(str(v) for v in pts)))
    d_s = ':'.join(trace)
    p_pct = str((target + 20) / 320 * 100)
    p_pct = p_pct[:p_pct.index('.') + 8] if '.' in p_pct else p_pct
    f_s = ','.join(','.join(str(v) for v in row) for row in track_pts)
    data_json = json.dumps({
        'd': aes(d_s), 'm': '', 'p': aes(xor_encode(token, p_pct)),
        'f': aes(xor_encode(token, f_s)), 'ext': aes(xor_encode(token, f"1,{len(trace)}"))})
    r2 = s.get("https://c.dun.163.com/api/v3/check", params={
        "referer": p['referer'], "zoneId": p.get('zoneId', 'CN31'), "id": p['id'], "token": token,
        "data": data_json, "width": "320", "type": "2", "version": "2.28.5",
        "cb": p['cb'], "user": "", "extraData": "", "bf": "0", "runEnv": "10",
        "sdkVersion": "", "loadVersion": "2.5.4", "iv": "4",
        "callback": "__JSONP_c" + str(random.randint(100, 999))}, timeout=15)
    result = jsonp_parse(r2.text)
    ok = bool(result and result.get('data', {}).get('result'))
    validate = result.get('data', {}).get('validate', '') if result else ''
    return {'ok': ok, 'validate': validate, 'gap': gap, 'token': token, 'raw': r2.text[:200]}

if __name__ == '__main__':
    import sys
    seed_file = sys.argv[1] if len(sys.argv) > 1 else 'get_req_v7.json'
    d = json.load(open(seed_file, encoding='utf-8'))
    out = solve_with_seed(d['query']['params'], d['requestHeaders']['user-agent'])
    print(json.dumps(out, ensure_ascii=False, indent=2))

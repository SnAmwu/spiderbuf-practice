# -*- coding: utf-8 -*-
"""
阿里云验证码 2.0 (CAP) 纯协议端采集器 —— 比特浏览器注册站实弹蒸馏 (2026-12-24)
================================================================================
战果:
  1. InitCaptchaV3 纯 requests 重放可行: 签名/nonce/Timestamp 全不查重 → 无限刷 CertifyId+新图
  2. 拼图图片 CDN 匿名可得 (static-captcha-sgp.aliyuncs.com)
  3. 缺口识别: 列亮度剖线突变 + Canny 边缘密度交叉验证 (numpy/PIL/cv2)
  4. VerifyCaptchaV3 判定矩阵:
       T001 + VerifyResult:true = 通过(返回 securityToken)
       F015 + VerifyResult:false = 坐标/轨迹不达标
       F014 = CertifyId 已消费/过期
       400 "Invoke duplicate!" = SignatureNonce 重放(verify 查, init 不查)
  5. verify 的 CaptchaVerifyParam = {sceneId, certifyId, deviceToken(FeiLin), data(轨迹加密)}

未突破(下次接续):
  - KEY_SECRET 静态提取(AliyunCaptcha.js 数组旋转+RC 混淆) → 拿到即可纯协议签 verify
  - 滑块稳定通过: 合成事件轨迹(isTrusted=false)曾过一次 T001, 之后 10+ 次 F015(风控波动)
"""
import base64
import json
import time
import urllib.parse

import numpy as np
import requests
from PIL import Image

try:
    import cv2
except ImportError:
    cv2 = None

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '
      'Chrome/159.0.0.0 Safari/537.36')

HEADERS = {
    'accept': '*/*',
    'accept-language': 'zh-CN,zh;q=0.9',
    'content-type': 'application/x-www-form-urlencoded; charset=UTF-8',
    'origin': 'https://client.bitbrowser.cn',
    'referer': 'https://client.bitbrowser.cn/',
    'user-agent': UA,
}

# 实测抓包的 InitCaptchaV3 签名 body(可长期重放, 服务端不查重)
INIT_BODY_TEMPLATE = (
    'AaduaneId=111jdk439dJJIjd023823201&SignatureMethod=HMAC-SHA1&SignatureVersion=1.0'
    '&Format=JSON&Timestamp=2026-12-23T21%3A47%3A47Z&Version=2023-03-05'
    '&Action=InitCaptchaV3&SceneId=y9cnfrax&Language=zh&Mode=popup&UpLang=true'
    '&DeviceData=TEQYvgJq1LrMqFaBybfIzPxz2ygFyAct7X%2Fw%2BLacfXWd9rGSwE%2Fx6ZCONucD1fehzqrcj6qzS'
    '%2BK9%2F6UCnDulBncagZlL2z0UxO3YRAaodco3kJjZmx7sFawIpDfaVbGSY%2F%2FfRp6hx0vtQCdg170rGMTDlblT8KhsbKCYM7m73lyioCGgzG%2B7wDVNxdsPAD07'
    '&SignatureNonce=2ddcea55-8c74-4711-9f41-6562f83eb315'
    '&Signature=RKiq1e3lGX5dc%2BC%2Fn%2F5nBd4aAsk%3D'
)


class AliyunCaptchaProto:
    """阿里云验证码 2.0 协议端客户端。

    用法:
        c = AliyunCaptchaProto(scene_id='y9cnfrax', prefix='aoux0k')
        info = c.init_captcha()          # 拿 CertifyId + 图
        c.fetch_images(info)              # 下载 back/shadow
        gap = locate_gap(back, shadow)    # 缺口定位
        # 拖拽距离(CSS) = (gap_x - 2) * 300/296
    """

    def __init__(self, scene_id='y9cnfrax', prefix='aoux0k', origin='https://client.bitbrowser.cn'):
        self.scene_id = scene_id
        self.prefix = prefix
        self.origin = origin
        self.session = requests.Session()
        self.session.headers.update(HEADERS)
        self.init_host = f'https://{prefix}.captcha-open-ga-web.aliyuncs.com/'
        self.verify_host = f'https://{prefix}-verify.captcha-open-ga-web.aliyuncs.com/'

    def init_captcha(self, body=None):
        """InitCaptchaV3: 重放固定签名 body 即可(实测不查 nonce/时间戳). 每次返回新 CertifyId+新图."""
        body = body or INIT_BODY_TEMPLATE
        r = self.session.post(self.init_host, data=body, timeout=15)
        data = r.json()
        if data.get('Success'):
            return data
        raise RuntimeError(f'InitCaptchaV3 failed: {data}')

    def fetch_images(self, init_resp):
        """下载拼图 back.png + shadow.png (CDN 匿名, 无需 cookie/签名)."""
        base = 'https://static-captcha-sgp.aliyuncs.com/'
        back = self.session.get(base + init_resp['Image'], timeout=15).content
        shadow = self.session.get(base + init_resp['PuzzleImage'], timeout=15).content
        return back, shadow


def load_images(back_bytes, shadow_bytes):
    back = np.array(Image.open(__import__('io').BytesIO(back_bytes)).convert('RGB')).astype(float)
    from PIL import Image as PILImage
    shadow = np.array(PILImage.open(__import__('io').BytesIO(shadow_bytes)).convert('RGBA'))
    return back, shadow


def locate_gap(back, shadow):
    """缺口定位: 列亮度剖线突变 + Canny 密度交叉验证.

    返回 (gap_x, gap_y0, gap_y1) 原图坐标(296x200).
    滑块拖动距离(CSS) = (gap_x - piece_x_offset) * 300/296
    """
    alpha = shadow[:, :, 3]
    ys, xs = np.where(alpha > 128)
    y0, y1 = ys.min(), ys.max()          # 拼图块 y 范围
    piece_x = xs.min()                    # 拼图块在 shadow 内的 x 偏移(通常 2)

    lum = back.mean(axis=2)
    rowmean = lum[y0:y1 + 1, :].mean(axis=0)
    d1 = np.diff(rowmean)
    cand = [i for i in range(len(d1)) if abs(d1[i]) > 8]
    pos_edges = [i for i in cand if d1[i] > 10]     # 进入缺口(左边界特征)
    neg_edges = [i for i in cand if d1[i] < -10]    # 离开缺口(右边界特征)

    # Canny 密度交叉验证
    canny_best = None
    if cv2 is not None:
        gray = back.astype(np.uint8)
        edges = cv2.Canny(gray, 60, 180)
        dens = []
        for x in range(60, lum.shape[1] - 40):
            dens.append((int(edges[y0:y1, x:x + 40].sum()), x))
        dens.sort(reverse=True)
        if dens:
            canny_best = dens[0][1]

    # 优先取与 canny 峰吻合的 pos edge; 否则取最强 pos edge
    gap_x = None
    if pos_edges:
        if canny_best is not None:
            near = [p for p in pos_edges if abs(p - canny_best) <= 12]
            gap_x = near[0] if near else max(pos_edges, key=lambda p: abs(d1[p]))
        else:
            gap_x = max(pos_edges, key=lambda p: abs(d1[p]))

    # 缺口 y 范围: gap_x..gap_x+40 的行边界
    gap_y0, gap_y1 = y0, y1
    if gap_x is not None:
        colmean = lum[:, gap_x:gap_x + 40].mean(axis=1)
        dr = np.diff(colmean)
        top_idx = np.argsort(np.abs(dr))[::-1][:8]
        edges_rows = sorted([int(i) for i in top_idx if abs(dr[i]) > 15])
        if edges_rows:
            gap_y0, gap_y1 = edges_rows[0], edges_rows[-1]

    return gap_x, gap_y0, gap_y1, piece_x


def drag_distance_css(gap_x, piece_x=2):
    """滑块拖动距离: (缺口左x - 拼图x偏移) * 300/296 (CSS 缩放)."""
    return (gap_x - piece_x) * 300 / 296


def demo():
    c = AliyunCaptchaProto()
    print('[1] InitCaptchaV3 重放...')
    info = c.init_captcha()
    print('    CertifyId:', info['CertifyId'], 'type:', info['CaptchaType'])

    print('[2] 下载拼图...')
    back_b, shadow_b = c.fetch_images(info)
    print('    back:', len(back_b), 'B, shadow:', len(shadow_b), 'B')

    print('[3] 缺口定位...')
    back, shadow = load_images(back_b, shadow_b)
    gap_x, gy0, gy1, px = locate_gap(back, shadow)
    print(f'    缺口 x={gap_x} y∈[{gy0},{gy1}] 拼图x偏移={px}')
    print(f'    拖动距离 CSS = {drag_distance_css(gap_x, px):.1f}px')

    # 保存现场
    import io
    Image.open(io.BytesIO(back_b)).save('captcha_imgs/proto_back.png')
    Image.open(io.BytesIO(shadow_b)).save('captcha_imgs/proto_shadow.png')
    print('[+] 已保存 captcha_imgs/proto_back.png / proto_shadow.png')


if __name__ == '__main__':
    demo()

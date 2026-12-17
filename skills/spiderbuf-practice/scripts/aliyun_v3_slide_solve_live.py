# -*- coding: utf-8 -*-
"""阿里云验证码 V3 滑块实弹求解终版（骨架=diag_dump 已验证弹窗路径）。

实测场景：art.ccmgip.com（prefix=10jtz0 sceneId=12u7sbfh region=cn，CaptchaType=SLIDING）。
"""
import asyncio
import base64
import json
import math
import random
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

import cv2
import numpy as np
from patchright.async_api import async_playwright

HERE = Path(__file__).parent
sys.path.insert(0, r"C:\Users\User\.zcode\skills\spiderbuf-practice\scripts")
from aliyun_v3_human_track import generate_drag

PAGE_URL = "https://art.ccmgip.com/"
CFG = {"region": "cn", "prefix": "10jtz0", "sceneId": "12u7sbfh"}
A_CDP, B_CDP = 0.0769, 0.003552

VERDICTS = []


def build_html() -> str:
    sdk = (HERE / "AliyunCaptcha.js.txt").read_text(encoding="utf-8")
    safe_sdk = sdk.replace("</script>", "<\\/script>")
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>t</title></head><body>
<div id="captcha-element"></div>
<button id="captcha-button" style="width:300px;height:40px;margin:80px;">点我验证</button>
<script>window.AliyunCaptchaConfig = {{region: '{CFG['region']}', prefix: '{CFG['prefix']}'}};</script>
<script>{safe_sdk}</script>
</body></html>"""


async def ev(cdp, expr, await_promise=False):
    # CDP Runtime.evaluate 不会自动调用箭头函数（page.evaluate 才会）——统一 IIFE 化
    if expr.startswith("() =>"):
        expr = "((" + expr + ")())"
    r = await cdp.send("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": await_promise})
    if r.get("exceptionDetails"):
        raise RuntimeError(str(r["exceptionDetails"].get("exception", {}).get("description", "?"))[:200])
    return r.get("result", {}).get("value")


async def solve_slider(page, cdp) -> str:
    """纯滑到头型（拖到最右边，无缺口图）。V2 结构打法：超调+回拉。"""
    # 前提：弹窗必须 window-show，否则 bounding_box 是缓存值、事件打在隐藏层
    cls = await ev(cdp, "() => String((document.getElementById('aliyunCaptcha-window-popup')||{className:'X'}).className)")
    if "window-show" not in str(cls):
        raise RuntimeError(f"弹窗未显示 (cls={cls})，本轮跳过")  # hidden 层拖拽=浪费
    sbb = await page.locator("#aliyunCaptcha-sliding-slider").first.bounding_box()
    body_bb = await page.locator("#aliyunCaptcha-sliding-body").first.bounding_box()
    if not sbb or not body_bb or sbb["width"] == 0 or body_bb["width"] == 0:
        await ev(cdp, "() => { if (window.__inst && window.__inst.refresh) window.__inst.refresh(); }")
        await page.wait_for_timeout(2000)
        sbb = await page.locator("#aliyunCaptcha-sliding-slider").first.bounding_box()
        body_bb = await page.locator("#aliyunCaptcha-sliding-body").first.bounding_box()
        if not sbb or not body_bb or sbb["width"] == 0 or body_bb["width"] == 0:
            raise RuntimeError("拿不到滑块/轨道位置（refresh 后仍无效）")
    sx = sbb["x"] + sbb["width"] / 2
    sy = sbb["y"] + sbb["height"] / 2
    S = body_bb["width"] - sbb["width"]  # 必须拖满的距离
    if S < 10:
        raise RuntimeError(f"S 太小 ({S})")
    bx, by = sbb["x"], sbb["y"]
    print(f"  [几何] slider=({bx:.0f},{by:.0f}) S={S:.0f}px")

    async def cdp_ev(typ, x, y, buttons):
        await cdp.send("Input.dispatchMouseEvent", {
            "type": typ, "x": float(x), "y": float(y),
            "button": "left", "buttons": buttons,
            "clickCount": 1 if typ in ("mousePressed", "mouseReleased") else 0,
        })

    # ① approach：从左下 15~30px 分 6~12 步移过来
    ax = sx + random.uniform(-30, -15)
    ay = sy + random.uniform(8, 22)
    await cdp_ev("mouseMoved", ax, ay, 0)
    await page.wait_for_timeout(random.uniform(50, 300))
    a_steps = random.randint(6, 12)
    for i in range(1, a_steps + 1):
        p_ = i / a_steps
        await cdp_ev("mouseMoved", ax + (sx - ax) * p_, ay + (sy - ay) * p_, 0)
        await page.wait_for_timeout(random.uniform(30, 180))
    if random.random() > 0.25:
        await page.wait_for_timeout(random.uniform(50, 150))  # 悬停

    # ② 按下
    await page.wait_for_timeout(random.uniform(80, 200))
    await cdp_ev("mousePressed", sx, sy, 1)
    await page.wait_for_timeout(random.uniform(80, 200))

    # ③ 拖到超调位置（1.02~1.15 × S，ease-out，18~35 步，Y 正弦微抖）
    ratio = random.uniform(1.02, 1.15)
    steps = random.randint(18, 35)
    accel = random.uniform(1.3, 2.2)
    y_jit = random.uniform(1.0, 3.5)
    n_before = len(VERDICTS)
    for i in range(1, steps + 1):
        p_ = i / steps
        ease = 1 - (1 - p_) ** accel
        await cdp_ev("mouseMoved",
                     sx + S * ratio * ease,
                     sy + math.sin(p_ * math.pi * 2) * y_jit * (1 - p_ * 0.6), 1)
        await page.wait_for_timeout(random.uniform(4, 15))

    # ④ 回拉精调（6~12 步回到精确 S——关键动作）
    over_x = sx + S * ratio
    exact_x = sx + S
    p_steps = random.randint(6, 12)
    for i in range(1, p_steps + 1):
        p_ = i / p_steps
        await cdp_ev("mouseMoved", over_x + (exact_x - over_x) * p_, sy + random.uniform(-1, 1), 1)
        await page.wait_for_timeout(random.uniform(50, 150))

    left_after = await ev(cdp, "() => { const p=document.getElementById('aliyunCaptcha-sliding-left'); return p ? (parseFloat(p.style.width)||0) : -1; }")
    if isinstance(left_after, dict):
        left_after = -1
    print(f"  [落点] left={left_after}/S={S:.0f} ratio={ratio:.2f}")
    await page.wait_for_timeout(random.uniform(20, 80))
    await cdp_ev("mouseReleased", exact_x, sy, 0)
    await page.wait_for_timeout(random.uniform(10, 60))

    # 轮询判定：优先 __ok（captchaVerifyCallback=通过铁证），其次弹窗消失+重init=已过
    deadline = time.time() + 10
    while time.time() < deadline:
        ok = await ev(cdp, "() => window.__ok ? String(window.__ok) : null")
        if ok:
            return f"PASS:{len(ok)}"
        await asyncio.sleep(0.4)
    return "NO-VERDICT"


async def main(attempts: int):
    html = build_html()
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        ctx = await browser.new_context()
        await ctx.route(PAGE_URL, lambda route: route.fulfill(
            status=200, content_type="text/html", body=html))
        page = await ctx.new_page()
        cdp = await ctx.new_cdp_session(page)
        page.on("console", lambda m: print(f"[console.{m.type}] {m.text[:150]}") if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: print(f"[pageerror] {str(e)[:200]}"))

        async def on_response(resp):
            try:
                if "captcha-open" in resp.url and resp.request.method == "POST":
                    try:
                        body2 = await resp.text()
                        print(f"  [POST-RESP] {resp.url[:60]} :: {body2[:400]}")
                    except Exception:
                        pass
                if "-verify" in resp.url:
                    body = await resp.text()
                    code = ""
                    try:
                        d = json.loads(body)
                        res = d.get("Result")
                        code = res.get("VerifyCode", "") if isinstance(res, dict) else str(res or "")
                    except Exception:
                        code = body[:60]
                    code = (code or "?").upper()
                    print(f"  [判定] {code}")
                    VERDICTS.append(code)
            except Exception:
                pass
        page.on("response", on_response)

        await page.goto(PAGE_URL, wait_until="load")
        for _ in range(30):
            r = await ev(cdp, "typeof window.initAliyunCaptcha")
            if r == "function":
                break
            await page.wait_for_timeout(400)
        print("SDK ready")

        init_js = """(cfg) => new Promise((resolve) => {
          window.initAliyunCaptcha({
            SceneId: cfg.sceneId, mode: 'popup', region: cfg.region, prefix: cfg.prefix,
            element: '#captcha-element', button: '#captcha-button',
            slideStyle: {width: 320, height: 40}, language: 'cn',
            captchaVerifyCallback: async (p) => { window.__ok = p; return {captchaResult: true}; },
            onBizResultCallback: () => {},
            getInstance: (inst) => { window.__inst = inst; window.__instKeys = Object.getOwnPropertyNames(Object.getPrototypeOf(inst)); },
            onError: (e) => { window.__err = JSON.stringify(e); },
          });
          setTimeout(() => resolve('init done'), 500);
        })"""
        r = await ev(cdp, f"({init_js})({json.dumps(CFG)})", await_promise=True)
        print("init:", r)

        # 点击触发（diag_dump 验证路径）
        await cdp.send("Runtime.evaluate", {"expression": "document.getElementById('captcha-button').click()", "returnByValue": True})
        await page.wait_for_timeout(5000)

        for attempt in range(1, attempts + 1):
            print(f"\n===== 第 {attempt}/{attempts} 轮 =====")
            state = await ev(cdp, """JSON.stringify({
                cls: (document.getElementById('aliyunCaptcha-window-popup')||{className:'X'}).className,
                img: !!document.getElementById('aliyunCaptcha-img'),
                imgW: (() => { const i = document.getElementById('aliyunCaptcha-img'); return i ? i.naturalWidth : 0; })(),
                slider: !!document.getElementById('aliyunCaptcha-sliding-slider'),
            })""")
            st = json.loads(state)
            print(f"  [状态] {state[:160]}")

            if st.get("cls") in ("aliyunCaptcha-hidden", "window-hidden"):
                # 弹窗隐藏：重按按钮重弹（隐藏层拖拽=浪费轮次）
                await cdp.send("Runtime.evaluate", {"expression": "document.getElementById('captcha-button').click()", "returnByValue": True})
                await page.wait_for_timeout(4500)
                st2 = json.loads(await ev(cdp, """JSON.stringify({
                    cls: (document.getElementById('aliyunCaptcha-window-popup')||{className:'X'}).className,
                })"""))
                if st2.get("cls") in ("aliyunCaptcha-hidden", "window-hidden"):
                    print(f"  [跳过] 弹窗仍隐藏 ({st2.get('cls')})")
                    continue

            if not st.get("img") or not st.get("imgW"):
                await page.wait_for_timeout(1500)

            ok_flag = await ev(cdp, "() => window.__ok ? String(window.__ok) : null")
            if ok_flag:
                print(f"  [PASS] captcha_verify_param ({len(ok_flag)} chars): {ok_flag[:250]}")
                break

            ok_early = await ev(cdp, "() => window.__ok ? String(window.__ok) : null")
            if ok_early:
                print(f"  [PASS] captcha_verify_param ({len(ok_early)} chars): {ok_early[:200]}")
                break
            try:
                code = await solve_slider(page, cdp)
                print(f"  [本轮判定] {code}")
                if str(code).startswith("PASS"):
                    ok = await ev(cdp, "() => String(window.__ok)")
                    print(f"  [PASS] captcha_verify_param ({len(ok)} chars): {ok[:200]}")
                    break
                if code == "T001":
                    await page.wait_for_timeout(2500)
                    ok = await ev(cdp, "() => window.__ok ? String(window.__ok).slice(0, 120) : null")
                    print(f"  [captcha_verify_param] {ok}")
                    break
            except Exception as e:
                print(f"  [异常] {type(e).__name__}: {str(e)[:180]}")
            await page.wait_for_timeout(2500)

        print("\n===== 汇总 =====")
        print("判定码序列:", VERDICTS)
        await page.wait_for_timeout(3000)
        await browser.close()


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--attempts", type=int, default=5)
    a = ap.parse_args()
    asyncio.run(main(a.attempts))

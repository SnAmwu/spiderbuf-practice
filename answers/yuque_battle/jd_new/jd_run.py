# -*- coding: utf-8 -*-
"""站13 京东 h5st 实弹：搜索接口 pc_search_searchWare"""
import json, subprocess, time, uuid
import requests, urllib3
urllib3.disable_warnings()

# 1. 生成签名
out = subprocess.run(["node", "jd_h5st.js"], capture_output=True, timeout=60,
                     cwd=r"E:\YMBCC\spiderbuf\answers\yuque_battle\jd_new")
stdout = out.stdout.decode("utf-8", errors="replace")
# 输出混有env日志，找JSON对象（以 { appid 开头的段）
i = stdout.find("{\n  appid")
if i < 0: i = stdout.find("appid")
j = stdout.rfind("}")
d = json.loads(stdout[i:j+1])
print("h5st 生成:", d["h5st"][:80], "...", file=None)

# 2. 组请求（pc搜索API）
params = {
    "enc": "utf-8", "area": "52993_52994_146660_0", "page": 1, "mode": "",
    "concise": "false", "hoverPictures": "false", "newAdvRepeat": "false",
    "mixerParam": "false", "new_interval": "true", "s": 1,
    "keyword": "python",
    # 签名相关字段
    "appid": d["appid"], "functionId": d["functionId"], "client": d["client"],
    "clientVersion": d["clientVersion"], "t": d["t"], "body": d["body"],
    "h5st": d["h5st"],
    "x-api-eid-token": "JD", "loginType": 3, "gsid": "none",
}
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Origin": "https://search.jd.com",
    "Referer": "https://search.jd.com/",
}
r = requests.get("https://api.m.jd.com/api", params=params, headers=headers, timeout=15, verify=False)
print("HTTP", r.status_code, len(r.content), "B")
try:
    j = r.json()
    print("code:", j.get("code"), "| msg:", str(j.get("msg"))[:80])
    data = j.get("data") or {}
    print("data keys:", list(data.keys())[:10] if isinstance(data, dict) else type(data))
    # 搜索结果
    wares = data.get("searchWares") or data.get("wareList") or []
    print("商品数:", len(wares) if isinstance(wares, list) else wares and "结构待定")
    with open(r"E:\YMBCC\spiderbuf\answers\yuque_battle\jd_new\jd_search_resp.json", "w", encoding="utf-8") as f:
        json.dump(j, f, ensure_ascii=False)
except Exception as e:
    print("解析:", e, r.text[:300])

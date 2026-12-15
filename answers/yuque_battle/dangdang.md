
![image.png](https://cdn.nlark.com/yuque/0/2026/png/58318321/1776581017690-789bd8a4-a84e-45a6-8e87-7bf8487bfcb7.png)

![image.png](https://cdn.nlark.com/yuque/0/2026/png/58318321/1776581064266-91697486-9dad-4621-89e3-48093bb96c36.png)

![image.png](https://cdn.nlark.com/yuque/0/2026/png/58318321/1776581174658-3e927024-c940-49e9-9d48-428de8d0fe26.png)

```javascript
const CryptoJS = require("crypto-js");

const IV = CryptoJS.enc.Utf8.parse("0102030405060708");

function md5(text) {
  return CryptoJS.MD5(text).toString();
}

function aesEncrypt(text, key) {
  const parsedKey = CryptoJS.enc.Utf8.parse(key);
  const parsedText = CryptoJS.enc.Utf8.parse(text);
  return CryptoJS.AES.encrypt(parsedText, parsedKey, { iv: IV }).toString();
}

function generatePermanentId() {
  const suffix = "DDClick521";
  const now = new Date();
  const year = String(now.getFullYear());
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  const hour = String(now.getHours()).padStart(2, "0");
  const minute = String(now.getMinutes()).padStart(2, "0");
  const second = String(now.getSeconds()).padStart(2, "0");
  const millisecond = String(now.getMilliseconds()).padStart(3, "0");
  const random1 = Math.floor(100000 + 900000 * Math.random());
  const random2 = Math.floor(100000 + 900000 * Math.random());

  const seed =
    year +
    month +
    day +
    hour +
    minute +
    second +
    millisecond +
    random1 +
    random2 +
    suffix;

  const digest = md5(seed);
  const prefixNumber = parseInt(digest.slice(0, 8), 16);
  let sixDigits = String(prefixNumber).slice(0, 6);
  if (sixDigits.length < 6) {
    sixDigits += "0".repeat(6 - sixDigits.length);
  }

  return (
    year +
    month +
    day +
    hour +
    minute +
    second +
    millisecond +
    sixDigits +
    random1 +
    random2
  );
}

function buildCanonicalString(payload) {
  const filtered = {};
  for (const key of Object.keys(payload).sort()) {
    const value = payload[key];
    if ((key !== "sign" && value) || value === 0) {
      filtered[key] = value;
    }
  }
  return decodeURIComponent(new URLSearchParams(filtered).toString());
}

function signPayload({ extra = {}, permanent_id, requestId, rankey, t }) {
  const payload = {
    t: t || Date.now(),
    ct: "pc",
    permanent_id: permanent_id || generatePermanentId(),
    requestId,
    ...extra,
  };

  const canonical = buildCanonicalString(payload);
  const digest = md5(canonical);
  payload.sign = aesEncrypt(digest, rankey);
  return payload;
}

function buildPointJson({ x, y, encryptKey }) {
  return aesEncrypt(JSON.stringify({ x, y }), encryptKey);
}

function main() {
  if (process.argv.length < 3) {
    console.error("Missing JSON argument.");
    process.exit(1);
  }

  const input = JSON.parse(process.argv[2]);

  if (input.action === "generate_permanent_id") {
    console.log(JSON.stringify({ permanent_id: generatePermanentId() }));
    return;
  }

  if (input.action === "sign") {
    console.log(JSON.stringify(signPayload(input)));
    return;
  }

  if (input.action === "point_json") {
    console.log(JSON.stringify({ point_json: buildPointJson(input) }));
    return;
  }

  console.error(`Unsupported action: ${input.action}`);
  process.exit(1);
}

module.exports = {
  aesEncrypt,
  buildPointJson,
  generatePermanentId,
  md5,
  signPayload,
};

if (require.main === module) {
  main();
}

```

```python
import io
import json
import subprocess
from pathlib import Path

import ddddocr
import requests
from PIL import Image

BASE_URL = "https://login.dangdang.com"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/147.0.0.0 Safari/537.36"
)
JS_FILE = Path(__file__).with_name("demo.js")
NODE_BIN = "node"
SLIDER_WIDTH = 350

def run_js(payload: dict) -> dict:
    result = subprocess.run(
        [NODE_BIN, str(JS_FILE), json.dumps(payload, ensure_ascii=False)],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)

def build_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Content-Type": "application/x-www-form-urlencoded",
            "Origin": BASE_URL,
            "Pragma": "no-cache",
            "Referer": f"{BASE_URL}/",
            "User-Agent": UA,
            "sec-ch-ua": '"Google Chrome";v="147", "Not.A/Brand";v="8", "Chromium";v="147"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
        }
    )
    return session

def init_cookies(session: requests.Session) -> None:
    response = session.get(f"{BASE_URL}/", timeout=15)
    response.raise_for_status()

def ensure_permanent_id(session: requests.Session) -> str:
    permanent_id = session.cookies.get("__permanent_id")
    if not permanent_id:
        permanent_id = run_js({"action": "generate_permanent_id"})["permanent_id"]
        session.cookies.set(
            "__permanent_id",
            permanent_id,
            domain="login.dangdang.com",
            path="/",
        )
    return permanent_id

def get_rankey(session: requests.Session, permanent_id: str) -> dict:
    payload = run_js(
        {
            "action": "sign",
            "permanent_id": permanent_id,
            "requestId": "",
            "rankey": "",
            "extra": {},
        }
    )
    print("getRankey payload:")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    print("cookies before getRankey:")
    print(session.cookies.get_dict())

    response = session.post(
        f"{BASE_URL}/api/customer/loginapi/getRankey",
        data=payload,
        timeout=15,
    )
    response.raise_for_status()
    data = response.json()
    print("getRankey response:")
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return data

def get_sliding_verify_code(
    session: requests.Session, permanent_id: str, request_id: str, rankey: str
) -> dict:
    payload = run_js(
        {
            "action": "sign",
            "permanent_id": permanent_id,
            "requestId": request_id,
            "rankey": rankey,
            "extra": {"situation": "login"},
        }
    )
    response = session.post(
        f"{BASE_URL}/api/customer/loginapi/getSlidingVerifyCode",
        data=payload,
        timeout=15,
    )
    response.raise_for_status()
    data = response.json()
    print("getSlidingVerifyCode response:")
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return data

def download_image_bytes(session: requests.Session, url: str) -> bytes:
    response = session.get(url, timeout=15)
    response.raise_for_status()
    return response.content

def solve_slider_with_ddddocr(session: requests.Session, slider_data: dict) -> dict:
    bg_bytes = download_image_bytes(session, slider_data["bgImg"])
    piece_bytes = download_image_bytes(session, slider_data["slideImg"])
    bg_image = Image.open(io.BytesIO(bg_bytes))
    piece_image = Image.open(io.BytesIO(piece_bytes))
    bg_width, bg_height = bg_image.size
    piece_width, piece_height = piece_image.size

    det = ddddocr.DdddOcr(det=False, ocr=False, show_ad=False)
    match_result = det.slide_match(piece_bytes, bg_bytes, simple_target=True)
    raw_x = float(match_result["target"][0])
    ratio = raw_x / bg_width
    scaled_x = ratio * SLIDER_WIDTH

    return {
        "raw_x": raw_x,
        "scaled_x": scaled_x,
        "ratio": ratio,
        "slider_width": SLIDER_WIDTH,
        "bg_size": [bg_width, bg_height],
        "piece_size": [piece_width, piece_height],
        "match_result": match_result,
    }

def check_sliding_verify_code(
    session: requests.Session,
    permanent_id: str,
    request_id: str,
    rankey: str,
    verify_token: str,
    encrypt_key: str,
    y_ratio: float,
    slide_x: float,
    slide_cost_time: int = 2500,
) -> dict:
    point_json = run_js(
        {
            "action": "point_json",
            "x": slide_x,
            "y": y_ratio,
            "encryptKey": encrypt_key,
        }
    )["point_json"]

    payload = run_js(
        {
            "action": "sign",
            "permanent_id": permanent_id,
            "requestId": request_id,
            "rankey": rankey,
            "extra": {
                "situation": "login",
                "verifyToken": verify_token,
                "slide_cost_time": slide_cost_time,
                "need_new_verifydata": 0,
                "point_json": point_json,
            },
        }
    )

    response = session.post(
        f"{BASE_URL}/api/customer/loginapi/checkSlidingVerifyCode",
        data=payload,
        timeout=15,
    )
    response.raise_for_status()
    data = response.json()
    print("checkSlidingVerifyCode response:")
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return data

def main() -> None:
    session = build_session()
    init_cookies(session)
    permanent_id = ensure_permanent_id(session)

    rankey_info = get_rankey(session, permanent_id)
    if str(rankey_info.get("errorCode")) != "0":
        raise RuntimeError(f"getRankey failed: {rankey_info}")

    request_id = rankey_info["requestId"]
    rankey = rankey_info["rankey"]

    verify_info = get_sliding_verify_code(session, permanent_id, request_id, rankey)
    if str(verify_info.get("errorCode")) != "0":
        raise RuntimeError(f"getSlidingVerifyCode failed: {verify_info}")

    slider_data = verify_info["data"]
    slider_solution = solve_slider_with_ddddocr(session, slider_data)

    print(f"permanent_id: {permanent_id}")
    print(f"requestId: {request_id}")
    print(f"rankey: {rankey}")
    print("slider solution:")
    print(json.dumps(slider_solution, ensure_ascii=False, indent=2))

    check_sliding_verify_code(
        session=session,
        permanent_id=permanent_id,
        request_id=request_id,
        rankey=rankey,
        verify_token=slider_data["token"],
        encrypt_key=slider_data["encryptKey"],
        y_ratio=slider_data["y"],
        slide_x=slider_solution["ratio"],
    )

if __name__ == "__main__":
    main()

```

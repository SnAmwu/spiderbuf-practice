配置环境Set-Location "E:\WMPFDebugger"

![image.png](https://cdn.nlark.com/yuque/0/2026/png/58318321/1774774504632-2c2db9f0-9c1a-43c0-aaf8-807cd692dcc4.png)

![image.png](https://cdn.nlark.com/yuque/0/2026/png/58318321/1774774562072-2ea483d8-7e55-4af8-b4da-e008e616fada.png)

![image.png](https://cdn.nlark.com/yuque/0/2026/png/58318321/1774774664313-95047a6c-8892-4bc2-8522-01152a629096.png)

```python
const crypto = require("crypto");

const DEFAULT_AES_KEY = "CJQjAc1hYieC4QYb";
const DEFAULT_CID = "230101";
const DEFAULT_DK = "1";
const DEFAULT_UID = "80d41245-aab8-46a0-b48b-637d6f17ffb71774762194532";
const DEFAULT_PAYLOAD = {
  channel: "GCJ-02",
  longitude: 112.927317,
  latitude: 28.235681,
  cityId: 23,
  offSet: 0,
  pageSize: 8,
  searchValue: "",
  scene: null,
  userLongitude: 112.93134307861328,
  userLatitude: 28.23529052734375,
  miniversion: "5541",
};

function readStdin() {
  return new Promise((resolve, reject) => {
    let data = "";
    process.stdin.setEncoding("utf8");
    process.stdin.on("data", (chunk) => {
      data += chunk;
    });
    process.stdin.on("end", () => resolve(data.trim()));
    process.stdin.on("error", reject);
  });
}

function normalizeBase64(input, urlSafe = false) {
  let value = String(input || "").trim();
  if (urlSafe) {
    value = value.replace(/-/g, "+").replace(/_/g, "/");
  }
  const padding = value.length % 4;
  if (padding) {
    value += "=".repeat(4 - padding);
  }
  return value;
}

function aesEncrypt(plainText, key, urlSafe = true) {
  const cipher = crypto.createCipheriv(
    "aes-128-ecb",
    Buffer.from(key, "utf8"),
    null
  );
  cipher.setAutoPadding(true);
  let encrypted = cipher.update(String(plainText), "utf8", "base64");
  encrypted += cipher.final("base64");
  if (urlSafe) {
    encrypted = encrypted.replace(/\+/g, "-").replace(/\//g, "_");
  }
  return encrypted;
}

function aesDecrypt(cipherText, key, urlSafe = true) {
  const decipher = crypto.createDecipheriv(
    "aes-128-ecb",
    Buffer.from(key, "utf8"),
    null
  );
  decipher.setAutoPadding(true);
  let decrypted = decipher.update(
    normalizeBase64(cipherText, urlSafe),
    "base64",
    "utf8"
  );
  decrypted += decipher.final("utf8");
  return decrypted;
}

function md5Digits(text) {
  const hash = crypto.createHash("md5").update(String(text), "utf8").digest();
  const numbers = [];
  for (let offset = 0; offset < 16; offset += 4) {
    numbers.push(Math.abs(hash.readInt32BE(offset)).toString());
  }
  return numbers.join("");
}

function safeJsonParse(text) {
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

function buildSignPayload(input) {
  const payload = input.payload || DEFAULT_PAYLOAD;
  const cid = String(input.cid || DEFAULT_CID);
  const dk = String(input.dk || DEFAULT_DK);
  const uid = String(input.uid || DEFAULT_UID);
  const key = String(input.key || DEFAULT_AES_KEY);
  const q = aesEncrypt(JSON.stringify(payload), key, true);
  const signSource = `cid=${cid};dk=${dk};q=${q};uid=${uid}${key}`;

  return {
    cid,
    q,
    dk,
    sign: md5Digits(signSource),
    uid,
    payload,
    signSource,
  };
}

function tryDecryptValue(value, key, urlSafe = true) {
  if (typeof value !== "string" || !value.trim()) {
    return null;
  }

  try {
    const decryptedText = aesDecrypt(value, key, urlSafe);
    return {
      decryptedText,
      decryptedJson: safeJsonParse(decryptedText),
    };
  } catch {
    return null;
  }
}

function decryptResponse(input) {
  const key = String(input.key || DEFAULT_AES_KEY);
  const responseText = String(
    input.cipherText ?? input.responseText ?? input.text ?? ""
  ).trim();

  if (!responseText) {
    throw new Error("Missing response text to decrypt.");
  }

  const direct = tryDecryptValue(responseText, key, true) || tryDecryptValue(responseText, key, false);
  if (direct) {
    return {
      mode: "direct",
      rawResponseText: responseText,
      ...direct,
    };
  }

  const parsed = safeJsonParse(responseText);
  if (!parsed || typeof parsed !== "object") {
    throw new Error("Response text is neither decryptable nor valid JSON.");
  }

  const candidates = ["data", "result", "content", "message", "q", "d"];
  for (const field of candidates) {
    const result = tryDecryptValue(parsed[field], key, true) || tryDecryptValue(parsed[field], key, false);
    if (result) {
      return {
        mode: `json.${field}`,
        rawResponseText: responseText,
        wrapper: parsed,
        ...result,
      };
    }
  }

  return {
    mode: "json",
    rawResponseText: responseText,
    wrapper: parsed,
    decryptedText: null,
    decryptedJson: null,
  };
}

async function main() {
  const mode = process.argv[2] || "sign";
  const stdinText = await readStdin();
  const input = stdinText ? safeJsonParse(stdinText) || { responseText: stdinText } : {};

  let output;
  if (mode === "sign") {
    output = buildSignPayload(input);
  } else if (mode === "decrypt") {
    output = decryptResponse(input);
  } else {
    throw new Error(`Unsupported mode: ${mode}`);
  }

  process.stdout.write(`${JSON.stringify(output)}\n`);
}

main().catch((error) => {
  process.stderr.write(`${error.stack || error.message}\n`);
  process.exit(1);
});

```

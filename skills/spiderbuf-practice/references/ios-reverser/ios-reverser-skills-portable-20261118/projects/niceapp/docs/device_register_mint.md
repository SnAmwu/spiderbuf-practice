# 设备身份 mint（三轮对照）

| 样本 | 时间 | 条件 | 采集 |
|---|---|---|---|
| A 报到 | 18:52 | 沙盒+keychain 都在 | `capture/niceapp_20260831_185259.jsonl` |
| B 清沙盒 | 19:06 | 只清数据容器 / `group.nice` / 通知插件 | `capture/niceapp_20260831_190639.jsonl` |
| C 清 keychain | 19:17 | **SecItemDelete 本 App 组** + 再清沙盒 | `capture/niceapp_20260831_191704.jsonl` |

C 的删钥匙串：进程内 `SecItemDelete`，access group `9437NAGUWD.com.KKGOO.kk`（删前 10 条 genp + 1 把 key）。**未动** `/var/Keychains/keychain-2.db` 文件、未卸 App。删后 sqlite 只读复核该组 count=0。

业务三轮都走 `api.oneniceapp.com:80` HTTP/1.1（已注册再启动才走 h2:443）。`nw_connection_receive` 本轮 0 条，**仍没抓到 init 的 Set-Cookie 响应体**；nuid 只能从后续请求 Cookie 反推。

## C 轮主链（相对 resume）

| 序 | Δ | 接口 | Cookie | sm_dt | 说明 |
|---|---|---|---|---|---|
| 1 | +523ms | **`POST /common/init`** | 无 | **空** | 新 `did` / 新 `seid`，body `{}` |
| 2 | +571ms | `POST /common/setDeviceSetting` | 无 | **空** | `deviceId` = 新 did |
| 3 | +24.9s | 数美 `POST /v3/cloudconf` | — | **新 smid** | 数美本地重生后再上报 |
| 4 | +25.1s | 数美 `POST /v3/profile/ios` | — | 加密 pri | retry 一次 |
| 5 | +25.5s | `POST /common/launch` | **新 nuid** | 填回新 smid | 此后才有 Cookie |
| 6 | +25.5s | `IOSGet3DTouchConfig` / `foreLoginConfig` | 新 nuid | 新 smid | |

`/common/init` 仍是空沙盒才出现的入口。C 与 B 的差别是：**init 的 did 换了，数美 smid 也换了**。

## 身份字段三轮

| 字段 | A 报到 | B 清沙盒 | C 清 App keychain | 归类 | 落点 |
|---|---|---|---|---|---|
| **did** | `105b964359e83b730a1f9c77ed34f96e` | 同 A | **`e54f4d6c47f7938064f07f2c2f061d50`** | ② | **App keychain**（缺了就本地重生，不是 IDFV） |
| **nuid** | `rBAAC2qVWRKyL1WWU9EyAg==` | `rBAAC2qVYEGyL1WWVG+0Ag==` | **`rBAAC2qVYrOyL1WWVKyiAg==`** | ③ | init 下发；16B，hex 前缀 `ac10000b6a95…` 三轮相同 |
| **seid** | `bd8f5931…` | `5761fca0…` | **`5a3dc8f6…`** | ② | 每轮新算 |
| **sm_dt / smid** | `20260831033603`+48hex | 同 A | **`20260831041731de02e2c36edf9af1f13f2bc86d152671001892ed89593151`** | ②→③ | App keychain + `Documents/FP_IP.txt` |
| launch `openudid` | `0c0e25508ba315b2f57b94511b3259a5` | 同 A | **同 A** | ② | **沙盒外且不在 App keychain**（疑 IDFV / 其它槽） |
| prefs `OpenUDID` | `180c3f8701d7aa48…` slot.0 | 同值 slot.1 | 同值 **slot.2** | ② | OpenUDID **pasteboard 槽**（slot 递增，值不变） |
| UTDID | `apVZFLllaZ4DAC35ZLXFWDLD` | 同 A | **`apVizI/HmkcDAPcblTf4p1lx`** | ② | App keychain（阿里） |
| 友盟 IDFV/IDFA/TOKEN/ZDATA | 同 | 同 | **同** | ② | IDFV / 友盟自己的槽，本 App 组清不掉 |
| 云信 deviceId | `8C882254-…` | `7E2F8961-…` | **`BD8E0FE4-…`** | ② | 沙盒内，每轮重生 |
| AppsFlyerUserId | 有 | 无 | 无 | — | 本两轮未再写 |

## nuid 字节（③，服务端结构）

```
A  ac10000b 6a955912 b22f5596 53d13202
B  ac10000b 6a956041 b22f5596 546fb402
C  ac10000b 6a9562b3 b22f5596 54aca202
```

`ac10000b` = `172.16.0.11` 形态；中间 `b22f5596` 三轮不变。客户端不造这个值。

## 结论

- **did / 数美 smid / UTDID** 在 `9437NAGUWD.com.KKGOO.kk`。清这一组就会第一次生成。did **不是** IDFV（App 还在、IDFV 应不变，did 却换了）。
- **nuid** 仍是 `/common/init` 下发的 ③；空沙盒必打 init。
- **prefs OpenUDID** 走 `org.OpenUDID.slot.*` 粘贴板，清 App keychain 无效。
- **launch body `openudid`** 与 prefs OpenUDID 不是同一个；两边都清了还不变 → 还要卸 App（打 IDFV）或找其它 group 才能第一次 mint。
- 友盟 IDFV/IDFA/TOKEN 同样粘在 vendor / 友盟槽。

不要动整机 `keychain-2.db`。卸 App 会掉 IDFV，本轮未做。

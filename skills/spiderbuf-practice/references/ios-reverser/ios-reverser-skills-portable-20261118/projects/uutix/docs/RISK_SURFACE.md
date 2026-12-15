# UUTIX 风控检测面（从 horn 下发的加密配置离线解密）

> 全部配置用 `AES-128-CBC(key="meituan1sankuai0", IV="0102030405060708")` 解密，
> 模块 `scripts/sakguard_config_pure.py`，明文 `artifacts/horn_sakguard_decrypted_full.json`。

## 1. 检测矩阵

### C 函数（sakguard_func_instructions_config.c_funcs）

| 函数 | 采样上限 |
|---|---|
| `fopen` | 20 |
| `statfs` | 20 |
| `access` | 20 |
| `dladdr` | 20 |
| `_dyld_get_image_name` | 20 |
| `objc_msgSend` | 20 |

### ObjC 方法（oc_funcs）

| 类 | 方法 | 上限 |
|---|---|---|
| `UIDevice` | `name` | 20 |
| `UIDevice` | `systemName` | 20 |
| `CTCarrier` | `carrierName` | 20 |
| `CTCarrier` | `mobileCountryCode` | 20 |
| `NSFileManager` | `fileExistsAtPath:` | 20 |
| `NSFileManager` | `fileExistsAtPath:isDirectory:` | 20 |
| `NSFileManager` | `whl_fileExistsAtPath:` | 20 |
| `NSFileManager` | `whl_fileExistsAtPath:isDirectory:` | 20 |
| `ASIdentifierManager` | `advertisingIdentifier` | 20 |
| `CLLocationManager` | `setDelegate:` | 20 |
| `CLLocationManager` | `startUpdatingLocation` | 20 |
| `NSUserDefaults` | `setObject:forKey:` | 20 |
| `NSURLSession` | `dataTaskWithRequest:completionHandler:` | 20 |
| `NSURLSession` | `dataTaskWithURL:completionHandler:` | 20 |

## 2. 风险路径（58 条）

```
/var/mobile/iGrimace
/var/mobile/Library/Preferences/org.ioshack.igrimace.adv.plist
/var/mobile/Library/Preferences/com.007gaiji.selapp.plist
/Library/MobileSubstrate/DynamicLibraries/ALS.plist
/Library/MobileSubstrate/DynamicLibraries/rstweak.plist
/Library/MobileSubstrate/DynamicLibraries/AXJ.plist
/Library/MobileSubstrate/DynamicLibraries/fakephonelib.plist
/Library/MobileSubstrate/DynamicLibraries/IGG.plist
/Library/MobileSubstrate/DynamicLibraries/AWZ.plist
/Library/MobileSubstrate/DynamicLibraries/iGrimaceX9Tweak.plist
/Library/MobileSubstrate/DynamicLibraries/igvx.plist
/Library/MobileSubstrate/DynamicLibraries/R8.plist
/Library/MobileSubstrate/DynamicLibraries/iGrimace.plist
/Library/MobileSubstrate/DynamicLibraries/V8E.plist
/Library/MobileSubstrate/DynamicLibraries/zorro.plist
/Applications/NZT.app
/Applications/AWZ.app
/var/mobile/awzdata
/var/mobile/hdFaker
/var/mobile/NZTResult.plist
/usr/bin/XGenDaemon.dylib
/var/mobile/GFaker
/var/mobile/nztdata
/usr/bin/iGevo
/var/root/Forge9_fix
/var/root/igvx_fix
/var/root/igvx_flag
/var/mobile/Library/XXAssistant/Lua/LocalLuas/
/Library/ApplicationSupport/XXAssistant/Lua/LocalLuas/
/var/root/igfix
/var/root/igflag
/var/root/R8_fix
/Library/ApplicationSupport/XXAssistant/Lua/Luas/Temp/public
/var/mobile/Library/XXIDEHelper/xsp/
/Library/ApplicationSupport/XXIDEHelper/xsp/
/var/mobile/Library/XXAssistant/Lua/Luas/Temp/public
/Applications/HiddenApi.app
/Applications/Xgen.app
/Applications/BirdFaker9.app
/Applications/VPNMasterPro.app
/Applications/GuizmOVPN.app
/Applications/AXJ.app
/var/touchelf/scripts/
/var/mobile/Media/TouchSprite/lua/
/Applications/iG.app
/Applications/Forge9.app
/Applications/Forge.app
/Applications/GFaker.app
/Applications/hdfakerset.app
/Applications/R8.app
/Applications/Pranava.app
/Applications/RST.app
/Applications/WujiVPN.app
/Applications/TouchSprite.app
/Applications/TouchElf.app
/Applications/igvx.app
/usr/sbin/frida-server
/Developer/usr/bin/debugserver
```

## 3. 风险 dylib 名单（risk_content["2"]）

```
hdfaker.dylib
quickdob.dylib
Unflod.dylib
SogouInputIPhone.dylib
MTTweak.dylib
iAcess.dylib
NZT.dylib
OTRLocation.dylib
txytweak.dylib
GPSTravellerTweak.dylib
GPSTravellerTweak360.dylib
SkyWalkerBaseTweak.dylib
Lithium.dylib
akLocationX.dylib
daniutweak.dylib
gpsmanagerplugin.dylib
pbyy.dylib
jbreak.dylib
GPSCheat.dylib
GPSTravellerTweakProX.dylib
zlocaspritiEx.dylib
locationexpertplugin.dylib
GPSTravellerTweakVIP.dylib
meituana.dylib
MATweakEx.dylib
fakegpsplugin.dylib
TEGPS.dylib
MFTweakEx.dylib
Aerial.dylib
rstweak.dylib
Relocate.dylib
AWZ.dylib
gpsmasterplugin.dylib
ALS.dylib
zAdaptiveKeyboard.dylib
CatSysHelper.dylib
heiying518TweakEx.dylib
0Shadow.dylib
UnSub.dylib
zzzzLiberty.dylib
Liberty.dylib
xCon.dylib
Libertas.dylib
```

## 附：risk_content["5"]

```
/usr/sbin/frida-server
/etc/apt/sources.list.d/electra.list
/etc/apt/sources.list.d/sileo.sources
/.bootstrapped_electra
/usr/lib/libjailbreak.dylib
/jb/lzma
/.cydia_no_stash
/.installed_unc0ver
/jb/offsets.plist
/usr/share/jailbreak/injectme.plist
/etc/apt/undecimus/undecimus.list
/var/lib/dpkg/info/mobilesubstrate.md5sums
/jb/jailbreakd.plist
/jb/amfid_payload.dylib
/jb/libjailbreak.dylib
/usr/libexec/cydia/firmware.sh
/var/lib/cydia
/private/var/Users/
/var/log/apt
/private/var/lib/apt/
/private/var/cache/apt/
/private/var/log/syslog
/Applications/blackra1n.app
/Applications/FakeCarrier.app
/private/var/mobile/Library/SBSettings/Themes
/Library/MobileSubstrate/CydiaSubstrate.dylib
/Applications/Sileo.app
/var/binpack
/Library/PreferenceBundles/LibertyPref.bundle
/Library/PreferenceBundles/ShadowPreferences.bundle
/Library/PreferenceBundles/ABypassPrefs.bundle
/Library/PreferenceBundles/FlyJBPrefs.bundle
/usr/lib/libhooker.dylib
/usr/lib/libsubstitute.dylib
/usr/lib/substrate
/usr/lib/TweakInject
```

## 附：risk_content["6"]

```
/usr/lib/acore/libcore.odsld.dylib
/usr/lib/acore/libodsp2.dylib
/usr/lib/acore/banmaGig.dylib
/usr/lib/acore/libmss.dylib
/usr/lib/acore/libh.dylib
/usr/lib/acore/libbj.dylib
```

## 4. 开关（sakguard_dynamic_new_method_keys）

| 键 | 值 |
|---|---|
| `loadSignature` | `1` |
| `is_shell` | `1` |
| `env_check` | `1` |
| `location_hook` | `1` |
| `sakg_use_sakbaseModel_channel` | `1` |
| `sak_nsurl_switch` | `1` |

## 5. 事件采样率（sakguard_v6_raptor，前 10）

```
[["s/d", 1, 1000], ["c/d", 1, 1000], ["e/d", 1, 1000], ["d/d", 1, 1000], ["b/d", 1, 1000], ["s/l/l", 1, 1000], ["s/l/u", 1, 1000], ["s/l/f", 1, 1000], ["s/l/r", 1, 1000], ["c/l/l", 1, 1000]]
总条目: 58
```

## 6. 风险打分（SAKGuard_Static_Risk_Fine_Config）

```
[{"version": "*", "blacks": "", "44": "091|092|093|094|095", "gray": {"091": 1000, "092": 1000, "093": 1000, "094": 1000, "095": 1000, "111": 1000, "112": 1000, "12": 1000, "13": 1000, "137": 1000, "14": 1000}}, {"version": "5.17.5", "blacks": "03"}]
```

## 7. siua / xid 事件索引

```json
{
 "0": 10,
 "1": "230|162|15|138|147|250|9|160|158|164|249|151|165|167|14|128",
 "2": "1|148|132|294|142|143|154|144|131|150|153|157|253|254|255|315|324|127|166"
}
```
xid 索引条数: 83

## 8. 生物特征采集策略（sakguard_dynamic_bio_keys）

```json
{
 "valid": "1",
 "type": "1|2|3",
 "freq": "1",
 "start_delay": "30",
 "duration": "15",
 "interval_in_min": "15",
 "max_count": "10"
}
```
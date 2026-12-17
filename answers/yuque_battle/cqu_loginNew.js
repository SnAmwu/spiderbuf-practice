(function () {
    try {
        function loadStyleString(css) {
          try {
            var _style = document.createElement('style'),
                _head = document.head ? document.head : document.getElementsByTagName('head')[0];
            _style.type = 'text/css';
            try {
                _style.appendChild(document.createTextNode(css));
            } catch (ex) {
                _style.styleSheet.cssText = css;
            }
            if (_head) {
                _head.appendChild(_style);
            }
            return _style;
          } catch (error) {
            console.error('Error in loadStyleString:', error);
            return null;
          }
        }

        try {
            loadStyleString('@media screen and (orientation: portrait) { .pl_box { width: 20px;height: 30px;background-color: red;opacity: 0;position: fixed;top: -20px;left: -20px;}} @media screen and (orientation: landscape) {.pl_box {width: 30px;height: 20px;background-color: green;opacity: 0;position: fixed;top: -20px;left: -20px;}}')
        } catch (error) {
            console.error('Error loading styles:', error);
        }

        try {
            var newElement = document.createElement('div');
            newElement.classList.add('pl_box');
            newElement.id ='pl_dom';
            if (document.body) {
                document.body.appendChild(newElement);
            }
        } catch (error) {
            console.error('Error creating DOM element:', error);
        }

        var neworientation = {}
        try {
            window.neworientation = neworientation;
        } catch (error) {
            console.error('Error setting neworientation:', error);
        }

        function debounce(func, delay) {
          let timer;
          return function () {
            try {
              clearTimeout(timer);
              timer = setTimeout(function() {
                func.apply(this, arguments);
              }, delay);
            } catch (error) {
              console.error('Error in debounce:', error);
            }
          };
        }

        var customEvent = null;
        try {
            customEvent = document.createEvent('Event');
            customEvent.initEvent('pl_event', true, true);
            customEvent.detail = window.neworientation;
        } catch (error) {
            console.error('Error creating custom event:', error);
        }

        const init = function(){
          try {
            const plDom = document.getElementById('pl_dom');
            if (!plDom) {
                console.warn('pl_dom element not found');
                return;
            }
            const width = plDom.clientWidth;
            const height = plDom.clientHeight;
            if (parseInt(width) < parseInt(height)) {
              neworientation.current = 'portrait';
              neworientation.init = 'portrait';
            } else {
              neworientation.current = 'landscape';
              neworientation.init = 'landscape';
            }
            if (customEvent) {
                document.dispatchEvent(customEvent);
            }
          } catch (error) {
            console.error('Error in init:', error);
          }
        }
        
        try {
            init();
        } catch (error) {
            console.error('Error calling init:', error);
        }

        const handleResize = debounce(function() {
          try {
            init();
          } catch (error) {
            console.error('Error in handleResize:', error);
          }
        }, 300);

        try {
            window.addEventListener('resize', handleResize, false);
        } catch (error) {
            console.error('Error adding resize listener:', error);
        }
    } catch (error) {
        console.error('Critical error in IIFE:', error);
    }
  })();
// 从 DOM 读取登录类型（后端注入）
var openAttestation = 'old';
try {
    var loginTypeEl = document.getElementById('pc-login-page-config-type');
    if (loginTypeEl && loginTypeEl.innerText) {
        openAttestation = loginTypeEl.innerText.trim();
    }
} catch (error) {
    console.error('Error reading login-type:', error);
}

var mediaQueryList = {};
try {
    mediaQueryList.matches = window.neworientation && window.neworientation.init == 'portrait' ? true : false;
} catch (error) {
    console.error('Error accessing neworientation:', error);
    mediaQueryList.matches = false;
}
landscape = false;
portrait = false;
landscape = !mediaQueryList.matches;
portrait = mediaQueryList.matches;
var device = ''
outoinnerHeight = 0;
outoinnerWidth = 0;
var defaultViewportContent = '';

function getViewportSize() {
    var docEl = document.documentElement || {};
    var body = document.body || {};
    return {
        width: window.innerWidth || docEl.clientWidth || body.clientWidth || 0,
        height: window.innerHeight || docEl.clientHeight || body.clientHeight || 0
    };
}

function isPhoneUserAgent() {
    try {
        var ua = (window.navigator && window.navigator.userAgent) || '';
        var hasPhoneToken = /(iPhone|iPod|Mobile|Windows Phone|BlackBerry)/i.test(ua);
        var isAndroidPhone = /(Android|HarmonyOS)/i.test(ua) && !isTabletUserAgent();
        return hasPhoneToken || isAndroidPhone;
    } catch (error) {
        console.error('Error in isPhoneUserAgent:', error);
        return false;
    }
}

function isTabletUserAgent() {
    try {
        var ua = (window.navigator && window.navigator.userAgent) || '';
        var maxTouchPoints = (navigator && navigator.maxTouchPoints) || 0;
        var ipadOs = /Macintosh/i.test(ua) && maxTouchPoints > 1;
        var hasTabletToken = /(iPad|Tablet|Nexus 7|Nexus 9|Nexus 10|SM-T|Lenovo Tab)/i.test(ua);
        var androidTablet = /(Android|HarmonyOS)/i.test(ua) && !/Mobile/i.test(ua);
        return ipadOs || hasTabletToken || androidTablet;
    } catch (error) {
        console.error('Error in isTabletUserAgent:', error);
        return false;
    }
}

function hasCoarsePointer() {
    try {
        return !!(window.matchMedia && window.matchMedia('(pointer: coarse)').matches);
    } catch (error) {
        console.error('Error in hasCoarsePointer:', error);
        return false;
    }
}

function isLikelyPhoneDevice() {
    try {
        if (isPhoneUserAgent()) {
            return true;
        }
        var maxTouchPoints = (navigator && navigator.maxTouchPoints) || 0;
        var viewportSize = getViewportSize();
        var isLandscapeMode = viewportSize.width > viewportSize.height;
        var inFoldableRange = viewportSize.width >= 768 && viewportSize.height > 750;
        return !isTabletUserAgent() && hasCoarsePointer() && maxTouchPoints > 1 && isLandscapeMode && inFoldableRange;
    } catch (error) {
        console.error('Error in isLikelyPhoneDevice:', error);
        return false;
    }
}

function isLegacyTabletLandscape() {
    try {
        var viewportSize = getViewportSize();
        return viewportSize.width >= 768 && viewportSize.height <= 750 && viewportSize.width > viewportSize.height;
    } catch (error) {
        console.error('Error in isLegacyTabletLandscape:', error);
        return false;
    }
}

function shouldUsePcLayout() {
    try {
        // 终端机（打印机等大屏自助设备）没有系统输入法，竖屏也必须走 PC 布局才能用上虚拟键盘
        if (isTerminalDevice()) {
            return true;
        }
        return landscape && (isLegacyTabletLandscape() || !isLikelyPhoneDevice());
    } catch (error) {
        console.error('Error in shouldUsePcLayout:', error);
        return landscape;
    }
}

var TERMINAL_CLASS = 'sid-terminal';
var TERMINAL_RSA_PUBLIC_KEY = '-----BEGIN PUBLIC KEY-----\n' +
    'MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAjVr1zKwohU3xA0afprWL' +
    'SQvIymaSH/V27MedFc+CecXSnORIFMAp4uEIb4taDq/2X4eMeTI66Mu/rB5GKSFDb' +
    'ExF2Gu4NaO/CNDpf1gHMScUrIFCh4CDqzBnx17kclvezLkIK0T8FVa4cRsINvzjbn' +
    'A6jUSMaf6Fm1n9wTAtW6QYBjssGOEtCj+c38PTBdFMmJbXp3brt1tEBesz6lb3Fjp' +
    '76FGvDZ08xtYG8fxYPuiMwKU04eS+mcX/BunwgpU3zwekHYB+PWRIvq0lBry9Wms2' +
    '5sJE5T/RAv5fEuMLbBkfcZK3+7ivSZthTmPpr2Ap/ji70ZZ6u2jvR5VJq+LJHQIDA' +
    'QAB\n-----END PUBLIC KEY-----';
// 低于该宽度只会是手机，不需要探测终端机配置
var TERMINAL_PROBE_MIN_WIDTH = 768;

function isTerminalDevice() {
    try {
        if (document.documentElement.classList.contains(TERMINAL_CLASS)) {
            return true;
        }
    } catch (error) {
        console.error('Error checking terminal class:', error);
    }
    return false;
}

function markTerminalDevice() {
    try {
        document.documentElement.classList.add(TERMINAL_CLASS);
    } catch (error) {
        console.error('Error marking terminal device:', error);
    }
}

/**
 * 是否需要探测终端机配置：仅"竖屏 + 屏幕够宽"时才探测，手机不会命中。
 */
function needTerminalProbe() {
    try {
        var viewportSize = getViewportSize();
        return !shouldUsePcLayout() && viewportSize.width >= TERMINAL_PROBE_MIN_WIDTH;
    } catch (error) {
        console.error('Error in needTerminalProbe:', error);
        return false;
    }
}

/**
 * 解析 CAS 上下文路径（如 /cas）。
 * 登录页形如 https://host/cas/login，其中 /cas 是部署时的上下文路径，
 * 不同环境不同，因此从 location.pathname 动态解析。
 */
function resolveCasBase() {
    try {
        var path = (window.location && window.location.pathname) || '';
        path = path.replace(/\/+$/, '');
        path = path.replace(/\/[^\/]*$/, '');
        if (/^\/[^\/]+$/.test(path)) {
            return path;
        }
        return '';
    } catch (error) {
        console.error('Error resolving cas base:', error);
        return '';
    }
}

function randomString() {
    var $chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
    var maxPos = $chars.length;
    var pwd = '';
    for (var i = 0; i < 32; i++) {
        pwd += $chars.charAt(Math.floor(Math.random() * maxPos));
    }
    return pwd;
}

function getCsrfKeyValue() {
    var key = randomString();
    var base64String = btoa(key);
    var len = base64String.length / 2;
    var value = base64String.substring(0, len) + base64String + base64String.substring(len, base64String.length);
    return {
        key: key,
        value: value
    };
}

/**
 * 逐层解密密文，直到得到可被 JSON.parse 的内容。
 */
function decryptUntilJson(text, aesKey) {
    var cur = String(text).trim();
    for (var i = 0; i < 5 && cur && cur.charAt(0) !== '{'; i++) {
        cur = CryptoJS.AES.decrypt(cur, CryptoJS.enc.Base64.parse(aesKey), {
            mode: CryptoJS.mode.ECB,
            padding: CryptoJS.pad.Pkcs7
        }).toString(CryptoJS.enc.Utf8).trim();
    }
    return cur;
}

/**
 * 解析 get/name 响应，命中终端机则打标记。
 */
function applyTerminalConfig(responseText, aesKey) {
    try {
        var text = responseText;
        if (typeof text === 'string' && text.charAt(0) !== '{') {
            if (!aesKey) {
                return;
            }
            text = decryptUntilJson(text, aesKey);
        }
        var response = JSON.parse(text);
        var source = (response && (response.data || response)) || {};
        var terminalConfig = source.terminalConfig || {};
        if (terminalConfig.softKeyboardEnable) {
            markTerminalDevice();
        }
    } catch (error) {
        console.error('Error applying terminal config:', error);
    }
}

/**
 * 查询当前应用是否为终端机。
 *
 * @param {string} apiBase 接口前缀，由 getDIr() 解析出的 baseUrl 传入。
 *   不能用 window.frontend_base_cas_url —— convertBaseUrl.js 由 deploy.js 异步加载，
 *   本脚本执行到这里时该变量还不存在。
 */
function probeTerminalConfig(apiBase, onDone) {
    var finished = false;
    function finish() {
        if (finished) {
            return;
        }
        finished = true;
        onDone();
    }
    // 超时保护：探测失败不能拖住登录页
    var timer = setTimeout(finish, 3000);
    try {
        // MD5 缺失时无法生成 CSRF 签名，直接按存量逻辑继续
        if (typeof MD5 === 'undefined') {
            clearTimeout(timer);
            finish();
            return;
        }
        var xhr = new XMLHttpRequest();
        // 注意：该接口在 CAS 上下文下（如 /cas），不是前端资源前缀（如 /gate）
        xhr.open('GET', (apiBase || '') + '/api/service/protected/get/name', true);
        var crsf = getCsrfKeyValue();
        var aesKey = null;
        if (typeof JSEncrypt !== 'undefined' && typeof CryptoJS !== 'undefined') {
            try {
                aesKey = CryptoJS.enc.Base64.stringify(CryptoJS.lib.WordArray.random(16));
                var encryptor = new JSEncrypt();
                encryptor.setPublicKey(TERMINAL_RSA_PUBLIC_KEY);
                var encryptedAesKey = encryptor.encrypt(aesKey);
                if (encryptedAesKey) {
                    xhr.setRequestHeader('hasCrypto', 'true');
                    xhr.setRequestHeader('privateKey', encryptedAesKey);
                    xhr.setRequestHeader('Accept', 'application/json, text/plain, */*');
                } else {
                    aesKey = null;
                }
            } catch (encryptError) {
                console.error('Error encrypting terminal probe:', encryptError);
                aesKey = null;
            }
        }
        xhr.setRequestHeader('Content-Type', 'application/json');
        xhr.setRequestHeader('Csrf-Key', crsf.key);
        xhr.setRequestHeader('Csrf-Value', MD5(crsf.value).toString());
        xhr.onreadystatechange = function () {
            if (xhr.readyState !== 4) {
                return;
            }
            if (xhr.status === 200) {
                applyTerminalConfig(xhr.responseText, aesKey);
            }
            clearTimeout(timer);
            finish();
        };
        xhr.onerror = function () {
            clearTimeout(timer);
            finish();
        };
        xhr.send();
    } catch (error) {
        console.error('Error probing terminal config:', error);
        clearTimeout(timer);
        finish();
    }
}

/**
 * 依次加载缺失的加密库，全部就绪（或失败）后执行回调。
 */
function ensureCryptoLibs(assetBase, callback) {
    var pending = [];
    if (typeof MD5 === 'undefined' || typeof CryptoJS === 'undefined') {
        pending.push('/public/crypto/crypto-merged.min.js');
    }
    if (typeof JSEncrypt === 'undefined') {
        pending.push('/public/webauthJs/jsencrypt.min.js');
    }
    if (!pending.length) {
        callback();
        return;
    }
    var remaining = pending.length;
    var done = function () {
        remaining--;
        if (remaining === 0) {
            callback();
        }
    };
    for (var i = 0; i < pending.length; i++) {
        var script = document.createElement('script');
        script.src = assetBase + pending[i];
        script.async = false;
        script.onload = done;
        script.onerror = function () {
            console.error('Failed to load crypto library:', this.src);
            done();
        };
        document.head.appendChild(script);
    }
}

function initLoginPage() {
    try {
        var baseUrl = '';
        try {
            var frontendAddrEl = document.getElementById('frontend-addr');
            if (frontendAddrEl && frontendAddrEl.innerText) {
                baseUrl = frontendAddrEl.innerText;
            }
        } catch (error) {
            console.error('Error getting frontend-addr:', error);
        }

        baseUrl = (baseUrl && baseUrl.replace(/^(https?:\/\/)?[^/]+/, '')) || '';
        try {
            window.frontend_base_url = baseUrl || staticBaseUrl;
        } catch (error) {
            window.frontend_base_url = '';
        }
        baseUrl = window.frontend_base_url;

        // 竖屏大屏可能是终端机：先探测终端机配置，命中后按 PC 布局分流。
        // 加密库加载失败也要继续，探测会降级为不加密请求。
        ensureCryptoLibs(baseUrl, startAuthFlow);

        function startAuthFlow() {
            var casBase = resolveCasBase();
            if (needTerminalProbe() && casBase) {
                // 用 CAS 上下文路径（如 /cas），而非前端资源前缀（如 /gate）
                probeTerminalConfig(casBase, function () {
                    handleLandscape(openAttestation);
                });
            } else {
                if (!casBase) {
                    console.warn('CAS context path not resolved, skip terminal probe');
                }
                // 直接使用从 DOM 读取的 openAttestation 值
                handleLandscape(openAttestation);
            }
        }
    } catch (error) {
        console.error('Error in initLoginPage:', error);
        handleLandscape('old');
    }
}
function handleLandscape(res){
    try {
        var frontendAddrEl = document.getElementById("frontend-addr");
        if (!frontendAddrEl || !frontendAddrEl.innerText) {
            console.error('frontend-addr element not found or has no innerText');
            return;
        }
        
        var url = frontendAddrEl.innerText;
        var script = document.createElement('script');
        script.type = 'text/javascript';
        script.src = url + '/public/deploy/deploy.js?' + (new Date()).getTime();

        var usePcLayout = shouldUsePcLayout();
        if (usePcLayout && res == 'new') {
            device = 'PC';
            script.onload = function () {
                try {
                    if (typeof window.casPageInit === 'function') {
                        window.casPageInit("loginnew");
                    } else {
                        console.warn('casPageInit function not available');
                    }
                } catch (error) {
                    console.error('Error in casPageInit(loginnew):', error);
                }
            };

        } else if (usePcLayout) {
            device = 'PC';
            script.onload = function () {
                try {
                    if (typeof window.casPageInit === 'function') {
                        window.casPageInit("login");
                    } else {
                        console.warn('casPageInit function not available');
                    }
                } catch (error) {
                    console.error('Error in casPageInit(login):', error);
                }
            };
        }
        else {
            device = 'PHONE';
            script.onload = function () {
                try {
                    if (typeof window.casPageInit === 'function') {
                        window.casPageInit("login");
                    } else {
                        console.warn('casPageInit function not available');
                    }
                } catch (error) {
                    console.error('Error in casPageInit(login):', error);
                }
            };
        }
        
    script.onerror = function (e) {
        console.error('Error loading script:', e);
    };
    
        if (document.body) {
            document.body.appendChild(script);
            viewport();
        } else {
            console.error('document.body not available');
        }
    } catch (error) {
        console.error('Error in handleLandscape:', error);
    }
}

try {
    initLoginPage();
} catch (error) {
    console.error('Error calling initLoginPage:', error);
}
try {
    document.addEventListener('pl_event', function(event) {
        try {
            // 终端机竖屏本来就要走 PC 布局，横竖屏切换时不做移动端分流。
            // 必须短路：设备恒竖屏且 device 已被置为 PC，
            // 若继续走下去会命中下面 PC+portrait+new 分支而无限 reload。
            if (isTerminalDevice()) {
                return;
            }
            mediaQueryList.matches = window.neworientation && window.neworientation.current == 'portrait' ? true : false;
            landscape = !mediaQueryList.matches;
            portrait = mediaQueryList.matches;
            var legacyTabletLandscape = isLegacyTabletLandscape();
            var phoneDevice = isLikelyPhoneDevice();

            if (portrait && !outoinnerHeight) {
                outoinnerHeight = window.innerHeight;
                outoinnerWidth = window.innerWidth;
            }
            if (phoneDevice || (device !== 'PC' && !legacyTabletLandscape && outoinnerHeight && window.innerWidth === outoinnerWidth) || (!legacyTabletLandscape && window.innerWidth - window.innerHeight < 100 && window.innerWidth - window.innerHeight > 0))
            {
                var needBackToPhone = phoneDevice && device === 'PC' && openAttestation == 'new';
                device = 'PHONE';
                viewport();
                if (needBackToPhone) {
                    try {
                        location.reload();
                    } catch (reloadError) {
                        console.error('Error reloading page:', reloadError);
                    }
                }
            } else {
                if (device == 'PHONE' && !portrait && openAttestation == 'new' && !phoneDevice) {
                    try {
                        location.reload();
                    } catch (reloadError) {
                        console.error('Error reloading page:', reloadError);
                    }
                } else if (device == 'PC' && portrait && openAttestation == 'new') {
                    try {
                        location.reload();
                    } catch (reloadError) {
                        console.error('Error reloading page:', reloadError);
                    }
                }
                viewport();
            }
        } catch (error) {
            console.error('Error in pl_event handler:', error);
        }
    });
} catch (error) {
    console.error('Error adding pl_event listener:', error);
}    


function viewport() {
    try {
        var viewportMeta = document.querySelector('meta[name="viewport"]');
        if (!viewportMeta) {
            viewportMeta = document.createElement('meta');
            viewportMeta.name = 'viewport';
            if (document.head) {
                document.head.appendChild(viewportMeta);
            }
        }
        if (!defaultViewportContent) {
            defaultViewportContent = (viewportMeta && viewportMeta.content) || 'width=device-width, initial-scale=1';
        }

        function getAndZoomElement(retryCount) {
          try {
            const element = document.getElementById('contentContainer');
            if (element) {
              var shouldScale = device === 'PC' && isLikelyPhoneDevice() && landscape;
              element.style.zoom = shouldScale ? '80%' : '';
            } else if (retryCount < 30) {
              setTimeout(function() {
                getAndZoomElement(retryCount + 1);
              }, 20);
            }
          } catch (error) {
            console.error('Error in getAndZoomElement:', error);
          }
        }

        var shouldScaleViewport = device === 'PC' && isLikelyPhoneDevice() && landscape;
        if (viewportMeta) {
            viewportMeta.content = shouldScaleViewport
                ? 'width=device-width, initial-scale=0.8, maximum-scale=1, user-scalable=0'
                : defaultViewportContent;
        }
        getAndZoomElement(0);
    } catch (error) {
        console.error('Error in viewport:', error);
    }
  };

try {
    viewport();
} catch (error) {
    console.error('Error calling viewport:', error);
}
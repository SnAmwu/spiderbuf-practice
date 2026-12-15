'use strict';
/*
 * 酷牛 net.kuniu SSL 抓包 hook（纯原生 Interceptor，不依赖 ObjC bridge，QuickJS 兼容）:
 *   1) SSL_write(onEnter)/SSL_read(onLeave) —— 系统 libboringssl.dylib + App 自带 boringssl/openssl
 *      自动扫描网络模块 + 延迟加载重试(dlopen 晚的库 120s 内补钩)，按符号地址去重
 *   2) pthread_getname_np 反检测清洗（gum-js-loop/gmain → apple:thread）
 * 二进制 send(meta, ArrayBuffer) → Python 落盘 jsonl → parse_flows.py 还原完整请求/响应
 */
var PREVIEW = 65536;
var hookedMods = {};   // moduleName -> true（hook 成功）
var hookedAddr = {};   // 符号地址 -> true（防别名双钩）

function getMod(name) { try { return Process.getModuleByName(name); } catch (e) { return null; } }
function getExp(m, name) {
  if (!m) return null;
  try { return m.getExportByName(name); } catch (e) {}
  try { return Module.getExportByName(m.name, name); } catch (e) {}
  return null;  // 不做全局符号兜底：可能解析到别的模块导致双钩
}

/* ---------------- SSL_read / SSL_write ---------------- */
function hookSslModule(modName) {
  if (hookedMods[modName]) return true;
  var m = getMod(modName);
  if (!m) return false;
  var pW = getExp(m, 'SSL_write');
  var pR = getExp(m, 'SSL_read');
  if (!pW && !pR) return false;
  if (pW && hookedAddr[pW.toString()]) pW = null;  // 同一实现已钩过
  if (pR && hookedAddr[pR.toString()]) pR = null;
  if (!pW && !pR) { hookedMods[modName] = true; return true; }

  var pAlpn = getExp(m, 'SSL_get0_alpn_selected');
  var fnAlpn = pAlpn ? new NativeFunction(pAlpn, 'void', ['pointer', 'pointer', 'pointer']) : null;
  var alpnCache = {};

  function alpnOf(ssl) {
    var k = ssl.toString();
    if (alpnCache[k] !== undefined) return alpnCache[k];
    var a = '';
    if (fnAlpn) {
      try {
        var pp = Memory.alloc(Process.pointerSize), lp = Memory.alloc(4);
        fnAlpn(ssl, pp, lp);
        var sp = pp.readPointer(), ln = lp.readU32();
        if (!sp.isNull() && ln > 0 && ln < 64) a = sp.readUtf8String(ln);
      } catch (e) {}
    }
    alpnCache[k] = a;
    return a;
  }

  if (pW) {
    hookedAddr[pW.toString()] = true;
    Interceptor.attach(pW, {
      onEnter: function (args) {
        var num = args[2].toInt32();
        if (num <= 0) return;
        var cap = num > PREVIEW ? PREVIEW : num;
        try {
          send({ tag: 'ssl', mod: modName, dir: 'W', ssl: args[0].toString(), total: num, cap: cap, alpn: alpnOf(args[0]) },
               args[1].readByteArray(cap));
        } catch (e) {}
      }
    });
  }
  if (pR) {
    hookedAddr[pR.toString()] = true;
    Interceptor.attach(pR, {
      onEnter: function (args) { this.ssl = args[0]; this.buf = args[1]; },
      onLeave: function (ret) {
        var n = ret.toInt32();
        if (n <= 0) return;
        var cap = n > PREVIEW ? PREVIEW : n;
        try {
          send({ tag: 'ssl', mod: modName, dir: 'R', ssl: this.ssl.toString(), total: n, cap: cap, alpn: alpnOf(this.ssl) },
               this.buf.readByteArray(cap));
        } catch (e) {}
      }
    });
  }
  hookedMods[modName] = true;
  send({ tag: 'hook', what: 'ssl:' + modName, ok: true, SSL_write: !!pW, SSL_read: !!pR, alpn: !!pAlpn, base: m.base.toString() });
  return true;
}

function scanAndHook() {
  // 固定目标 + 按名字扫描可能自带 TLS 的模块
  var names = ['libboringssl.dylib', 'boringssl'];
  try {
    Process.enumerateModules().forEach(function (m) {
      var n = m.name || '';
      if (!hookedMods[n] && /boringssl|openssl|libssl|^ssl$|cronet/i.test(n)) names.push(n);
    });
  } catch (e) {}
  var cnt = 0;
  names.forEach(function (n) { if (hookSslModule(n)) cnt++; });
  return cnt;
}

/* ---------------- 反检测: pthread_getname_np 线程名清洗 ---------------- */
(function () {
  var p = null;
  try { if (Module.findGlobalExportByName) p = Module.findGlobalExportByName('pthread_getname_np'); } catch (e) {}
  if (!p) { try { p = Module.getExportByName('libsystem_pthread.dylib', 'pthread_getname_np'); } catch (e) {} }
  if (!p) { send({ tag: 'hook', what: 'pthread_getname_np', ok: false }); return; }
  Interceptor.attach(p, {
    onEnter: function (a) { this.buf = a[1]; this.len = a[2].toInt32(); },
    onLeave: function (ret) {
      try {
        if (!this.buf || this.buf.isNull() || this.len <= 0) return;
        var s = this.buf.readUtf8String(this.len < 64 ? this.len : 64);
        if (s && /gum-js|gmain|gdbus|frida|pool-spawn/i.test(s)) {
          this.buf.writeUtf8String('apple:thread');
        }
      } catch (e) {}
    }
  });
  send({ tag: 'hook', what: 'pthread_getname_np', ok: true });
})();

/* ---------------- 启动扫描 + 延迟模块补钩 ---------------- */
scanAndHook();
var tries = 0;
var timer = setInterval(function () {
  tries++;
  scanAndHook();
  if (tries >= 40) { clearInterval(timer); send({ tag: 'hook', what: 'rescan_done', tries: tries }); }
}, 3000);

/* 网络相关模块清单（确认自建 TLS/QUIC 线索） */
(function () {
  var mods = [];
  try {
    Process.enumerateModules().forEach(function (m) {
      var n = m.name || '';
      if (/ssl|tls|quic|http|network|cronet|openssl|boring|cfnetwork|nw_|mars|net/i.test(n)) {
        mods.push({ name: n, base: m.base.toString(), size: m.size });
      }
    });
  } catch (e) {}
  send({ tag: 'modules', mods: mods.slice(0, 100) });
})();

send({ tag: 'ready', frida: (typeof Frida !== 'undefined' ? Frida.version : 'n/a'), pid: Process.id });

'use strict';
/*
 * canary.js —— 魔改 frida 检测回归金丝雀（P5）。
 *
 * 原理:以"App 检测器"视角,经 NativeFunction 直调 libsystem/mach 导出(与真实
 *       检测器同路径),跑全部已知检测向量,输出暴露面报告。stealth hook 对
 *       canary 同样生效 → 可验证每层 hook 的有效性。
 *
 * 分类:CRITICAL = 原始 frida 特征;RENAMED = 我方改名特征(仍暴露);
 *       hidden = 枚举不到(目标态)。
 * 环境:frida 17 QJS 裸注入;iOS arm64;实测校准点见 frida-mod/canary/README.md。
 * 输出:send({t:'canary', vectors:V}) 单次大报告。
 */
function gx (n) { try { return Module.findGlobalExportByName (n); } catch (e) { return null; } }
function nf (p, r, a) { try { return new NativeFunction (p, r, a); } catch (e) { return null; } }
function safeName (p, max) {                       // 逐字节 ASCII,避开非法 UTF-8 抛错
  var s = '';
  for (var i = 0; i < max; i++) { var b = p.add (i).readU8 (); if (b === 0) break; s += String.fromCharCode (b); }
  return s;
}

var R_CRIT = /gum-js-loop|gum-js|frida|gmain|gdbus|pool-spawner|pool-frida/i;
var R_RENAMED = /ios-ui-loop|system-mainloop|pool-corea|pool-workerq|core-agentd|SystemScrpt|CoreaServic/i;
var R_ANY = /gum-js-loop|gum-js|frida|gmain|gdbus|pool-spawner|pool-frida|ios-ui-loop|system-mainloop|pool-corea|pool-workerq|core-agentd|SystemScrpt|CoreaServic|coreload|systemagent/i;

var V = {};
function done (name, exposed, detail) { V[name] = { exposed: exposed, detail: detail }; }

// ── 公共句柄 ──
var task_self = ptr (gx ('mach_task_self_').readU32 ());
var fn_task_threads = nf (gx ('task_threads'), 'int', ['pointer', 'pointer', 'pointer']);
var fn_thread_info = nf (gx ('thread_info'), 'int', ['uint32', 'int', 'pointer', 'pointer']);
var fn_pthread_getname = nf (gx ('pthread_getname_np'), 'int', ['pointer', 'pointer', 'uint64']);
var fn_pthread_from_mach = nf (gx ('pthread_from_mach_thread_np'), 'pointer', ['uint32']);
var fn_dyld_count = nf (gx ('_dyld_image_count'), 'uint32', []);
var fn_dyld_name = nf (gx ('_dyld_get_image_name'), 'pointer', ['uint32']);
var fn_dyld_header = nf (gx ('_dyld_get_image_header'), 'pointer', ['uint32']);
// mach_vm_region_recurse 实测 iOS 15.8.8: depth=0 + infoCnt=19 才返回 0(d0c10 报 kr=4)
var fn_region_recurse = nf (gx ('mach_vm_region_recurse'), 'int', ['pointer', 'pointer', 'pointer', 'pointer', 'pointer', 'pointer']);
var fn_vm_read = nf (gx ('vm_read'), 'int', ['pointer', 'uint64', 'uint64', 'pointer', 'pointer']);

function imageRanges () {                          // dyld 镜像 __TEXT 范围(App 视角,不含 agent)
  var ranges = [];
  try {
    var n = fn_dyld_count ();
    for (var i = 0; i < n; i++) {
      var hdr = fn_dyld_header (i);
      if (hdr.isNull () || hdr.readU32 () !== 0xFEEDFACF) continue;
      try {
        var ncmds = hdr.add (16).readU32 ();
        var off = hdr.add (32);
        for (var c = 0; c < ncmds; c++) {
          var cmd = off.readU32 (), cmdsize = off.add (4).readU32 ();
          if (cmd === 0x19 && safeName (off.add (8), 16) === '__TEXT') {   // LC_SEGMENT_64
            ranges.push ({ base: off.add (24).readU64 (), size: off.add (32).readU64 () });
            break;
          }
          off = off.add (cmdsize);
        }
      } catch (e) {}
    }
  } catch (e) {}
  return ranges;
}
function inImages (addr, imgs) {
  for (var i = 0; i < imgs.length; i++)
    if (addr >= imgs[i].base && addr < imgs[i].base.add (imgs[i].size)) return true;
  return false;
}

// ── V1: 线程名(task_threads + thread_info EXT / pthread_getname 双路径) ──
try {
  var thPortsPtr = Memory.alloc (8), thCntPtr = Memory.alloc (4);
  var kr = fn_task_threads (task_self, thPortsPtr, thCntPtr);
  if (kr !== 0) throw new Error ('task_threads kr=' + kr);
  var cnt = thCntPtr.readU32 ();
  var listBase = thPortsPtr.readPointer ();
  var crit = [], renamed = [], all = [];
  for (var i = 0; i < cnt; i++) {
    var port = listBase.add (i * 4).readU32 ();
    var name0 = null, name1c = null, nameP = null, k2 = -999;
    try {
      var buf = Memory.alloc (256), infoCnt = Memory.alloc (4);
      infoCnt.writeU32 (64);
      k2 = fn_thread_info (port, 5 /* THREAD_EXTENDED_INFO */, buf, infoCnt);
      if (k2 === 0) {
        name0 = safeName (buf, 64);              // pth_name @ +0x00(文档结构)
        name1c = safeName (buf.add (0x1c), 32);  // stealth v1 hook 偏移,复核
      }
    } catch (e) {}
    try {
      var pth = fn_pthread_from_mach (port);
      if (pth && !pth.isNull ()) {
        var nb = Memory.alloc (64);
        if (fn_pthread_getname (pth, nb, 64) === 0) nameP = safeName (nb, 64);
      }
    } catch (e) {}
    var nm = name0 || nameP || ('<kr' + k2 + '>');
    all.push ({ port: port, name: nm, at1c: name1c, namePthread: nameP });
    if (R_CRIT.test (nm) || (nameP && R_CRIT.test (nameP))) crit.push (nm);
    else if (R_RENAMED.test (nm) || (nameP && R_RENAMED.test (nameP))) renamed.push (nm);
  }
  done ('thread_names', crit.length + renamed.length > 0,
    { threads: cnt, critical: crit, renamed: renamed, note: '主判定=pthread_getname_np 路径(真实检测器用法);thread_info 原始值见 all', all: all });
} catch (e) { done ('thread_names', null, { err: String (e) }); }

// ── V2: 匿名 RX 区(mach_vm_region_recurse d0c19 原生遍历) ──
try {
  var imgs = imageRanges ();
  var addrP = Memory.alloc (8), sizeP = Memory.alloc (8), depthP = Memory.alloc (4), infoP = Memory.alloc (512), infoCntP = Memory.alloc (4);
  var addr = uint64 (0), regions = 0, anonRx = [], totalRx = 0;
  while (regions < 8192) {
    addrP.writeU64 (addr); depthP.writeU32 (0); infoCntP.writeU32 (19);
    var k = fn_region_recurse (task_self, addrP, sizeP, depthP, infoP, infoCntP);
    if (k !== 0) break;
    var a = addrP.readU64 (), sz = sizeP.readU64 (), prot = infoP.readU32 ();
    regions++;
    if (prot & 4) {
      totalRx++;
      if (!inImages (a, imgs)) {
        var magic = null;
        try { magic = '0x' + ptr (a).readU32 ().toString (16); } catch (e) {}
        anonRx.push ({ addr: a.toString (), size: sz.toString (), magic: magic });
      }
    }
    addr = a.add (sz);
  }
  var tramp = anonRx.filter (function (r) {
    try { var m = parseInt ((r.magic || '').replace ('0x', ''), 16); return m === 0x58000050 || (m & 0xFFFF0000) === 0x58000000; } catch (e) { return false; }
  });
  done ('vm_regions', anonRx.length > 0,
    { regions: regions, rxTotal: totalRx, anonRx: anonRx.length, trampSuspects: tramp.length, samples: anonRx.slice (0, 8) });
} catch (e) { done ('vm_regions', null, { err: String (e) }); }

// ── V3: dyld 镜像名 ──
try {
  var n3 = fn_dyld_count (), bad3 = [];
  for (var i3 = 0; i3 < n3; i3++) {
    var nm3 = safeName (fn_dyld_name (i3), 512);
    if (/frida|cynject|cycript|substrate|coreservice\.dylib|gum-js/i.test (nm3)) bad3.push (nm3);
  }
  done ('dyld_images', bad3.length > 0, { images: n3, hits: bad3 });
} catch (e) { done ('dyld_images', null, { err: String (e) }); }

// ── V4: 内存串扫描(只扫 RX 区;vm_read 真读,绕过 memmem hook 的路径) ──
try {
  var needles = ['frida:rpc', 're.frida.', 'gum-js-loop', 'FridaAgent', 'gum-js',
    're.coreload.', 're.corea.', 'ios-ui-loop', 'CoreaServic', 'SystemScrpt', 'core-agentd'];
  var imgs2 = imageRanges ();
  var aP = Memory.alloc (8), sP = Memory.alloc (8), dP = Memory.alloc (4), iP = Memory.alloc (512), cP = Memory.alloc (4);
  var dataP = Memory.alloc (8);
  var addr2 = uint64 (0), scanned = 0, found = [], readFail = 0;
  while (scanned < 4096) {
    aP.writeU64 (addr2); dP.writeU32 (0); cP.writeU32 (19);
    var k4 = fn_region_recurse (task_self, aP, sP, dP, iP, cP);
    if (k4 !== 0) break;
    var ra = aP.readU64 (), rs = sP.readU64 (), rp = iP.readU32 ();
    scanned++;
    if ((rp & 4) && rs.compare (0x1000) >= 0 && rs.compare (0x2000000) <= 0) {          // 只扫可执行区
      var buf = ptr (0), got = 0, ok = false;
      try {
        if (fn_vm_read (task_self, ra, rs, dataP, cP) === 0) { buf = dataP.readPointer (); got = cP.readU32 (); ok = true; }
        else readFail++;
      } catch (e) { readFail++; }
      if (ok && !buf.isNull () && got > 0) {
        for (var nd = 0; nd < needles.length; nd++) {
          (function (needle) {                       // IIFE 定值捕获
            var hex = needle.split ('').map (function (ch) { return ('0' + ch.charCodeAt (0).toString (16)).slice (-2); }).join (' ').toUpperCase ();
            try {
              Memory.scan (buf, got, hex, {
                onMatch: function (a2) { found.push ({ needle: needle, region: ra.toString () }); return 'stop'; },
                onError: function () {}, onComplete: function () {}
              });
            } catch (e) {}
          }) (needles[nd]);
        }
      }
    }
    addr2 = ra.add (rs);
  }
  var uniq = {}, fd = [];
  found.forEach (function (f) { var key = f.needle + '@' + f.region; if (!uniq[key]) { uniq[key] = 1; fd.push (f); } });
  done ('mem_scan', fd.length > 0, { regionsScanned: scanned, vmReadFail: readFail, hitCount: fd.length, hits: fd.slice (0, 12) });
} catch (e) { done ('mem_scan', null, { err: String (e) }); }

// ── V5: mach 端口服务名(bootstrap_look_up) ──
try {
  var fn_special = nf (gx ('task_get_special_port'), 'int', ['pointer', 'int', 'pointer']);
  var fn_lookup = nf (gx ('bootstrap_look_up'), 'int', ['pointer', 'pointer', 'pointer']);
  var bootP = Memory.alloc (8);
  var k5 = fn_special (task_self, 4 /* TASK_BOOTSTRAP_PORT */, bootP);
  if (k5 !== 0) throw new Error ('task_get_special_port kr=' + k5);
  var boot = bootP.readPointer ();
  var names5 = ['re.frida.server', 're.coreload.svc', 're.frida.helper', 're.frida.Helper',
    're.frida.AgentSession17', 're.frida.AgentController17', 're.frida.HostSession17',
    're.frida.AuthenticationService17', 're.frida.TransportBroker17', 're.frida.Channel17',
    're.frida.BusSession17', 're.frida.Gadget', 're.frida.Error',
    're.corea.AgentSession17', 're.corea.AgentController17', 're.corea.HostSession17'];
  var found5 = [];
  names5.forEach (function (nm) {
    try {
      var outP = Memory.alloc (8);
      var kr5 = fn_lookup (boot, Memory.allocUtf8String (nm), outP);
      if (kr5 === 0 && !outP.readPointer ().isNull ()) found5.push ({ name: nm, port: outP.readU32 () });
    } catch (e) {}
  });
  done ('mach_ports', found5.length > 0, { hits: found5 });
} catch (e) { done ('mach_ports', null, { err: String (e) }); }

// ── V6: localhost 端口(裸 socket/connect;frida Socket API 在本 build 恒 open 不可信) ──
try {
  var fn_socket = nf (gx ('socket'), 'int', ['int', 'int', 'int']);
  var fn_connect = nf (gx ('connect'), 'int', ['int', 'pointer', 'uint32']);
  var fn_close = nf (gx ('close'), 'int', ['int']);
  var open = [];
  [27042, 27045, 22].forEach (function (port) {
    var fd = -1;
    try {
      fd = fn_socket (2 /* AF_INET */, 1 /* SOCK_STREAM */, 0);
      if (fd >= 0) {
        var sa = Memory.alloc (16);
        sa.writeU16 (2);                              // sin_family
        sa.add (2).writeU16 (((port & 0xff) << 8) | ((port >> 8) & 0xff));  // 大端端口
        sa.add (4).writeU32 (0x0100007F);             // 127.0.0.1 (网络序)
        var r = fn_connect (fd, sa, 16);
        if (r === 0) open.push ({ port: port, state: 'open' });
        fn_close (fd);
      }
    } catch (e) { if (fd >= 0) try { fn_close (fd); } catch (e2) {} }
  });
  done ('tcp_ports', open.length > 0, { open: open });
} catch (e) { done ('tcp_ports', null, { err: String (e) }); }

// ── V7: ptrace 三路语义(libc / syscall() 封装;svc 内嵌汇编另见 P1) ──
try {
  var fn_ptrace = nf (gx ('ptrace'), 'long', ['int', 'int', 'pointer', 'long']);
  var r1 = fn_ptrace (31 /* PT_DENY_ATTACH */, 0, ptr (0), 0);
  var r2 = -999;
  try { r2 = fn_ptrace (10 /* PT_ATTACH */, Process.id, ptr (0), 0); } catch (e) {}
  var r3 = -999;
  try {
    var fn_syscall = nf (gx ('syscall'), 'long', ['long', 'long', 'long', 'long', 'long']);
    r3 = fn_syscall (26 /* SYS_ptrace */, 31, 0, 0, 0);
  } catch (e) {}
  done ('ptrace', false, { denyRet: r1.toString (), attachRet: r2.toString (), syscallPathRet: r3.toString (),
    note: 'exposed 固定 false;数值供 stealth 前后对照(stealth 后 deny/syscall 应 0,attach 应 -1)' });
} catch (e) { done ('ptrace', null, { err: String (e) }); }

// ── V8: sysctl P_TRACED(实测 iOS 15.8.8 沙箱封锁 KERN_PROC → 记为 info,非有效向量) ──
try {
  var fn_sysctl = nf (gx ('sysctl'), 'int', ['pointer', 'uint32', 'pointer', 'pointer', 'pointer', 'uint64']);
  var mib = Memory.alloc (16); mib.writeU32 (1); mib.add (4).writeU32 (14); mib.add (8).writeU32 (Process.id); mib.add (12).writeU32 (0);
  var kbuf = Memory.alloc (2048), klen = Memory.alloc (8); klen.writeU64 (2048);
  var k8 = fn_sysctl (mib, 4, kbuf, klen, ptr (0), uint64 (0));
  var errno8 = -1;
  try { var fe = nf (gx ('__error'), 'pointer', []); if (fe) errno8 = fe ().readU32 (); } catch (e) {}
  var pflag = k8 === 0 ? kbuf.add (0x20).readU32 () : null;
  done ('sysctl', false, { kr: k8, errno: errno8, pflag: pflag === null ? null : pflag.toString (16),
    note: k8 !== 0 ? 'KERN_PROC 被沙箱封锁(errno=' + errno8 + ')——iOS 上非有效反调试向量,记 info' : 'traced=' + ((pflag & 0x800) !== 0) });
} catch (e) { done ('sysctl', null, { err: String (e) }); }

// ── V9: 异常端口(7 参形式;mask 0x3fe = iOS 合法全集) ──
try {
  var fn_exc = nf (gx ('task_get_exception_ports'), 'int', ['pointer', 'uint32', 'pointer', 'pointer', 'pointer', 'pointer', 'pointer']);
  var mP = Memory.alloc (256), mCntP = Memory.alloc (4), hP = Memory.alloc (256), bP = Memory.alloc (256), bCntP = Memory.alloc (4);
  mCntP.writeU32 (64); bCntP.writeU32 (64);
  var k9 = fn_exc (task_self, 0x3fe, mP, mCntP, hP, bP, bCntP);
  var handlers = [];
  if (k9 === 0) {
    var c9 = mCntP.readU32 ();
    for (var i9 = 0; i9 < c9; i9++) {
      var hp = hP.add (i9 * 4).readU32 ();
      handlers.push ({ mask: '0x' + mP.add (i9 * 4).readU32 ().toString (16), handler: hp });
    }
  }
  var nonzero = handlers.filter (function (h) { return h.handler !== 0; });
  done ('exception_ports', nonzero.length > 0,
    { kr: k9, count: k9 === 0 ? mCntP.readU32 () : -1, handlers: handlers,
      note: '对照组(空脚本)同 iOS 默认 count=2 handler=0;仅当 frida exceptor 装真实端口(HWBP/Stalker)才暴露' });
} catch (e) { done ('exception_ports', null, { err: String (e) }); }

// ── V10: getenv / 路径 access ──
try {
  var fn_getenv = nf (gx ('getenv'), 'pointer', ['pointer']);
  var dyIns = fn_getenv (Memory.allocUtf8String ('DYLD_INSERT_LIBRARIES'));
  var fn_access = nf (gx ('access'), 'int', ['pointer', 'int']);
  var paths = ['/var/jb', '/var/jb/usr/sbin/systemagentd', '/var/jb/usr/lib/frida-2.0/coreservice.dylib',
    '/usr/sbin/frida-server', '/usr/lib/frida-1.0/frida-agent.dylib', '/Applications/Cydia.app', '/etc/apt'];
  var exist = [];
  paths.forEach (function (p) { try { if (fn_access (Memory.allocUtf8String (p), 0) === 0) exist.push (p); } catch (e) {} });
  done ('env_path', exist.length > 0 || !dyIns.isNull (),
    { dyldInsert: dyIns.isNull () ? null : safeName (dyIns, 256), existing: exist });
} catch (e) { done ('env_path', null, { err: String (e) }); }

// ── 信息面(先填,防 backtrace 分支先发报告丢字段) ──
try {
  V._info = {
    scriptRuntime: (function(){ try { return Script.runtime; } catch(e){ return '?'; } })(),
    modCount: Process.enumerateModules ().length,
    agentInModules: Process.enumerateModules ().some (function (m) { return m.name === 'coreservice.dylib' || /frida-agent|gum-js/i.test (m.name); })
  };
} catch (e) { V._info = { err: String (e) }; }

// ── V11: FUZZY backtrace in hook(level3 backtracer patch 复证) ──
try {
  var fn_open = gx ('open');
  var fired = 0, fridaFrames = 0, total = 0, sample = [];
  Interceptor.attach (fn_open, { onEnter: function (a) {
    if (fired) return; fired = 1;
    try {
      var bt = Thread.backtrace (this.context, Backtracer.FUZZY);
      total = bt.length;
      bt.forEach (function (adr) {
        var m = null; try { m = Process.findModuleByAddress (adr); } catch (e) {}
        var nm = m ? m.name : '<anonymous>';
        if (R_ANY.test (nm)) fridaFrames++;
        if (sample.length < 12) sample.push (nm);
      });
      done ('backtrace', fridaFrames > 0, { total: total, fridaFrames: fridaFrames, sample: sample });
    } catch (e) { done ('backtrace', null, { err: String (e) }); }
    send ({ t: 'canary', vectors: V });
  }});
  var cOpen = nf (fn_open, 'int', ['pointer', 'int']);
  cOpen (Memory.allocUtf8String ('/dev/null'), 0);
  if (!fired) { done ('backtrace', null, { err: 'hook not fired' }); send ({ t: 'canary', vectors: V }); }
} catch (e) { done ('backtrace', null, { err: String (e) }); send ({ t: 'canary', vectors: V }); }

setTimeout (function () { try { if (!V.backtrace) send ({ t: 'canary', vectors: V }); } catch (e) {} }, 4000);

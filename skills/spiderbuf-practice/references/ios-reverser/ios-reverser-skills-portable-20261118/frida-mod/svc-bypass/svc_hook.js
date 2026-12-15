'use strict';
/*
 * svc_hook.js —— P1: svc #0x80 指令层反检测(对会 svc 直调的国产加固 SDK)。
 *
 * 原理: App 内嵌汇编经 svc #0x80(x16=syscall 号)直调内核,完全绕过 libc hook。
 *       本脚本扫描目标模块 __text 的 svc 指令(arm64 LE: 01 10 00 D4),
 *       逐址 Interceptor.attach,在指令前读 x16,对反调试类调用就地失效:
 *         x16=26  ptrace: x0(请求)改为 -1 → 内核返回 EINVAL,零副作用
 *         x16=202 sysctl: 记录并在 onLeave 清 kinfo_proc.p_flag 的 P_TRACED
 *       其它 syscall 仅计数记录(供谱系/新增检测研判)。
 *
 * 用法(spawn 时 resume 前注入,配合 runtime-stealth-v2.js):
 *   默认扫"App 自带模块"(可执行文件 + 非系统/非 dyld cache 路径的 bundle 内框架)。
 *   需要扫指定模块时改 SVC_MODULES(名字子串数组);SVC_MAX_HOOKS 限上限(默认 800)。
 *
 * 输出: send({t:'svc_ready', ...}) + 命中明细(svc_hit,限量)。
 *
 * 稳定性纪律: 相邻 svc 间距 <16B 的跳过(arm64 跳板占 16B,重定位区重叠会让第二次
 * attach 失败甚至踩坏第一个跳板);单模块 svc 过密只取前 SVC_MAX_HOOKS 个。
 * 实测(svc-bypass/README.md): Preferences 主程序 38 址全装不崩。
 */
var SVC_MODULES = null;            // null=自动(非系统路径);或 ['模块名子串',...]
var SVC_MAX_HOOKS = 800;
var SVC_LOG_FIRST = 20;            // 每类 syscall 记录前 N 条命中明细

function isAppModule (m) {
  if (!m.path) return false;
  if (m.path.indexOf ('/System/') === 0 || m.path.indexOf ('/usr/lib/') === 0) return false;
  if (m.path.indexOf ('dyld_shared_cache') !== -1) return false;
  return true;
}
function pickModules () {
  var mods = [];
  if (SVC_MODULES && SVC_MODULES.length) {
    Process.enumerateModules ().forEach (function (m) {
      for (var i = 0; i < SVC_MODULES.length; i++)
        if (m.name.indexOf (SVC_MODULES[i]) !== -1) { mods.push (m); return; }
    });
    return mods;
  }
  return Process.enumerateModules ().filter (isAppModule);
}

var stats = { modules: 0, sites: 0, hooked: 0, skippedNear: 0, skippedCap: 0, failed: 0, bySyscall: {} };
var hitLog = [];
var hookedAddrs = [];

function nearHooked (addr) {
  for (var i = 0; i < hookedAddrs.length; i++)
    if (addr.sub (hookedAddrs[i]) < 16 && hookedAddrs[i].sub (addr) < 16) return true;
  return false;
}
function logHit (kind, addr, extra) {
  var c = stats.bySyscall[kind] || 0;
  stats.bySyscall[kind] = c + 1;
  if (hitLog.length < 200) {
    var m = null; try { m = Process.findModuleByAddress (addr); } catch (e) {}
    hitLog.push ({ kind: kind, addr: addr.toString (), mod: m ? m.name : '?',
      off: m ? '0x' + addr.sub (m.base).toString (16) : '?', extra: extra || null });
  }
}

function hookSvcAt (addr) {
  Interceptor.attach (addr, {
    onEnter: function (args) {
      try {
        var nr = this.context.x16.toInt32 ();
        this.nr = nr;
        if (nr === 26) {                                 // ptrace
          var req = this.context.x0.toInt32 ();
          this.req = req;
          if (req === 31 || req === 10 || req === 14) {  // DENY_ATTACH/ATTACH/ATTACHEXC → 失效
            this.context.x0 = ptr (-1);                  // 请求号改 -1 → EINVAL
            logHit ('ptrace-neutralized', addr, { req: req });
          } else logHit ('ptrace-other', addr, { req: req });
        } else if (nr === 202) {                         // sysctl
          var name = this.context.x0;
          this.clear = false;
          try {
            if (!name.isNull () && name.readU32 () === 1 && name.add (4).readU32 () === 14) {
              this.oldp = this.context.x2; this.clear = true;
            }
          } catch (e) {}
          logHit ('sysctl', addr, { kp: this.clear });
        } else if (nr < 0) logHit ('mach-trap-' + nr, addr, null);
        else logHit ('sys-' + nr, addr, null);
      } catch (e) { logHit ('err-' + String (e).slice (0, 40), addr, null); }
    },
    onLeave: function () {
      try {
        if (this.nr === 202 && this.clear && this.oldp && !this.oldp.isNull ()) {
          var f = this.oldp.add (0x20).readU32 ();
          if (f & 0x800) this.oldp.add (0x20).writeU32 (f & ~0x800);
        }
      } catch (e) {}
    }
  });
}

(function main () {
  var mods = pickModules ();
  stats.modules = mods.length;
  mods.forEach (function (m) {
    try {
      var addrs = [];
      Memory.scan (m.base, m.size, '01 10 00 D4', {
        onMatch: function (addr) { addrs.push (addr); },
        onError: function () {}, onComplete: function () {}
      });
      addrs.sort (function (a, b) { return a.compare (b); });
      for (var i = 0; i < addrs.length; i++) {
        stats.sites++;
        if (stats.hooked >= SVC_MAX_HOOKS) { stats.skippedCap++; continue; }
        if (nearHooked (addrs[i])) { stats.skippedNear++; continue; }
        try {
          hookSvcAt (addrs[i]);
          hookedAddrs.push (addrs[i]);
          stats.hooked++;
        } catch (e) { stats.failed++; }
      }
    } catch (e) {}
  });
  send ({ t: 'svc_ready', stats: stats, sample: hitLog.slice (0, 30) });
})();

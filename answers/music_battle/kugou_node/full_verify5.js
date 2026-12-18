
const fs = require('fs');
let code = fs.readFileSync('kugou_verify.js','utf-8');
code = code.split('"undefined"!=typeof exports&&"undefined"!=typeof module').join('false');
code = code.split('"function"==typeof define&&define.amd').join('false');
// 截断：只要 UMD 模块头到 getInterFacePublic 结束为止（前面分析 5966 处），加上 RSA(26550起) AES(6141起) 段
// 直接全量但捕获静默错误：包一层
global.self = global;
global.window = global;
const elStub = () => new Proxy(function(){}, {
  get: (t,p) => {
    if (p==='style') return new Proxy({},{get:()=>'' , set:()=>true});
    if (p==='classList') return {add(){},remove(){},toggle(){}};
    if (p==='appendChild'||p==='removeChild'||p==='addEventListener'||p==='setAttribute') return ()=>{};
    if (p==='getElementsByClassName'||p==='querySelectorAll') return ()=>[];
    if (p==='querySelector'||p==='getElementsByTagName') return ()=>null;
    if (p===Symbol.toPrimitive) return ()=>'';
    return elStub();
  },
  set: () => true,
  apply: () => elStub(),
});
global.navigator = {userAgent:'Mozilla/5.0 Chrome/120.0', match:()=>false, language:'zh-CN'};
global.document = new Proxy({}, {get:(t,p)=>{
  if (p==='createElement') return ()=>elStub();
  if (p==='getElementsByTagName') return ()=>[];
  if (p==='getElementsByClassName') return ()=>[];
  if (p==='querySelector') return ()=>elStub();
  if (p==='body'||p==='documentElement') return elStub();
  if (p==='cookie') return '';
  return elStub();
}});
global.location = {href:'https://www.kugou.com/', protocol:'https:'};
try { eval(code); } catch(e) { console.log('EVAL ERR:', e.message); }
console.log('post-eval:', JSON.stringify({RSA: typeof global.RSA, AES: typeof global.AES, gif: typeof global.getInterFacePublic, faultylabs: typeof global.faultylabs}));

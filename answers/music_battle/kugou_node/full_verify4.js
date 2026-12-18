
const fs = require('fs');
let code = fs.readFileSync('kugou_verify.js','utf-8');
code = code.split('"undefined"!=typeof exports&&"undefined"!=typeof module').join('false');
code = code.split('"function"==typeof define&&define.amd').join('false');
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
global.self = global;
global.navigator = {userAgent:'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0', match:()=>false, language:'zh-CN'};
global.window = global;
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
try {
  eval(code);
  console.log(JSON.stringify({RSA: typeof global.RSA, AES: typeof global.AES, gif: typeof global.getInterFacePublic}));
  const key = 'ABCDEFGHIJKLMNOP';
  const enc = global.AES.encrypt('{}', key);
  console.log('AES out:', JSON.stringify({key: enc.key, enc: String(enc.encryptedStr)}).slice(0,300));
  const pkPayload = JSON.stringify({clienttime:1797480000000, key: enc.key});
  const pk = global.RSA.encrypt(pkPayload);
  console.log('pk head:', String(pk).slice(0,80), 'len', String(pk).length);
} catch(e) { console.log('ERR:', e.message); }

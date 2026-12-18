
const fs = require('fs');
global.navigator = {userAgent:'Mozilla/5.0', match: () => false};
global.window = global;
// mod_rsa.js 是 (function(e){...})({md5:...}) 型 IIFE？先看它导出什么
const code = fs.readFileSync('mod_rsa.js','utf-8');
try { eval(code); } catch(e) { console.log('eval err:', e.message); }
console.log('has faultylabs:', typeof faultylabs);
console.log('window keys w/ RSA:', Object.getOwnPropertyNames(global).filter(k=>/rsa|RSA|encrypt/i.test(k)));

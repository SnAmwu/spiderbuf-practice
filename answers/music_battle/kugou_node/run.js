
const infSign = require('./infSign.min.js');
const n = String(Date.now());
// 模拟浏览器全局（防 navigator 引用崩）
if (typeof global.navigator === 'undefined') {
  global.navigator = {userAgent:'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0', language:'zh-CN'};
}
const out = infSign({appid:1014, encode_album_audio_id:'7vsln8f2', platid:4}, null, {useH5:true, postType:'json', callback:(o)=>{ console.log(JSON.stringify(o)); }});

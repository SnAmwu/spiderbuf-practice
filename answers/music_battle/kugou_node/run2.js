
if (typeof global.navigator === 'undefined') {
  global.navigator = {userAgent:'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0', language:'zh-CN'};
}
const infSign = require('./infSign.min.js');
infSign({appid:1014, encode_album_audio_id:'7vsln8f2', platid:4, dfid:'08zpDy3R2Rpi4V1djj1lCFQy', mid:'6913b702cee900080bc8ee7fc9b26d2d', uuid:'6913b702cee900080bc8ee7fc9b26d2d'}, null, {useH5:true, postType:'json', callback:(o)=>{ console.log(JSON.stringify(o)); }});

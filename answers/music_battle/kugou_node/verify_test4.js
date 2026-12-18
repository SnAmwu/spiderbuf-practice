
const fs = require('fs');
global.navigator = {userAgent:'Mozilla/5.0 (Windows NT 10.0; Win64; x64)', match: () => false};
global.window = global;
global.module = {exports:{}};
eval(fs.readFileSync('gif_iface.js', 'utf-8'));
const fn = window.getInterFacePublic || module.exports;
console.log('fn type:', typeof fn);
const get = {appid:1014, srcappid:'2919', clientver:'20000', clienttime:1797480000000, mid:'x', uuid:'x', dfid:'-'};
const post = {eventid:'gz_tx_event_test', userid:'0', platid:4, rtype:1};
const target = typeof fn === 'function' ? fn : fn.getInterFacePublic;
target(get, post, {useH5:true, postType:'json', callback:(out)=>{
  console.log(JSON.stringify(out));
}});

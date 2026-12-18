
const fs = require('fs');
const code = fs.readFileSync('kugou_verify.js', 'utf-8');
global.navigator = {userAgent:'Mozilla/5.0 (Windows NT 10.0; Win64; x64)', match: () => false};
global.window = global;
global.document = {createElement: () => ({style:{}, setAttribute(){}, appendChild(){}}), body:{appendChild(){}}, getElementsByTagName: () => []};
try {
  eval(code);
  const fn = window.getInterFacePublic;
  if (!fn) { console.log('NO FN'); process.exit(1); }
  const get = {appid:1014, srcappid:'2919', clientver:'20000', clienttime:1797480000000, mid:'x', uuid:'x', dfid:'-'};
  const post = {eventid:'gz_tx_event_test', userid:'0', platid:4, rtype:1};
  fn(JSON.parse(JSON.stringify(get)), post, {useH5:true, postType:'json', callback:(out)=>{
    console.log(JSON.stringify(out));
  }});
} catch(e) { console.log('ERR', e.message); }

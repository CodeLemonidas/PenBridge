const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const {webcrypto} = require('node:crypto');

(async () => {
  const elements = Object.fromEntries(['pairing','code','pad','dot','status','toggle','pressure'].map(k => [k,{style:{}}]));
  elements.pad.getBoundingClientRect = () => ({left:10,top:15,width:200,height:100});
  elements.pad.setPointerCapture = () => {};
  const touchHandlers = {};
  elements.pad.addEventListener = (name, handler) => { touchHandlers[name] = handler; };
  const requests = [];
  const disconnected = [];
  const page = readFileSync(join(__dirname, '../src/pad.html'), 'utf8');
  const js = page.match(/<script>([\s\S]+)<\/script>/)[1];
  vm.runInNewContext(js, {
    document:{getElementById:k=>elements[k],addEventListener(){}},
    window:{addEventListener(){}},crypto:webcrypto,
    AbortController,setTimeout,clearTimeout,setInterval(){},
    fetch: async (url,opt) => {
      if (url === '/pair') {
        assert.equal(opt.headers['X-Pencil-Key'],'012345');
        return {ok:true,text:async ()=>'test-key'};
      }
      if (url === '/disconnect') {
        disconnected.push(opt);
        return {ok:true};
      }
      assert.equal(url,'/ink');
      assert.equal(opt.headers['X-Pencil-Key'],'test-key');
      requests.push(...JSON.parse(opt.body));
      return {ok:true};
    }
  });
  const settle = () => new Promise(resolve => setImmediate(resolve));
  elements.code.value = '123';
  await elements.toggle.onclick();
  assert.match(elements.status.textContent,/6 cyfr/);
  elements.code.value = '012345';
  elements.code.blur = () => {};
  await elements.toggle.onclick(); await settle();
  assert.equal(elements.code.value,'');
  assert.equal(elements.pairing.hidden,true);
  const ev = {pointerType:'pen',pointerId:1,clientX:110,clientY:65,pressure:.15,preventDefault(){}};
  elements.pad.onpointerdown({...ev,pointerType:'touch'});
  elements.pad.onpointerdown(ev); await settle();
  elements.pad.onpointermove({...ev,pressure:.82}); await settle();
  elements.pad.onpointerup({...ev,pressure:0}); await settle();
  assert.deepEqual(requests,[['ping'],['down',.5,.5,.15,0,0],['move',.5,.5,.82,0,0],['up',.5,.5,0,0,0]]);
  assert.match(elements.pressure.textContent,/0\.15–0\.82/);
  const sendTouch = (type, points) => touchHandlers[type]({
    type, targetTouches:points.map(([clientX, clientY]) => ({clientX, clientY, touchType:'direct'})),
    cancelable:true, preventDefault(){}
  });
  sendTouch('touchstart', [[20, 20], [120, 20]]);
  sendTouch('touchmove', [[20, 55], [120, 55]]);
  await settle();
  assert.deepEqual(requests.at(-1), ['scroll', 1, .3, .4]);
  touchHandlers.touchcancel();
  sendTouch('touchstart', [[20, 20], [120, 20]]);
  sendTouch('touchmove', [[20, 20], [150, 20]]);
  await settle();
  assert.deepEqual(requests.at(-1), ['zoom', 1, .375, .05]);
  sendTouch('touchmove', [[20, 20], [100, 20]]);
  await settle();
  assert.deepEqual(requests.at(-1), ['zoom', -1, .25, .05]);
  elements.pad.onpointerdown(ev); await settle();
  await elements.toggle.onclick(); await settle();
  assert.equal(disconnected.length, 1);
  assert.equal(disconnected[0].headers['X-Pencil-Key'], 'test-key');
  assert.equal(disconnected[0].keepalive, true);
  console.log('OK: pen only, absolute coordinates, pressure, authenticated disconnect');
})().catch(err => {console.error(err); process.exitCode = 1;});

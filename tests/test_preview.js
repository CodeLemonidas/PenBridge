const {readFileSync} = require('node:fs'), vm = require('node:vm');
const assert = require('node:assert/strict');
const {webcrypto} = require('node:crypto');
(async () => {
  const elements = Object.fromEntries(['landing','toolbar','drawing-footer','hint','leave','menu','rotate','undo','stage','fullscreen','pairing','code','pad','dot','status','toggle','pressure','view','screen','previewState'].map(k => [k,{style:{},hidden:true}]));
  Object.assign(elements.pad, {getBoundingClientRect:()=>({left:20,top:15,width:200,height:100}),setPointerCapture(){},addEventListener(){}});
  Object.assign(elements.stage, {clientWidth:300,clientHeight:250});
  Object.assign(elements.pad, {offsetWidth:200,offsetHeight:100});
  elements.rotate.setPointerCapture = () => {};
  const rotationClasses = new Set();
  elements.rotate.classList = {
    add(name){rotationClasses.add(name);},
    remove(name){rotationClasses.delete(name);}
  };
  const disconnected = [];
  let drawn = 0, revoked = 0; const frames = [], requests = [];
  elements.screen.getContext = () => ({drawImage(){drawn++}});
  const page = readFileSync(__dirname + '/../src/pad.html','utf8').replace('__PREVIEW__','true');
  const listeners = {};
  const root = {classList:{add(){},remove(){}}, requestFullscreen() {
    doc.fullscreenElement = root;
    listeners.fullscreenchange();
  }};
  const doc = {
    getElementById:k=>elements[k],
    addEventListener(name, callback){listeners[name] = callback;},
    documentElement:root,
    exitFullscreen(){
      doc.fullscreenElement = null;
      listeners.fullscreenchange();
    }
  };
  vm.runInNewContext(page.match(/<script>([\s\S]+)<\/script>/)[1], {
    document:doc,
    window:{addEventListener(){}},crypto:webcrypto,
    AbortController,setTimeout,clearTimeout,setInterval(){},
    URL:{createObjectURL:()=>'blob:mock',revokeObjectURL(){revoked++}},
    Image:class {constructor(){this.naturalWidth=1280;this.naturalHeight=720} set src(v){queueMicrotask(this.onload)}},
    fetch: (url,opt) => {
      if (url === '/pair') {
        assert.equal(opt.headers['X-Pencil-Key'],'012345');
        return {ok:true,text:async ()=>'test-key'};
      }
      assert.equal(opt.headers['X-Pencil-Key'],'test-key');
      if (url === '/disconnect') {
        disconnected.push(opt);
        return Promise.resolve({ok:true});
      }
      if (url==='/frame') return new Promise(resolve=>frames.push(resolve));
      requests.push(...JSON.parse(opt.body)); return Promise.resolve({ok:true});
    }
  });
  let pageZoomPrevented = false;
  const pageTouch = {
    touches:[{}, {}], cancelable:true,
    preventDefault(){pageZoomPrevented = true;}
  };
  listeners.touchmove(pageTouch);
  assert.equal(pageZoomPrevented, true);
  pageZoomPrevented = false;
  listeners.touchstart({...pageTouch, touches:[{}]});
  assert.equal(pageZoomPrevented, false);
  assert.equal(elements.fullscreen.hidden, false);
  await elements.fullscreen.onclick();
  assert.equal(doc.fullscreenElement, root);
  assert.equal(elements.fullscreen.textContent, 'Zakończ pełny ekran');
  await elements.fullscreen.onclick();
  assert.equal(doc.fullscreenElement, null);
  root.requestFullscreen = undefined;
  await elements.fullscreen.onclick();
  assert.match(elements.status.textContent, /Dodaj do ekranu/);
  const settle = () => new Promise(resolve=>setImmediate(resolve));
  const pen = {pointerType:'pen',pointerId:1,clientX:120,clientY:65,pressure:.42,preventDefault(){}};
  elements.code.value = '123';
  await elements.toggle.onclick();
  assert.match(elements.status.textContent,/6 cyfr/);
  elements.code.value = '012345';
  elements.code.selectionStart = 6;
  elements.code.oninput();
  assert.equal(elements.code.value, '012 345');
  elements.code.blur = () => {};
  await elements.toggle.onclick(); await settle();
  assert.equal(elements.code.value,'');
  assert.equal(elements.pairing.hidden,true);
  assert.equal(elements.landing.hidden,true);
  assert.equal(elements.stage.hidden,false);
  assert.equal(elements["drawing-footer"].hidden,false);
  assert.equal(frames.length, 0);
  assert.equal(elements.view.hidden, false);
  elements.view.onclick(); await settle();
  assert.equal(elements.view.textContent,"BACK");
  elements.pad.onpointerdown(pen);
  assert.deepEqual(requests,[['ping']]);
  frames.shift()({ok:true,blob:async()=>({})}); await settle();
  assert.equal(drawn,1);
  assert.equal(revoked,1);
  assert.equal(elements.screen.hidden,false);
  elements.undo.onclick(); await settle();
  assert.equal(elements.rotate.hidden, false);
  elements.rotate.onpointerdown({pointerId:2,clientX:120,clientY:15});
  assert.equal(rotationClasses.has("is-pressed"),true);
  elements.rotate.onpointermove({pointerId:2,clientX:170,clientY:65});
  elements.rotate.onpointerup({pointerId:2});
  assert.equal(rotationClasses.has("is-pressed"),false);
  elements.pad.getBoundingClientRect = () => ({left:70,top:-35,width:100,height:200});
  elements.pad.onpointerdown({...pen,clientX:145,clientY:115}); await settle();
  elements.pad.onpointerup({...pen,clientX:145,clientY:115}); await settle();
  const tap = timeStamp => {
    const event = {pointerId:2,clientX:170,clientY:65,timeStamp};
    elements.rotate.onpointerdown(event);
    elements.rotate.onpointerup(event);
  };
  tap(1000);
  assert.match(elements.pad.style.transform, /1\.570/);
  tap(1200);
  assert.match(elements.pad.style.transform, /rotate\(0rad\)/);
  elements.pad.onpointerdown({...pen, clientX:145, clientY:115}); await settle();
  elements.leave.onclick(); await settle();
  assert.equal(disconnected.length, 1);
  assert.equal(disconnected[0].headers['X-Pencil-Key'], 'test-key');
  assert.equal(disconnected[0].keepalive, true);
  assert.equal(elements.landing.hidden,false);
  assert.equal(elements.stage.hidden,true);
  assert.deepEqual(requests,[['ping'],['undo'],['down',.75,.25,.42,0,0],['up',.75,.25,.42,0,0],['down',.75,.75,.42,0,0]]);
  assert.equal(elements.screen.hidden,true);
  console.log('OK: image and pen share a plane; no blind start; disconnect cancels stroke and clears image');
})().catch(err=>{console.error(err);process.exitCode=1});

#!/usr/bin/env python3
"""Compare the original and optimized single-file builds in Chromium.

Usage: python tools/perf-smoke.py /path/to/original/index.html index.html
Optional: --chromium /usr/bin/chromium
Requires Python 3 and playwright (pip install playwright; playwright install chromium).
An iPad viewport/UA is simulated, not the iPad GPU or Safari engine. Storage is
mocked and external network assets are blocked; no user save data is accessed.
"""
import argparse
import json
import statistics
from pathlib import Path
from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('original', type=Path)
parser.add_argument('optimized', type=Path)
parser.add_argument('--chromium', default=None)
args = parser.parse_args()
UA = ('Mozilla/5.0 (iPad; CPU OS 12_5_7 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/12.1.2 Mobile/15E148 Safari/604.1')
SETUP = '''() => {
  let seed=12345;
  Math.random=()=>((seed=(Math.imul(1664525,seed)+1013904223)>>>0)/4294967296);
  state.settings.sound=false; state.settings.sessionSize=5;
  startOpenWorldAdventure(getAllUniqueWords().slice(0,20)); stopAdventureLoop();
  return {words:getAllUniqueWords().length, monsters:advSession.monsters.length,
    trees:advSession.map.trees.length, crates:advSession.map.crates.length};
}'''
BENCH = '''() => {
  const cv=document.getElementById('adventureCanvas'), ctx=cv.getContext('2d');
  const methods=['drawImage','fillRect','strokeRect','beginPath','arc','ellipse',
    'fillText','strokeText','createLinearGradient','createRadialGradient',
    'roundRect','stroke','fill','save','restore','translate','rotate','setLineDash','clearRect'];
  const counts={}, orig={};
  for(let i=0;i<10;i++) renderOpenWorldCanvas();
  for(const m of methods){orig[m]=ctx[m];counts[m]=0;ctx[m]=function(){
    counts[m]++;return orig[m].apply(this,arguments)}}
  renderOpenWorldCanvas();
  for(const m of methods) ctx[m]=orig[m];
  const samples=[];
  for(let r=0;r<5;r++){
    const t=performance.now();
    for(let i=0;i<60;i++)renderOpenWorldCanvas();
    ctx.getImageData(0,0,1,1);
    samples.push((performance.now()-t)/60);
  }
  return {counts,total:Object.values(counts).reduce((a,b)=>a+b,0),
    ms:samples,canvas:[cv.width,cv.height]};
}'''

with sync_playwright() as p:
    options = {'args':['--disable-dev-shm-usage']}
    if args.chromium:
        options['executable_path'] = args.chromium
    browser = p.chromium.launch(**options)
    results = {'browser':browser.version, 'viewport':[1024,768], 'seed':12345}
    for name,path in [('original',args.original),('optimized',args.optimized)]:
        context=browser.new_context(viewport={'width':1024,'height':768},
                                    device_scale_factor=2,user_agent=UA,has_touch=True)
        context.route('https://**/*', lambda route:route.abort())
        page=context.new_page()
        errors=[]
        page.on('pageerror', lambda e:errors.append(str(e)))
        page.evaluate('''() => {const data={}; Object.defineProperty(window,'localStorage',{value:{
          getItem:k=>Object.prototype.hasOwnProperty.call(data,k)?data[k]:null,
          setItem:(k,v)=>{data[k]=String(v)},removeItem:k=>delete data[k]}})}''')
        page.set_content(path.read_text(encoding='utf-8'),wait_until='domcontentloaded')
        page.wait_for_timeout(200)
        scene=page.evaluate(SETUP)
        page.wait_for_timeout(100)
        bench=page.evaluate(BENCH)
        bench['median_ms']=statistics.median(bench['ms'])
        results[name]={'scene':scene,'bench':bench}
        if name=='optimized':
            assert scene == results['original']['scene'], 'Different scene'
            assert bench['total'] < results['original']['bench']['total'] * 0.5
            assert bench['canvas'][0] < results['original']['bench']['canvas'][0]
            # Test a correct hit and a wrong hit, without relying on random positions.
            hits=page.evaluate('''() => {
              const h=advSession.hero, wd=getCurrentQuestWordObj();
              const target=advSession.monsters[0];
              target.x=h.x+30;target.y=h.y;target.letter=wd.en[advSession.letterIdx].toUpperCase();
              target.lowerLetter=target.letter.toLowerCase();advSession.monsters=[target];h.facingAngle=0;
              const index=advSession.letterIdx;triggerAdventureSwordAttack();
              const correct=advSession.letterIdx>index&&!advSession.monsters.some(m=>m.id===target.id);
              const wrong=advSession.monsters[0];wrong.x=h.x+30;wrong.y=h.y;
              wrong.letter=wd.en[advSession.letterIdx].toUpperCase()==='Z'?'A':'Z';
              wrong.lowerLetter=wrong.letter.toLowerCase();advSession.monsters=[wrong];
              h.swingTimer=0;h.invuln=0;h.facingAngle=0;const hp=h.hp;triggerAdventureSwordAttack();
              return {correct,wrong:h.hp===hp-1&&advSession.hadMistakeOnWord};
            }''')
            assert hits['correct'] and hits['wrong'], hits
            # Reset to the same initial scene for movement and capture checks.
            page.evaluate(SETUP)
            page.evaluate('''() => {resetAdventureFrameTiming();advRafId=requestAnimationFrame(adventureGameLoop);
              advKeysDown.add('KeyD')}''')
            page.wait_for_timeout(850)
            moved=page.evaluate('''() => {advKeysDown.clear();return advSession.hero.x}''')
            assert moved > 850, moved
            page.wait_for_timeout(1500)
            status=page.locator('#advPerfStatus').inner_text()
            assert 'FPS' in status, status
            touch=page.evaluate('''() => {
              const zone=document.getElementById('advJoystickZone'),r=zone.getBoundingClientRect();
              const fire=(type,x,y)=>zone.dispatchEvent(new PointerEvent(type,{pointerId:7,
                pointerType:'touch',bubbles:true,cancelable:true,clientX:x,clientY:y}));
              fire('pointerdown',r.left+r.width/2,r.top+r.height/2);
              fire('pointermove',r.left+r.width/2+40,r.top+r.height/2);
              const active=advSession.joyVec.x>0.8;fire('pointerup',r.left,r.top);
              return active&&advSession.joyVec.x===0&&advJoystickPointerId===null;
            }''')
            assert touch, 'Touch joystick did not reset'
            page.evaluate('''() => {window.renderCount=0;const old=renderOpenWorldCanvas;
              renderOpenWorldCanvas=function(){renderCount++;return old()};
              openPokeballCaptureEncounter(getCurrentQuestWordObj());}''')
            page.wait_for_timeout(650)
            frozen=page.evaluate('''() => ({count:renderCount,ring:advSession.ringScale,frozen:advFrozen})''')
            assert frozen['count']<=1 and frozen['frozen'] and frozen['ring']<1.05, frozen
            page.evaluate('''() => {advSession.selectedBallId='free_wood_ball';throwSelectedPokeball()}''')
            page.wait_for_timeout(1800)
            outcome=page.evaluate('''() => ({done:advSession.captureDone,ringRaf:captureRingRafId,count:renderCount})''')
            assert outcome['done'] and outcome['ringRaf'] is None and outcome['count']<=1, outcome
            page.evaluate('''() => advanceToNextAdventureQuest()''')
            page.wait_for_timeout(400)
            resumed=page.evaluate('''() => ({q:advSession.qIndex,renderCount:renderCount,inCapture:advSession.inCapture})''')
            assert resumed['q']==1 and resumed['renderCount']>1 and not resumed['inCapture'], resumed
            page.locator('#advPerfButton').click()
            page.wait_for_timeout(350)
            high=page.evaluate('''() => ({lite:advLite,scale:advScale,width:document.getElementById('adventureCanvas').width,logical:advCanvasWidth})''')
            assert not high['lite'] and high['scale']==1 and high['width']==high['logical'], high
            page.evaluate('''() => switchTab('dex')''')
            dex=page.evaluate('''() => {
              const pages=[];let total=0;
              do {const count=document.querySelectorAll('#dexCardGrid canvas').length;total+=count;
                pages.push(count);if(document.getElementById('dexNextPage').disabled)break;changeDexPage(1);
              }while(pages.length<100);
              return {pages,total,cache:monsterSpriteCache.size,
                terrainReleased:advTerrainCache===null,worldReleased:document.getElementById('adventureCanvas').width===1};
            }''')
            assert dex['total']==scene['words'] and max(dex['pages'])<=48 and dex['cache']<=128, dex
            assert dex['terrainReleased'] and dex['worldReleased'], dex
            page.evaluate('''() => setDexFilter('unseen')''')
            assert page.locator('#dexPageInfo').inner_text().startswith('1 / ')
            page.evaluate('''() => switchTab('home')''')
            assert page.locator('#dexCardGrid canvas').count()==0
            results['regression']={'hits':hits,'touch':touch,'movement_x':moved,'displayed_fps':status,
                                   'capture':frozen,'outcome':outcome,'resume':resumed,'high_mode':high,'dex':dex}
        assert not errors, errors
        results[name]['page_errors']=errors
        context.close()
    browser.close()
print(json.dumps(results,ensure_ascii=False,indent=2))

#!/usr/bin/env python3
"""Infinite chunk-streaming regression, plus illustrative Canvas workload comparison.
Run: python tools/chunk-streaming-smoke.py index.html --baseline previous/index.html
Requires playwright and Chromium. No real iPad GPU / Safari engine is emulated.
"""
import argparse, json, statistics
from pathlib import Path
from playwright.sync_api import sync_playwright

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('html',type=Path)
parser.add_argument('--baseline',type=Path)
parser.add_argument('--chromium',default=None)
args=parser.parse_args()
UA='Mozilla/5.0 (iPad; CPU OS 12_5_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/12.1.2 Mobile/15E148 Safari/604.1'
INIT='''() => { const data={}; Object.defineProperty(window,'localStorage',{value:{getItem:k=>Object.prototype.hasOwnProperty.call(data,k)?data[k]:null,setItem:(k,v)=>{data[k]=String(v)},removeItem:k=>delete data[k]}}); }'''
SETUP='''() => { let seed=12345;Math.random=()=>((seed=(Math.imul(1664525,seed)+1013904223)>>>0)/4294967296);state.settings.sound=false;state.settings.sessionSize=5;startOpenWorldAdventure(getAllUniqueWords().slice(0,20));stopAdventureLoop();return {monsters:advSession.monsters.length,obstacles:advSession.map.trees.length,canvas:[document.getElementById('adventureCanvas').width,document.getElementById('adventureCanvas').height]}; }'''
MAPS='''() => {
  function check(cond,msg){if(!cond)throw new Error(msg)}
  let seed=42069; Math.random=()=>((seed=(Math.imul(1664525,seed)+1013904223)>>>0)/4294967296);
  const signatures=new Set(),biomes=new Set();let rocks=0,bridges=0,checks=0,seams=0;
  for(let i=0;i<50;i++){
    const map=generateOpenWorldMap();
    for(let cy=-3;cy<=3;cy++)for(let cx=-3;cx<=3;cx++){
      const c=buildAdventureChunk(map,cx,cy),copy=buildAdventureChunk(map,cx,cy);
      check(JSON.stringify(c)===JSON.stringify(copy),'non deterministic');map.chunks.set(c.key,c);biomes.add(c.biome);signatures.add(JSON.stringify(c.trees));
      check(c.trees.length<=5&&c.crates.length<=2,'chunk cap');
      for(const [j,t] of c.trees.entries()){
        check(!isWalkablePoint(t.x,t.y,map),'solid obstacle');if(t.kind==='rock')rocks++;
        for(let k=j+1;k<c.trees.length;k++)check(advDistSq(t.x,t.y,c.trees[k].x,c.trees[k].y)>=10000,'obstacle spacing');
      }
      for(const cr of c.crates)check(isWalkablePoint(cr.x,cr.y,map),'crate blocked');
      if(c.riverY!==null){
        check(c.riverY===adventureChunkGeometry(map,cx+1,cy).riverY,'river seam mismatch');seams++;
        for(let y=c.riverY-60;y<=c.riverY+c.riverH+60;y+=4){check(isWalkablePoint(c.bridgeX,y,map),'bridge blocked');bridges++}
        check(!isWalkablePoint(c.x+12,c.riverY+40,map),'water passable');
      }
      for(let j=0;j<10;j++){
        const x=c.x+Math.random()*640,y=c.y+Math.random()*640;
        const brute=!adventureWaterBlocked(c,x,y)&&!c.trees.some(t=>advDistSq(x,y,t.x,t.y)<(t.r+14)**2);
        check(isWalkablePoint(x,y,map)===brute,'collision mismatch');checks++;
      }
    }
    check(isWalkablePoint(800,840,map),'camp blocked');
  }
  return {seeds:50,chunks:2450,distinct_layouts:signatures.size,biomes:[...biomes],rocks,bridge_points:bridges,river_seams:seams,collision_points:checks};
}'''
SIM='''() => {
  function check(cond,msg){if(!cond)throw new Error(msg)}
  const map=advSession.map,hero=advSession.hero;
  let maxChunks=0,maxTextures=0,maxMonsters=0,maxTrees=0,maxCrates=0,collisionChecks=0,localTargetChecks=0,obstacleChanges=0,monsterChanges=0;
  const oldO=refreshAdventureObstacle,oldM=refreshAdventureMonsters;
  refreshAdventureObstacle=function(){
    const before=map.trees.slice(),result=oldO();
    if(result){for(const t of before)if(!map.trees.includes(t))check(adventureOutsideView(t.x,t.y),'visible obstacle removed');
    for(const t of map.trees)if(!before.includes(t)){obstacleChanges++;check(adventureOutsideView(t.x,t.y),'visible obstacle spawned');check(!isWalkablePoint(t.x,t.y,map),'obstacle not solid');for(const m of advSession.monsters)check(advDistSq(t.x,t.y,m.x,m.y)>=4225,'obstacle on monster')}}return result;
  };
  refreshAdventureMonsters=function(){const before=advSession.monsters.slice(),result=oldM();const expected=getCurrentQuestWordObj().en[advSession.letterIdx].toUpperCase();for(const m of advSession.monsters)if(!before.includes(m)){monsterChanges++;check(isWalkablePoint(m.x,m.y,map),'spawn blocked');check(m.letter===expected||adventureOutsideView(m.x,m.y),'visible nonquest refresh');}return result;};
  function record(){
    check(isWalkablePoint(hero.x,hero.y,map),'hero blocked');maxChunks=Math.max(maxChunks,map.chunks.size);maxTrees=Math.max(maxTrees,map.trees.length);maxCrates=Math.max(maxCrates,map.crates.length);maxMonsters=Math.max(maxMonsters,advSession.monsters.length);
    check(maxChunks<=25&&maxMonsters<=21&&map.trees.length<=map.chunks.size*5&&map.crates.length<=map.chunks.size*2,'active cap');
    renderOpenWorldCanvas();maxTextures=Math.max(maxTextures,advTerrainCache.entries.size);check(maxTextures<=10,'texture cap');
    for(const m of advSession.monsters){check(isWalkablePoint(m.x,m.y,map),'monster blocked');collisionChecks++}
    const wd=getCurrentQuestWordObj(),expected=wd.en[advSession.letterIdx].toUpperCase();ensureAdventureQuestMonster();
    check(advSession.monsters.some(m=>m.letter===expected&&advDistSq(m.x,m.y,hero.x,hero.y)<=420*420&&adventureSameBank(m.x,m.y,hero,map)),'no local target');localTargetChecks++;
  }
  try{
    hero.x=800;hero.y=640;updateAdventureChunks();spawnMonstersForCurrentQuest();let minX=hero.x;
    for(let i=0;i<180*30;i++){
      advSession.joyVec.x=i<90*30?-1:1;advSession.joyVec.y=0;updateOpenWorldPhysics(1/30);minX=Math.min(minX,hero.x);if(i%30===0)record();
    }
    check(minX<-19000&&hero.x>700,'movement stalled or old boundary');const endX=hero.x;
    for(let i=0;i<300;i++){const sx=i%2===0?1:-1,sy=i%4<2?1:-1;hero.x=sx*(10+i)*640;hero.y=sy*(5+i)*640;updateAdventureChunks();ensureAdventureQuestMonster();record();}
    hero.x=800;hero.y=840;updateAdventureChunks();spawnMonstersForCurrentQuest();
    const cr=map.crates[0],slot=cr.slot,cx=cr.cx,cy=cr.cy;hero.x=cr.x;hero.y=cr.y;updateAdventureChunks();advSession.monsters=[];hero.swingTimer=0;triggerAdventureSwordAttack();
    check(adventureOpenedChest(map,cx,cy,slot,false),'chest not marked');hero.x=640000;hero.y=-640000;updateAdventureChunks();check(!map.chunks.has(advChunkKey(cx,cy)),'old chunk retained');record();
    hero.x=cr.x;hero.y=cr.y;updateAdventureChunks();check(!map.chunks.get(advChunkKey(cx,cy)).crates.some(c=>c.slot===slot),'opened chest respawned');record();
    const before=JSON.stringify([map.trees,advSession.monsters,advSession.obstacleRefreshTimer,advSession.monsterRefreshTimer]);advSession.inCapture=true;updateAdventurePopulation(100);advSession.inCapture=false;check(before===JSON.stringify([map.trees,advSession.monsters,advSession.obstacleRefreshTimer,advSession.monsterRefreshTimer]),'refresh during capture');
    check(obstacleChanges>0&&monsterChanges>0,'no dynamic refresh');
    return {simulated_seconds:180,westmost_x:minX,end_x_after_walk:endX,stream_sweep_locations:300,total_generated:map.generated,total_evicted:map.evicted,max_chunks:maxChunks,max_textures:maxTextures,max_monsters:maxMonsters,max_obstacles:maxTrees,max_crates:maxCrates,monster_collision_checks:collisionChecks,local_quest_checks:localTargetChecks,obstacles_refreshed:obstacleChanges,monsters_refreshed:monsterChanges,chest_revisit_no_respawn:true,ledger_bytes:map.openedChests.byteLength,capture_refresh_paused:true,texture_builds:advTerrainCache.builds};
  }finally{refreshAdventureObstacle=oldO;refreshAdventureMonsters=oldM;}
}'''
EXTRA='''() => {
  function check(cond,msg){if(!cond)throw new Error(msg)}
  const map=advSession.map,hero=advSession.hero;
  // Cross a real bridge with normal physics in a negative-coordinate river row.
  const cy=map.riverPhase-3,cx=-4,ch=adventureChunkGeometry(map,cx,cy);
  hero.x=ch.bridgeX;hero.y=ch.riverY-64;updateAdventureChunks();spawnMonstersForCurrentQuest();
  advSession.joyVec.x=0;advSession.joyVec.y=1;
  for(let i=0;i<60;i++)updateOpenWorldPhysics(1/30);
  check(hero.y>ch.riverY+ch.riverH+60,'physical bridge traversal failed');
  const crossedY=hero.y;
  // At the river away from the bridge, actual physics cannot cross the water.
  hero.x=ch.x+15;hero.y=ch.riverY-15;updateAdventureChunks();
  for(let i=0;i<30;i++)updateOpenWorldPhysics(1/30);
  check(hero.y<=ch.riverY-12,'hero crossed water off bridge');
  advSession.joyVec.y=0;
  // Cache must stop building when stationary, and explicitly dispose backing stores.
  for(let i=0;i<30;i++)renderOpenWorldCanvas();let old=advTerrainCache,builds=old.builds;
  const oldEntries=[...old.entries.values()];for(let i=0;i<60;i++)renderOpenWorldCanvas();check(old.builds===builds,'stationary terrain thrash');
  toggleAdventurePerformance();for(let i=0;i<15;i++)renderOpenWorldCanvas();check(oldEntries.every(e=>e.canvas.width===1&&e.canvas.height===1),'quality switch leaked canvases');
  let maxHigh=0;for(let i=0;i<40;i++){hero.x=(i-20)*640+260;hero.y=(i%2?1:-1)*640*3;updateAdventureChunks();renderOpenWorldCanvas();maxHigh=Math.max(maxHigh,advTerrainCache.entries.size);}
  check(maxHigh<=12,'high mode texture cap');toggleAdventurePerformance();
  hero.x=-64000;hero.y=-64000;updateAdventureChunks();handleHeroFaintedOnMap(getCurrentQuestWordObj());check(hero.x===800&&hero.y===840&&isWalkablePoint(hero.x,hero.y,map),'faint return to camp failed');
  return {bridge_crossed_y:crossedY,water_blocked:true,stationary_texture_reuse:true,quality_releases_old_textures:true,max_high_textures:maxHigh,remote_faint_returns_camp:true};
}'''
QUEST='''() => {
  function check(cond,msg){if(!cond)throw new Error(msg)}
  // Exercise an unusually long custom word: every next target must exist even
  // if not all letters fit in the initial monster budget.
  const wd=getCurrentQuestWordObj();wd.en='ABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHIJKLMNOPQRSTUVWXYZ';advSession.letterIdx=0;
  spawnMonstersForCurrentQuest();let hits=0,maxMonsters=0;
  for(let i=0;i<wd.en.length;i++){
    const expected=wd.en[i];const m=advSession.monsters.find(m=>m.letter===expected);check(m,'missing required letter '+expected+' at '+i);check(isWalkablePoint(m.x,m.y,advSession.map),'required letter blocked');
    advSession.monsters=advSession.monsters.filter(o=>o!==m);advSession.letterIdx++;
    if(advSession.letterIdx<wd.en.length)maintainWildLetterMonsters();hits++;
    maxMonsters=Math.max(maxMonsters,advSession.monsters.length);check(maxMonsters<=ADV_MONSTER_TARGET+1,'long word cap');
  }
  return {letters_completed:hits,max_monsters:maxMonsters};
}'''
HITS='''() => {
  const h=advSession.hero, wd=getCurrentQuestWordObj();const target=advSession.monsters[0];target.x=h.x+30;target.y=h.y;target.letter=wd.en[advSession.letterIdx].toUpperCase();target.lowerLetter=target.letter.toLowerCase();advSession.monsters=[target];h.facingAngle=0;
  const index=advSession.letterIdx;triggerAdventureSwordAttack();const correct=advSession.letterIdx>index&&!advSession.monsters.some(m=>m.id===target.id);
  const wrong=advSession.monsters[0];wrong.x=h.x+30;wrong.y=h.y;wrong.letter=wd.en[advSession.letterIdx].toUpperCase()==='Z'?'A':'Z';wrong.lowerLetter=wrong.letter.toLowerCase();advSession.monsters=[wrong];h.swingTimer=0;h.invuln=0;h.facingAngle=0;const hp=h.hp;triggerAdventureSwordAttack();return {correct,wrong:h.hp===hp-1&&advSession.hadMistakeOnWord,walkable:isWalkablePoint(h.x,h.y,advSession.map)};
}'''
BENCH='''() => {
  const cv=document.getElementById('adventureCanvas'),ctx=cv.getContext('2d');const methods=['drawImage','fillRect','strokeRect','beginPath','arc','ellipse','fillText','strokeText','createLinearGradient','createRadialGradient','roundRect','stroke','fill','save','restore','translate','rotate','setLineDash','clearRect'];const counts={},orig={};
  for(let i=0;i<8;i++)renderOpenWorldCanvas();for(const m of methods){orig[m]=ctx[m];counts[m]=0;ctx[m]=function(){counts[m]++;return orig[m].apply(this,arguments)}}renderOpenWorldCanvas();for(const m of methods)ctx[m]=orig[m];
  const samples=[];for(let r=0;r<5;r++){const t=performance.now();for(let i=0;i<60;i++)renderOpenWorldCanvas();ctx.getImageData(0,0,1,1);samples.push((performance.now()-t)/60)}
  return {canvas_calls:Object.values(counts).reduce((a,b)=>a+b,0),render_ms_samples:samples,drawImage:counts.drawImage,canvas:[cv.width,cv.height]};
}'''
with sync_playwright() as p:
    launch={'args':['--disable-dev-shm-usage','--no-sandbox']}
    if args.chromium: launch['executable_path']=args.chromium
    browser=p.chromium.launch(**launch)
    results={'browser':browser.version,'viewport':[1024,768],'emulated_ua':UA}
    for name,path in [('baseline',args.baseline),('infinite',args.html)]:
        if path is None: continue
        context=browser.new_context(viewport={'width':1024,'height':768},device_scale_factor=2,user_agent=UA,has_touch=True)
        context.route('https://**/*',lambda r:r.abort());page=context.new_page();errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)));page.evaluate(INIT)
        page.set_content(path.read_text(encoding='utf-8'),wait_until='domcontentloaded');page.wait_for_timeout(150)
        scene=page.evaluate(SETUP);bench=page.evaluate(BENCH);bench['median_render_ms']=statistics.median(bench['render_ms_samples'])
        results[name]={'scene':scene,'bench':bench}
        if name=='infinite':
            page.screenshot(path=str(Path(__file__).resolve().parent / 'chunk-preview.png'));results['maps']=page.evaluate(MAPS);page.evaluate(SETUP);results['simulation']=page.evaluate(SIM)
            page.evaluate(SETUP);results['extra']=page.evaluate(EXTRA);page.wait_for_timeout(950)
            page.evaluate(SETUP);results['hits']=page.evaluate(HITS);assert all(results['hits'].values()),results['hits']
            page.evaluate(SETUP)
            page.evaluate('''() => {resetAdventureFrameTiming();advRafId=requestAnimationFrame(adventureGameLoop);advKeysDown.add('KeyD')}''');page.wait_for_timeout(650)
            moved=page.evaluate('''() => {advKeysDown.clear();return advSession.hero.x}''');assert moved>850,moved
            touch=page.evaluate('''() => {const z=document.getElementById('advJoystickZone'),r=z.getBoundingClientRect();const fire=(type,x,y)=>z.dispatchEvent(new PointerEvent(type,{pointerId:7,pointerType:'touch',bubbles:true,cancelable:true,clientX:x,clientY:y}));fire('pointerdown',r.left+r.width/2,r.top+r.height/2);fire('pointermove',r.left+r.width/2+40,r.top+r.height/2);const active=advSession.joyVec.x>0.8;fire('pointerup',r.left,r.top);return active&&advSession.joyVec.x===0&&advJoystickPointerId===null;}''');assert touch
            page.wait_for_timeout(1600);status=page.locator('#advPerfStatus').inner_text();assert 'FPS' in status,status
            page.evaluate('''() => {window.renderCount=0;const old=renderOpenWorldCanvas;renderOpenWorldCanvas=function(){renderCount++;return old()};openPokeballCaptureEncounter(getCurrentQuestWordObj());}''');page.wait_for_timeout(650)
            frozen=page.evaluate('''() => ({count:renderCount,ring:advSession.ringScale,frozen:advFrozen})''');assert frozen['count']<=1 and frozen['frozen'] and frozen['ring']<1.05,frozen
            page.evaluate('''() => {advSession.selectedBallId='free_wood_ball';throwSelectedPokeball()}''');page.wait_for_timeout(1800)
            outcome=page.evaluate('''() => ({done:advSession.captureDone,ringRaf:captureRingRafId,count:renderCount})''');assert outcome['done'] and outcome['ringRaf'] is None and outcome['count']<=1,outcome
            page.evaluate('''() => advanceToNextAdventureQuest()''');page.wait_for_timeout(400)
            resumed=page.evaluate('''() => ({q:advSession.qIndex,renderCount:renderCount,inCapture:advSession.inCapture})''');assert resumed['q']==1 and resumed['renderCount']>1 and not resumed['inCapture'],resumed
            page.locator('#advPerfButton').click();page.wait_for_timeout(350)
            high=page.evaluate('''() => ({lite:advLite,scale:advScale,width:document.getElementById('adventureCanvas').width,logical:advCanvasWidth})''');assert not high['lite'] and high['scale']==1 and high['width']==high['logical'],high
            page.evaluate('''() => switchTab('dex')''');dex=page.evaluate('''() => {const pages=[];let total=0;do{const n=document.querySelectorAll('#dexCardGrid canvas').length;pages.push(n);total+=n;if(document.getElementById('dexNextPage').disabled)break;changeDexPage(1)}while(pages.length<100);return {pages,total,cache:monsterSpriteCache.size,terrainReleased:advTerrainCache===null,worldReleased:document.getElementById('adventureCanvas').width===1};}''');assert dex['total']==243 and max(dex['pages'])<=48 and dex['cache']<=128 and dex['terrainReleased'] and dex['worldReleased'],dex
            page.evaluate('''() => switchTab('home')''');assert page.locator('#dexCardGrid canvas').count()==0
            results['regression']={'movement_x':moved,'touch':touch,'status':status,'capture':frozen,'outcome':outcome,'resume':resumed,'high':high,'dex':dex}
            page.evaluate(SETUP);results['long_word']=page.evaluate(QUEST)
        assert not errors,errors
        results[name]['page_errors']=errors;context.close()
    browser.close()
print(json.dumps(results,ensure_ascii=False,indent=2))

// Local QA only. Use a disposable profile and place the player at the last shrine.
// The real game clock, collisions, drawing, audio and defeat handling run throughout.
const {chromium} = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const origin = process.argv[2] || "http://127.0.0.1:8000";
const seconds = Number(process.argv[3] || 120);
const out = process.env.SHROUD_QA_DIR;
const mixed = process.argv.includes("--mixed");
const width = Number(process.argv[4] || 852), height = Number(process.argv[5] || 393);
assert(["localhost","127.0.0.1"].includes(new URL(origin).hostname));
async function run() {
  const browser = await chromium.launch({channel:"chrome",headless:true});
  try {
    const page = await browser.newPage({viewport:{width,height},isMobile:true,hasTouch:true,
      ...(mixed ? {userAgent:"Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"} : {})});
    const errors=[];
    page.on("pageerror",error=>errors.push(error.message));
    const btn = label => page.getByRole("button",{name:label,exact:true});
    const shot = async name => {
      if(out) {
        fs.mkdirSync(out,{recursive:true});
        await page.screenshot({path:path.join(out,width+"-"+name+".png")});
      }
    };
    await page.goto(origin);
    const start=Date.now();
    await btn("Play Shroud").tap();
    await btn("Play locally").waitFor({timeout:90000});
    const bootMs=Date.now()-start;
    await btn("Play locally").tap();
    await btn("Settings").tap();
    await shot("settings");
    await btn("Accessibility").tap();
    await shot("access");
    await btn("Back").tap();
    await btn("Back").tap();
    await btn("Start journey").tap();
    await page.waitForFunction(()=>document.body.classList.contains("compact-room"));
    await shot("first");
    await page.evaluate(mixed=>{
      python.runPython(`
import client,pygame,json
from shroud.enemy import EnemyState
g=client.game
g.menu.difficulty="demanding"
g.load("final_02",length=1,visit=(6,3),biome_override="grounds")
w=g.world
crowded=False
def arena():
    global crowded
    crowded = bool(${mixed ? "True" : "False"} and stats["deaths"]%2)
    if crowded:
        from shroud.level_validation import reachable, path_to
        e=next(e for e in w.enemies if e.alive and e.shooting and e is not w.warden)
        waypoints=path_to(reachable(w.room,w.player.position),e.position)
        if len(waypoints)>=2:
            w.player.position=pygame.Vector2(waypoints[-2])
        g.camera.follow(w.player.position,0,True)
        g.menu_open=g.paused=False
        stats["patrols"]+=1
        return
    for e in w.enemies[:-1]:
        e.health=0
        e.state=EnemyState.DEAD
    w.room.refresh_gates(w.enemies)
    w.warden.health=w.warden.max_health//2
    w.player.position=w.warden.position+pygame.Vector2(0,165)
    g.camera.follow(w.player.position,0,True)
    g.menu_open=g.paused=False
stats=dict(frames=0,deaths=0,attacks=0,patrols=0)
arena()
source=client.frames
def sample():
    for result in source:
        stats["frames"]+=1
        if crowded and stats["frames"]%90==0:
            key=pygame.K_k if stats["frames"]%180 else pygame.K_j
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN,key=key))
            pygame.event.post(pygame.event.Event(pygame.KEYUP,key=key))
        if not w.player.alive:
            stats["deaths"]+=1
            stats["attacks"]+=w.warden.beat
            w.retry_checkpoint()
            arena()
        yield result
client.frames=sample()
`);
      window.times=[];
      // Measure actual canvas presents through SDL's Python frame generator.
      python.runPython(`
from js import window,performance
source2=client.frames
def timed():
    for result in source2:
        window.times.push(performance.now())
        yield result
client.frames=timed()
`);
    },mixed);
    await page.waitForFunction(()=>python.runPython("w.warden.beat>0"));
    await shot("warden");
    const memory=()=>page.evaluate(()=>({
      jsHeapMiB:Math.round(performance.memory.usedJSHeapSize/1048576),
      wasmMiB:Math.round(python._module.HEAPU8.buffer.byteLength/1048576)
    }));
    const samples=[await memory()];
    await page.evaluate(()=>{window.times.length=0;});
    const end=Date.now()+seconds*1000;
    while(Date.now()<end) {
      await page.waitForTimeout(Math.max(1,Math.min(15000,end-Date.now())));
      samples.push(await memory());
    }
    const {times,stats}=await page.evaluate(()=>({times:window.times,
       stats:JSON.parse(python.runPython("json.dumps(stats)"))}));
    const gaps=times.slice(1).map((t,i)=>t-times[i]).sort((a,b)=>a-b);
    const ms=times.at(-1)-times[0],p=q=>+gaps[Math.floor(gaps.length*q)].toFixed(2);
    console.log(JSON.stringify({width,height,mixed,bootMs,ms,frames:times.length,fps:+(gaps.length*1000/ms).toFixed(1),
      median:p(.5),p95:p(.95),p99:p(.99),over50:gaps.filter(x=>x>50).length,samples,stats,errors}));
    assert.deepEqual(errors,[]);
    if(mixed) assert(stats.patrols>0);
    assert(ms>seconds*950);
    assert(stats.deaths>0 || seconds<15);
    await page.evaluate(()=>window.shroudSuspend());
    await btn("Resume").waitFor();
    await shot("pause");
    await btn("Resume").tap();
    await page.waitForFunction(()=>!client.game.menu_open);
  } finally {await browser.close();}
}
run().catch(err=>{console.error(err);process.exitCode=1;});

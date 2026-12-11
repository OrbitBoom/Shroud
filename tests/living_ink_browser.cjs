// Use throwaway browser storage. The tests only contact the supplied local game server.
const {chromium} = require("playwright");
const assert=require("node:assert/strict"), fs=require("node:fs"), path=require("node:path");
const origin=process.argv[2]||"http://127.0.0.1:8000", out=process.env.SHROUD_QA_DIR;
const sizes=[[667,375],[852,393],[1194,834]];
async function verify(){
  const browser=await chromium.launch({channel:process.env.SHROUD_BROWSER_CHANNEL||"chrome",headless:true});
  try{
    for(const [width,height] of sizes){
      const ctx=await browser.newContext({viewport:{width,height},isMobile:true,hasTouch:true});
      const page=await ctx.newPage(), errors=[];
      page.on("pageerror",e=>errors.push(e.message));
      const btn=name=>page.getByRole("button",{name,exact:true});
      const shot=async name=>{if(out){await page.evaluate(async()=>{await document.fonts.ready;await Promise.all([...document.querySelectorAll("img")].filter(i=>i.getBoundingClientRect().width>0).map(i=>i.decode()));});fs.mkdirSync(out,{recursive:true});await page.screenshot({path:path.join(out,`${width}-${name}.png`)});}};
      await page.goto(origin);await btn("Play Shroud").click();
      const entry=page.getByRole("button",{name:/^(Play locally|Lantern trail)$/}).first();
      await entry.waitFor({timeout:90000});
      const intro=page.getByRole("button",{name:"Play locally",exact:true});
      if (await intro.count()) await intro.click();
      await btn("Lantern trail").waitFor({timeout:90000});
      await shot("home");await btn("Lantern trail").click();
      const atlas=page.locator("#atlas");
      assert(await atlas.evaluate(el=>el.scrollWidth>el.clientWidth));
      const cdp=await ctx.newCDPSession(page),v=await atlas.boundingBox();
      await cdp.send("Input.dispatchTouchEvent",{type:"touchStart",touchPoints:[{x:v.width*.79,y:v.height*.55}]});
      for(const t of [.65,.53,.4,.25])await cdp.send("Input.dispatchTouchEvent",{type:"touchMove",touchPoints:[{x:v.width*t,y:v.height*.55}]});
      await cdp.send("Input.dispatchTouchEvent",{type:"touchEnd",touchPoints:[]});
      await page.waitForFunction(()=>document.querySelector("#atlas").scrollLeft>30);
      await page.getByRole("button",{name:/^Chapter 6,/}).click();
      assert.equal(await btn("Start chapter").count(),0);
      await page.getByRole("button",{name:/^Chapter 1,/}).click();await btn("Stage 2").click();
      assert.match(await page.locator("#detail").innerText(),/Locked/);
      assert.equal(await btn("Start chapter").count(),0);
      await btn("Stage 1").click();
      await page.waitForFunction(()=>document.querySelector("#atlas").scrollLeft<10);
      await shot("atlas");
      await btn("Back").click();await btn("Relic caches").click();
      await page.waitForFunction(()=>[...document.querySelectorAll(".cache-card img")].length===3);
      const art=await page.locator(".cache-card img").first().evaluate(async el=>{
        await el.decode();const {width,height}=el.getBoundingClientRect();
        return [Math.round(width),Math.round(height),el.naturalWidth,el.naturalHeight];
      });
      console.log("Cache artwork CSS and source size",width,art);
      assert(art[0]>=40 && art[1]>=40 && art[2]>=100);
      await shot("caches");
      await btn("Spirit Cache").click();assert.equal(await btn("Break seal").count(),0);
      await btn("Back").click();await btn("Collection").click();await btn("Boss field guide").click();
      assert.match(await page.locator("#detail").innerText(),/Undiscovered/);
      await btn("Back").click();await btn("Wardrobe").click();await shot("wardrobe");
      assert(await page.locator("#illustration img").evaluate(i=>i.getBoundingClientRect().bottom<=i.parentElement.getBoundingClientRect().bottom+1));
      await btn("Next category").click();
      await page.getByRole("button",{name:/Goldleaf/}).click();
      assert.equal(await btn("Unlock and equip").count(),0);
      await btn("Back").click();await btn("Back").click();
      await btn("Settings").click();await btn("Touch controls").click();
      await page.getByRole("button",{name:/Mirror controls/}).click();await btn("Back").click();
      await btn("Privacy and saves").click();await btn("Hide insights").click();await btn("Back").click();
      await btn("Back").click();await btn("My profile").click();assert.equal(await btn("Evidence and history").count(),0);
      await btn("Back").click();await btn("Start journey").click();
      await page.waitForFunction(()=>document.body.classList.contains("compact-room") && !client.game.menu_open);
      await shot("combat");
      const layout=await page.evaluate(()=>JSON.parse(python.runPython('import client,json; g=client.game; json.dumps([g.touch.buttons["slash"],list(g.touch.stick),g.world.mobile_layout])')));
      assert(layout[0][0]<400 && layout[1][0]>850 && layout[2]);
      const stamp=await page.evaluate(()=>{python.runPython('c=client; source=c.frames; counted=0\ndef timed():\n global counted\n for x in source:\n  counted+=1\n  yield x\nc.frames=timed()');return performance.now()});
      await page.waitForTimeout(3300);
      const measure=await page.evaluate(start=>({ms:performance.now()-start,frames:python.runPython("counted")}),stamp);
      console.log(`${width}×${height} Chrome touch emulation: ${measure.frames} presented game frames / ${Math.round(measure.ms)} ms (${(1000*measure.frames/measure.ms).toFixed(1)} fps)`);
      await page.setViewportSize({width:height,height:width});
      await btn("Resume").waitFor();assert(await page.evaluate(()=>!client.game.touch.fingers.size));
      await page.setViewportSize({width,height});await btn("Resume").click();
      assert.deepEqual(errors,[]);
      if (width===852) {
        // Isolate the economy UI from combat. Actual first clears are exercised in the campaign test.
        await page.evaluate(()=>{client.suspend();python.runPython('from shroud import relics; g=client.game; db=g.slots.db; relics.grant(db,g.player_id,"chapter-1","Wanderer"); db.commit(); g.refresh_wardrobe()');renderMenu()});
        await btn("Save and return home").click();await btn("Relic caches").click();
        await btn("Wanderer Cache").click();
        assert.match(await page.locator("#detail").innerText(),/First chapter reward.*Reedshade/);
        await btn("Break seal").click();assert.match(await page.locator("#detail").innerText(),/Reedshade/);
        await shot("cache-receipt");
        await page.waitForFunction(()=>!saving && savedChanges===client.changes() && navigator.serviceWorker.controller);
        await ctx.setOffline(true);await page.reload();await btn("Play Shroud").click();
        await btn("Relic caches").click({timeout:90000});await btn("Wanderer Cache").click();
        await btn("View reward").click();await btn("Equip reward").click();
        assert.match(await page.locator("#actions").innerText(),/Reedshade.*Equipped/);
        await btn("Relic caches").click();await btn("Wanderer Cache").click();
        assert.equal(await btn("Break seal").count(),0);
      }
      await ctx.close();
    }
  }finally{await browser.close();}
}
verify().catch(e=>{console.error(e);process.exitCode=1});

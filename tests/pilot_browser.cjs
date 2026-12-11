// End-to-end synthetic pilot. Serve an isolated fixture only on loopback.
// The browser's REST request is handled by offline PostgreSQL, never by a service.
const assert=require("node:assert/strict"), fs=require("node:fs"), path=require("node:path");
const http=require("node:http");
const {chromium}=require("playwright"), {PGlite}=require("@electric-sql/pglite");
const repo=path.resolve(__dirname,".."), site=path.resolve(process.argv[2]||"build/fixture-pilot");
const target="https://pilot.invalid/rest/v1/rpc/submit_shroud_room";
async function run(){
  assert(fs.readFileSync(path.join(site,"index.html"),"utf8").includes("https://pilot.invalid"));
  const pg=new PGlite(), rows=[];
  await pg.exec("create role anon; create role authenticated;");
  await pg.exec(fs.readFileSync(path.join(repo,"backend/playtest.sql"),"utf8"));
  await pg.exec("set role anon");
  const server=http.createServer((req,res)=>{
    const name=decodeURIComponent(new URL(req.url,"http://localhost").pathname.slice(1))||"index.html";
    const f=path.resolve(site,name);
    if(!f.startsWith(site+path.sep)||!fs.existsSync(f)||!fs.statSync(f).isFile()){res.writeHead(404).end();return;}
    res.setHeader("Content-Type",({".js":"application/javascript",".css":"text/css",".html":"text/html",".wasm":"application/wasm",".webmanifest":"application/manifest+json",".png":"image/png",".jpg":"image/jpeg",".svg":"image/svg+xml"})[path.extname(f)]||"application/octet-stream");
    fs.createReadStream(f).pipe(res);
  });
  await new Promise(resolve=>server.listen(0,"127.0.0.1",resolve));
  const origin="http://127.0.0.1:"+server.address().port;
  let browser;
  try{
    browser=await chromium.launch({channel:"chrome",headless:true});
    for(const share of [false,true]){
      const ctx=await browser.newContext({viewport:{width:852,height:393},hasTouch:true,isMobile:true});
      let online=true;
      await ctx.route("**/*",async route=>{
        const req=route.request();
        if(req.url().startsWith(origin+"/"))return route.continue();
        if(req.url()!==target||!online)return route.abort();
        const headers={"Access-Control-Allow-Origin":origin,"Access-Control-Allow-Headers":"content-type, apikey","Access-Control-Allow-Methods":"POST,OPTIONS"};
        if(req.method()==="OPTIONS")return route.fulfill({status:204,headers});
        assert.equal(req.method(),"POST");
        assert.equal(req.headers().apikey,"sb_publishable_FIXTURE");
        const {event}=req.postDataJSON();
        await pg.query("select public.submit_shroud_room($1::jsonb)",[JSON.stringify(event)]);
        rows.push(event);
        return route.fulfill({status:204,headers});
      });
      const p=await ctx.newPage(), btn=n=>p.getByRole("button",{name:n,exact:true});
      const shot=async n=>{if(process.env.SHROUD_QA_DIR)await p.screenshot({path:path.join(process.env.SHROUD_QA_DIR,n+".png")});};
      await p.goto(origin);await btn("Play Shroud").click();
      await btn("Share future rooms").waitFor({timeout:90000});
      if(share){
        await btn("Share future rooms").click();
        for(const [width,height] of [[667,375],[852,393]]){
          await p.setViewportSize({width,height});
          const readable=await p.evaluate(()=>{
            const head=document.querySelector("#menu header"),nav=document.querySelector("#actions");
            return head.clientHeight>=head.scrollHeight-1 &&
                   head.getBoundingClientRect().bottom<=nav.getBoundingClientRect().top+1;
          });
          assert(readable,"Consent text must precede the choices in one scroll area");
          await shot(width+"-pilot-consent");
        }
        await shot("pilot-consent");await btn("I am 18 or older and consent").click();
      }else{await shot("pilot-invite");await btn("Play locally").click();}
      await btn("Start journey").click();
      await p.waitForFunction(()=>!client.game.menu_open);
      await p.evaluate(()=>python.runPython("import client"));
      if(!share){
        await p.waitForTimeout(6100);assert.equal(rows.length,0);
        assert.equal(await p.evaluate(()=>python.runPython("client.game.world.study_id is None")),true);
        await ctx.close();continue;
      }
      const delivered=n=>p.waitForFunction(n=>python.runPython("client.game.slots.study_status(client.game.player_id)[1]")>=n,n,{timeout:90000});
      await delivered(1);
      assert.equal(rows[0].stage,"enter");
      online=false;
      await p.evaluate(()=>python.runPython("from shroud.combat import deal_damage\ng=client.game\nw=g.world\nwhile w.player.alive:\n w.player.invulnerability=0; deal_damage(w,w.player,1,'bolt','enemy')"));
      await btn("Retry").waitFor({timeout:20000});
      await p.waitForFunction(()=>python.runPython("g.slots.study_status(g.player_id)[0]")==1);
      await shot("pilot-retry");await btn("Retry").click();online=true;
      await delivered(2);assert.equal(rows[1].stage,"death");
      assert.equal(rows[1].participant,rows[0].participant);
      await p.evaluate(()=>window.shroudSuspend());await btn("Save and return home").click();
      await btn("Settings").click();await btn("Playtest sharing").click();await shot("pilot-delivered");
      await btn("Stop sharing").click();
      assert.equal(await p.evaluate(()=>python.runPython("g.slots.participant(g.player_id) is None")),true);
      await ctx.close();
    }
    await pg.exec("reset role");
    const count=async()=>Number((await pg.query("select count(*) as n from public.shroud_playtest")).rows[0].n);
    assert.equal(await count(),2);
    await pg.query("select public.erase_shroud_participant($1::uuid)",[rows[0].participant]);
    assert.equal(await count(),0);
    console.log("Synthetic browser/SQL pilot passed. Decline sent zero. Adult opt-in delivered enter and queued death after reconnect. Withdrawal and owner erasure passed.");
  }finally{if(browser)await browser.close();server.close();await pg.close();}
}
run().catch(e=>{console.error(e);process.exitCode=1;});

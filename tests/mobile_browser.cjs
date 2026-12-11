// Run against a local static build. Pointer events go through the actual browser and SDL.
const assert = require("node:assert/strict");
const {chromium} = require("playwright");

async function verify() {
  const browser = await chromium.launch({channel:process.env.SHROUD_BROWSER_CHANNEL || "chrome",headless:true});
  try {
    const context = await browser.newContext({viewport:{width:860,height:410},isMobile:true,hasTouch:true});
    const url = process.argv[2] || "http://127.0.0.1:8000";
    const page = await context.newPage();
    const button = (target,name) => target.getByRole("button",{name,exact:true});
    async function open(target) {
      await target.goto(url);
      await button(target,"Play Shroud").click();
      const entry=target.getByRole("button",{name:/^(Play locally|Lantern trail)$/}).first();
      await entry.waitFor({timeout:90000});
      const intro=target.getByRole("button",{name:"Play locally",exact:true});
      if (await intro.count()) await intro.click();
      await button(target,"Lantern trail").waitFor({timeout:90000});
    }
    async function state() {
      return page.evaluate(() => JSON.parse(python.runPython(
        "import client, json; g=client.game; r=g.world.reading; json.dumps([list(g.world.player.position), r.actions_used, r.used_touch, g.journey.run_id, r.chapter, r.guided])")));
    }
    await open(page);
    await button(page,"Lantern trail").click();
    await page.getByRole("button",{name:/^Chapter 2,/}).click();
    assert.equal(await button(page,"Start chapter").count(),0);
    await page.getByRole("button",{name:/^Chapter 1,/}).click();
    if (process.env.SHROUD_SCREENSHOT) await page.screenshot({path:process.env.SHROUD_SCREENSHOT});
    await button(page,"Start chapter").click();
    await page.waitForFunction(()=>!client.game.menu_open);
    const cdp = await context.newCDPSession(page);
    const rect = await page.locator("canvas").boundingBox();
    const point = (x,y,id) => ({x:rect.x+rect.width*x/1280,y:rect.y+rect.height*y/800,id});
    const touch = (type,...touchPoints) => cdp.send("Input.dispatchTouchEvent",{type,touchPoints});
    const before = await state();
    await page.waitForFunction(()=>client.game.touch.mobile_layout!==undefined && document.body.classList.contains("compact-room"));
    const geom = await page.evaluate(()=>JSON.parse(python.runPython("json.dumps([list(g.touch.stick), g.touch.buttons['throw'][:2]])")));
    const [sx,sy]=geom[0], [tx,ty]=geom[1];
    const stick = point(sx+57,sy,1);
    await touch("touchStart",point(sx,sy,1));
    await touch("touchMove",stick);
    await page.waitForTimeout(300);
    await touch("touchStart",stick,point(tx,ty,2));
    await touch("touchMove",stick,point(tx+51,ty,2));
    await page.waitForTimeout(150);
    await touch("touchEnd",stick);
    await page.waitForTimeout(200);
    await touch("touchEnd");
    await page.waitForFunction(()=>python.runPython("client.game.world.reading.actions_used.get('throw', 0)") > 0);
    await page.evaluate(()=>window.shroudSuspend());
    const after = await state();
    assert.notDeepEqual(after[0],before[0]);
    assert(after[1].throw >= 1 && after[2] && after[4] === 1 && after[5]);
    const saved = target => target.waitForFunction(()=>!saving && savedChanges === client.changes() && navigator.serviceWorker.controller);
    await saved(page);
    // One failed device write must leave the live checkpoint available for retry.
    await page.evaluate(()=>{
      const original=db.transaction.bind(db);
      db.transaction=(...args)=>{db.transaction=original; throw new DOMException("Quota","QuotaExceededError");};
      client.suspend();persist();
    });
    await button(page,"Retry save").click();
    await saved(page);
    assert.deepEqual(await state(),after);
    await context.setOffline(true);
    await open(page);
    await button(page,"Continue journey").click();
    assert.deepEqual(await state(),after);
    await page.evaluate(()=>window.shroudSuspend());
    await saved(page);
    await context.setOffline(false);
    const other = await context.newPage();
    await open(other);
    const beforeEdit = await other.evaluate(()=>generation);
    await button(other,"Settings").click();
    await other.getByRole("button",{name:/^Music/}).click();
    await other.waitForFunction(start=>generation > start,beforeEdit);
    await page.evaluate(()=>window.shroudSuspend());
    await page.getByText("Another window saved this profile. Reopen the game.").waitFor();
    console.log("Passed real two-finger combat, offline resume and stale-tab save protection.");
  } finally {await browser.close();}
}
verify().catch(error=>{console.error(error);process.exitCode=1;});

// Fresh browser profile. Read positions and inventory for assertions only.
const {chromium} = require("playwright");
const assert = require("node:assert/strict");
const path = require("node:path");
const origin = process.argv[2] || "http://127.0.0.1:8000";
assert(["127.0.0.1", "localhost"].includes(new URL(origin).hostname));
async function verify() {
  const browser = await chromium.launch({channel:process.env.SHROUD_BROWSER_CHANNEL || "chrome", headless:true});
  try {
    const page = await browser.newPage({viewport:{width:375,height:667},isMobile:true,hasTouch:true});
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    const btn = name => page.getByRole("button",{name,exact:true});
    const tap = async name => btn(name).tap({timeout:30000});
    const shot = async name => {
      if (process.env.SHROUD_QA_DIR) await page.screenshot({path:path.join(process.env.SHROUD_QA_DIR, name+".png")});
    };
    const inspect = expression => page.evaluate(expr => JSON.parse(python.runPython(
      "import json, client; g=client.game; json.dumps("+expr+")")), expression);
    await page.goto(origin);
    await tap("Play Shroud");
    await tap("Play locally");
    await shot("portrait");
    for (const viewport of [{width:568,height:320}, {width:375,height:667}]) {
      await page.setViewportSize(viewport);
      await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve()))));
      await shot("home-"+viewport.width);
      const buttons = await page.locator("#actions button").evaluateAll(elements => elements.map(el => {
        const r = el.getBoundingClientRect();
        return [el.ariaLabel,r.width,r.height,r.top,r.bottom,r.left,r.right,
          el.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))];
      }));
      assert(buttons.length >= 10);
      for (const [name,w,h,t,b,l,r,hit] of buttons) {
        assert(w>=44 && h>=44 && t>=0 && b<=viewport.height+1 && l>=0 && r<=viewport.width+1 && hit,
               JSON.stringify({viewport,name,w,h,t,b,l,r,hit}));
      }
    }
    await tap("Start journey");
    await btn("Resume").waitFor();
    assert(await btn("Resume").isDisabled());
    await page.setViewportSize({width:667,height:375});
    await tap("Resume");
    await page.waitForFunction(()=>document.body.classList.contains("compact-room"));
    const rect = await page.locator("canvas").boundingBox();
    const chest = await inspect("list(g.camera.world_to_screen(g.world.caches[0].position - (0,15)))");
    const open = () => page.touchscreen.tap(rect.x+rect.width*chest[0]/1280, rect.y+rect.height*chest[1]/800);
    await shot("arrival");
    await open();
    await btn("Sharpening").waitFor();
    await shot("techniques");
    const offers = await inspect("g.choice.cache.offers");
    await tap("Back");
    await page.waitForFunction(()=>document.body.classList.contains("compact-room"));
    await open();
    await tap("Sharpening");
    assert.deepEqual(await inspect("g.choice.cache.offers"),offers);
    await shot("selection");
    await tap("Take scroll");
    const inventory = "[g.world.caches[0].claimed,g.rewards.ranks]";
    assert.deepEqual(await inspect(inventory),[true,{sharpening:1}]);
    await page.waitForFunction(()=>!saving && savedChanges===client.changes());
    await page.reload();
    await tap("Play Shroud");
    await tap("Continue journey");
    assert.deepEqual(await inspect(inventory),[true,{sharpening:1}]);
    assert.deepEqual(errors,[]);
    console.log("Passed portrait rotation, small screens, chest selection, fixed offers and saved rank after reload.");
  } finally {await browser.close();}
}
verify().catch(error=>{console.error(error);process.exitCode=1;});

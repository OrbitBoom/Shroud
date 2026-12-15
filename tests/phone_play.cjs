const {chromium}=require("playwright");
const assert=require("node:assert/strict");
async function test(){
 const browser=await chromium.launch({channel:"chrome",headless:true});
 try{
 const page=await browser.newPage({isMobile:true,hasTouch:true,viewport:{width:844,height:390}});
 const errors=[];page.on("pageerror",e=>errors.push(e.message));
 let count=0;
 page.on("response",r=>{if(r.request().method()==="POST" && r.headers()["content-type"]==="image/jpeg")count++});
 await page.goto("http://127.0.0.1:8168/00000000-0000-0000-0000-000000000000/");
 const canvas=page.locator("canvas");
 await page.locator("section").waitFor({state:"hidden",timeout:10000});
 const shot=async file=>{if(process.env.SHROUD_QA_DIR)await page.screenshot({path:process.env.SHROUD_QA_DIR+"/"+file+".png"})};
 const tap=async (x,y)=>{const r=await canvas.boundingBox();await page.touchscreen.tap(r.x+r.width*x,r.y+r.height*y)};
 await shot("play-home");
 await tap(.834,.865);
 await page.locator("canvas.crop").waitFor({timeout:7000});
 await shot("play-room");
 const start=Date.now();count=0;
 await page.waitForTimeout(5000);
 const fps=count*1000/(Date.now()-start);
 console.log("Loopback JPEG responses/s",fps);
 assert(fps>10);
 await tap(.943,.095);
 await page.locator("canvas:not(.crop)").waitFor({timeout:4000});
 await shot("play-pause");
 assert.deepEqual(errors,[]);
 }finally{await browser.close()}
}
test().catch(e=>{console.error(e);process.exitCode=1});

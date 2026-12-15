const {chromium}=require("playwright");
const assert=require("node:assert/strict");
async function test(){
 const browser=await chromium.launch({channel:"chrome",headless:true});
 try {
   const p=await browser.newPage({viewport:{width:844,height:390},isMobile:true,hasTouch:true});
   p.setDefaultTimeout(60000);
   const tap=name=>p.getByRole("button",{name,exact:true}).tap();
   await p.goto("http://127.0.0.1:8148/");
   await tap("Play Shroud"); await tap("Play locally");
   await tap("Switch profile"); await tap("New profile");
   await p.locator("#name").fill("Rowan"); await tap("Create profile"); await tap("Play locally");
   await tap("Switch profile"); await tap("Open profile");
   assert.doesNotMatch(await p.locator("body").innerText(),/Rowan|Ninja/);
   await p.locator("#name").fill("Unknown"); await tap("Open profile");
   await p.getByText("Check your local profile name.").waitFor();
   await p.locator("#name").fill("ninja"); await tap("Open profile");
   await p.locator("[data-slot=profile]").waitFor();
   assert.equal(await p.locator("[data-slot=profile]").innerText(),"Ninja");
   console.log("Name-only opening, unknown name, switch and resume passed.");
 }finally{await browser.close()}
}
test().catch(e=>{console.error(e);process.exitCode=1});

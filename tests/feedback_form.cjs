// The stand-alone feedback handout has no network or persistent storage dependency.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const {chromium}=require("playwright");
async function check(){
  const browser=await chromium.launch({channel:"chrome",headless:true});
  try{
    const p=await browser.newPage({viewport:{width:375,height:667},acceptDownloads:true});
    const requests=[];p.on("request",r=>requests.push(r.url()));
    await p.setContent(fs.readFileSync(path.join(__dirname,"../docs/beta-feedback.html"),"utf8"));
    const save=p.getByRole("button",{name:"Save my feedback as text"});
    await save.click();assert.match(await p.getByRole("status").innerText(),/Add a response/);
    await p.getByLabel("Ease of control").selectOption("4");
    await p.getByLabel("Where were you confused",{exact:false}).fill("Synthetic feedback. I missed the recovery cue.");
    const [result]=await Promise.all([p.waitForEvent("download"),save.click()]);
    const txt=fs.readFileSync(await result.path(),"utf8");
    assert.match(txt,/Ease of control — 4/);assert.match(txt,/missed the recovery cue/);
    assert(!txt.includes("Platform"));assert.equal(result.suggestedFilename(),"shroud-feedback.txt");
    assert.deepEqual(requests.filter(url=>url.startsWith("http")),[]);
    console.log("Offline tester form passed blank, optional, keyboard-labelled and text download checks.");
  }finally{await browser.close();}
}
check().catch(e=>{console.error(e);process.exitCode=1;});

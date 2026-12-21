const {chromium}=require(process.env.PLAYWRIGHT_CORE||"playwright-core");
const {spawn,execFileSync}=require("node:child_process");
const env={...process.env,XERXES_RUNTIME_DIR:require("node:path").resolve(".pytest_cache","neck-test-"+Date.now()),XERXES_ADMIN_TOKEN:require("node:crypto").randomUUID(),XERXES_RUNTIME_PORT:"8098",XERXES_ODIN_DB:"memory",XERXES_RUNTIME_URL:"http://127.0.0.1:8098"};
const python=process.env.PYTHON||".venv/Scripts/python.exe";
const opts={env,windowsHide:true,stdio:"ignore"};
const server=spawn(python,["-m","xerxes","start","--profile","mock","--port","8098"],opts);
const vite=spawn(process.execPath,["node_modules/vite/bin/vite.js","--host","127.0.0.1","--port","5198","--strictPort"],{...opts,cwd:"apps/studio"});
(async()=>{
let browser,page
try{
const root="http://127.0.0.1:5198"
for(let i=0;i<80;i++){
 if(server.exitCode!==null||vite.exitCode!==null)throw Error("Local service unavailable")
 try{if((await fetch(root+"/api/v1/status")).ok)break}catch{}
 await new Promise(r=>setTimeout(r,500))
}
console.log(execFileSync(python,["-m","xerxes","eblis","command","Check ECHO"],{env,windowsHide:true}).toString().slice(0,200))
browser=await chromium.launch({headless:true,channel:process.env.CHROME_CHANNEL})
page=await browser.newPage()
page.setDefaultTimeout(20000)
page.on("pageerror",e=>console.error(e.message))
const click=name=>page.getByRole("button",{name,exact:true}).first().click()
const link=name=>page.getByRole("link",{name,exact:true}).first().click()
const see=text=>page.getByText(text,{exact:false}).first().waitFor()
await page.goto(root+"/cognition",{waitUntil:"domcontentloaded",timeout:60000})
await page.locator("input[name=token]").fill(env.XERXES_ADMIN_TOKEN)
await click("Connect")
await see("Executive Intelligence")
await link("ODIN Database")
await click("Add person")
await page.locator("input[name=full_name]").fill("Fictional Orbit")
await page.locator("input[name=consent]").check()
await page.locator("input[name=active]").check()
await click("Save person")
await click("Edit")
await page.locator("input[name=department]").fill("Lab")
await click("Save person")
await see("department · Lab")
await page.getByPlaceholder("Search people").fill("Lab")
await click("Fictional Orbit")
await click("Enrollment")
const image=execFileSync(python,["-c","import sys;from PIL import Image;Image.linear_gradient('L').save(sys.stdout.buffer,'PNG')"],{windowsHide:true})
await page.locator("input[type=file]").setInputFiles({name:"fixture.png",mimeType:"image/png",buffer:image})
await see("1 samples")
await click("Deactivate")
await see("Activate")
page.on("dialog",d=>d.accept())
await click("Delete person")
await see("Deleted")
await link("EBLIS")
await page.getByLabel("Command",{exact:true}).fill("Check ECHO")
await click("Submit")
await see('"subsystem": "echo"')
await link("KRATOS")
await click("Dry run")
await see('"physical": false')
await page.goto(root+"/motion",{waitUntil:"domcontentloaded"})
await see("Play on robot")
await page.goto(root+"/calibration",{waitUntil:"domcontentloaded"})
await page.locator("details.neck summary").click()
await see("Verify unloaded actuators")
await page.locator("input[name=assembly]").fill("Synthetic fixture")
for(const [i,axis] of ["neck_left","neck_right","neck_yaw"].entries()){
 for(const [k,v] of Object.entries({channel:19+i,model:"Simulation",low:1450,neutral:1460,high:1470})){
 await page.locator("input[name="+axis+k+"]").fill(String(v))
 }
}
await page.locator(".neck input[type=checkbox]").first().check()
await click("Start calibration")
await see("Measure unloaded servos")
await page.locator(".neck").screenshot({path:".pytest_cache/neck.png"})
await click("Abort calibration")
await see("INTERRUPTED")
console.log("PASS Neck wizard")
console.log("PASS Studio onboarding, database CRUD, upload, EBLIS, KRATOS and motion")
}catch(e){console.error(String(e),await page?.locator("body").innerText().then(s=>s.slice(0,800)).catch(()=>null));process.exitCode=1}
finally{await browser?.close();vite.kill();server.kill()}
})()
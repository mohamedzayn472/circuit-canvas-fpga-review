// Run against a production build with AICHD_PUBLIC_DEMO=1.
async function run() {
  const { default: assert } = await import("node:assert/strict");
  const { readFileSync } = await import("node:fs");
  const { pathToFileURL } = await import("node:url");
  // Resolve the isolated test runner from NODE_PATH without bundling it in production.
  const { default: { chromium } } = await import(pathToFileURL(require.resolve("playwright-core")).href);
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    for (const width of [1440, 390, 820]) {
      const page = await browser.newPage({
        viewport: { width, height: 960 },
        reducedMotion: width === 390 ? "reduce" : "no-preference",
        baseURL: "http://127.0.0.1:3000"
      });
      const errors = [];
      page.on("pageerror", error => errors.push(error.message));
      page.setDefaultTimeout(12000);
      const capture = async name => {
        await page.screenshot({path:"screens/"+name+"-"+width+".png",fullPage:true});
        const overflow = await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
        assert.ok(overflow <= 1, name+" overflows by "+overflow+" at "+width);
      };
      await page.goto("/");
      await page.locator(".result.PASS").waitFor();
      assert.match(await page.locator(".readouts").innerText(),/123\.32/);
      if(width === 390) {
        assert.equal(await page.locator(".toggle-motion").isVisible(),false);
        await page.getByLabel("Open navigation").click();
      } else {
        await page.getByLabel("Pause animation").click();
        await page.getByLabel("Play animation").click();
        await page.keyboard.press("Control+k");
      }
      await page.getByLabel("Find a page").fill("latency");
      await page.getByRole("dialog").getByText("Latency").waitFor();
      await page.keyboard.press("Escape");
      await capture("overview");
      await page.getByRole("button",{name:"FIFO 16,384"}).click();
      await page.locator(".result.FAIL").waitFor();
      assert.match(await page.locator(".readouts").innerText(),/4 blocks below reserve/);
      await page.getByText("View full report").click();
      await page.locator(".rtl-verdict-fail").waitFor();
      await capture("report");
      await page.getByLabel("Bundled ECP5 case study").selectOption("daq-fifo16-to-fifo512-pass");
      await page.locator(".rtl-verdict-pass").waitFor();
      await page.locator('input[type=file]').first().setInputFiles({
        name:"broken.json",mimeType:"application/json",buffer:Buffer.from("{")
      });
      await page.getByRole("alert").first().waitFor();
      assert.equal(await page.locator(".rtl-verdict-pass").count(),0);
      const resp = await page.request.post("/api/reviews/compare",{data:{mode:"compare_dirs"}});
      assert.equal((await resp.json()).code,"PUBLIC_DEMO_LOCAL_COMPARE_DISABLED");
      if (width === 1440) {
        const examples = await (await page.request.get("/api/reviews/examples")).json();
        const valid = Buffer.from(JSON.stringify(examples.examples[0].review));
        const input = page.locator('input[type=file]').first();
        await input.setInputFiles({name:"review.json",mimeType:"application/json",buffer:valid});
        await page.locator(".rtl-verdict-pass").waitFor();
        const downloading = page.waitForEvent("download");
        await page.getByRole("button",{name:"Export JSON"}).click();
        const download = await downloading;
        assert.equal(download.suggestedFilename(),"review.json");
        const exported = JSON.parse(readFileSync(await download.path(),"utf8"));
        assert.equal(exported.decision.verdict,"PASS");

        // Simulate a default example arriving after the user's invalid import.
        let release;
        const hold = new Promise(resolve => {release = resolve});
        await page.route("**/api/reviews/examples",async route=>{
          await hold;
          await route.fulfill({json:examples});
        });
        const pending = page.waitForRequest("**/api/reviews/examples");
        await page.goto("/compare",{waitUntil:"domcontentloaded"});
        await pending;
        await input.setInputFiles({name:"invalid.json",mimeType:"application/json",buffer:Buffer.from("{")});
        await page.getByRole("alert").first().waitFor();
        release();
        await page.locator("option[value=daq-fifo16-to-fifo512-pass]").waitFor({state:"attached"});
        assert.equal(await page.locator(".rtl-verdict-banner").count(),0);
        await page.unroute("**/api/reviews/examples");
      }
      for (const path of ["/predict","/runs","/dashboard","/validation","/model-comparison","/learning-curve","/faithfulness","/latency","/docs"]) {
        const response = await page.goto(path);
        assert.equal(response.status(),200,path);
        await page.locator("main").first().waitFor();
        assert.ok((await page.locator("main").first().innerText()).trim().length > 0,path);
        if (path === "/predict") {
          const source = page.getByLabel("Verilog source code");
          assert.equal(await source.isEditable(), false);
          assert.match(await source.inputValue(), /module ripple_adder_4bit/);
          assert.equal(await page.getByLabel("Synthesis target").isDisabled(), true);
          assert.equal(await page.getByRole("button", {name:"Run analysis"}).isEnabled(), true);
        }
      }
      assert.deepEqual(errors,[]);
      console.log("Passed at",width);
      await page.close();
    }
  } finally {
    await browser.close();
  }
}
run().catch(error => { console.error(error); process.exitCode=1; });

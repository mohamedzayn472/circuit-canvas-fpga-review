// Run against a production build with AICHD_PUBLIC_DEMO=1.
const assert = require("node:assert/strict");
const { chromium } = require("playwright-core");

async function run() {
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
      assert.deepEqual(errors,[]);
      console.log("Passed at",width);
      await page.close();
    }
  } finally {
    await browser.close();
  }
}
run().catch(error => { console.error(error); process.exitCode=1; });

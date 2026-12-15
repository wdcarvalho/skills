// One-off commands against the Edge opened by browser.sh.
// Usage:
//   node cdp.cjs pages
//   node cdp.cjs nav <url>
//   node cdp.cjs shot <url-prefix> <file.png>
//   node cdp.cjs text <url-prefix>
//   node cdp.cjs click <url-prefix> <visible-text>
//   node cdp.cjs fill <url-prefix> <label> <value>
const { createRequire } = require("node:module")
const path = require("node:path")

const drivers = process.env.CLAUDE_DRIVERS_DIR || `${process.env.HOME}/.cache/claude-run-drivers`
const { chromium } = createRequire(path.join(drivers, "package.json"))("playwright-core")
const CDP_URL = `http://localhost:${process.env.CDP_PORT || 9333}`

async function page(context, prefix) {
  const found = context.pages().find((p) => p.url().startsWith(prefix))
  if (!found) throw new Error(`no tab starts with ${prefix}`)
  await found.bringToFront()
  return found
}

const commands = {
  pages: async (context) => console.log(context.pages().map((p) => p.url()).join("\n")),
  nav: async (context, url) => {
    const p = await context.newPage()
    await p.goto(url)
    console.log("opened:", await p.title())
  },
  shot: async (context, prefix, file) => {
    await (await page(context, prefix)).screenshot({ path: file, timeout: 10000 })
    console.log("shot:", file)
  },
  text: async (context, prefix) =>
    console.log((await (await page(context, prefix)).locator("body").innerText()).slice(0, 3000)),
  click: async (context, prefix, text) => {
    await (await page(context, prefix)).getByText(text, { exact: true }).filter({ visible: true }).first().click()
    console.log("clicked:", text)
  },
  fill: async (context, prefix, label, value) => {
    await (await page(context, prefix)).getByLabel(label).fill(value)
    console.log("filled:", label)
  },
}

const [command, ...args] = process.argv.slice(2)
if (!commands[command]) {
  console.error("usage: node cdp.cjs pages|nav|shot|text|click|fill ...")
  process.exit(2)
}
chromium
  .connectOverCDP(CDP_URL)
  .then((browser) => commands[command](browser.contexts()[0], ...args))
  .then(() => process.exit(0))
  .catch((error) => {
    console.error("CDP_FAIL", error.message)
    process.exit(1)
  })

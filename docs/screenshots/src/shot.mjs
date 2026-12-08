// shot.mjs — render docs/screenshots/src/*.html to PNG via chrome-bridge + puppeteer-core.
// Usage: node shot.mjs <html-file> <png-out> [width height]
import { createRequire } from 'node:module';
const require = createRequire('/home/hatch/workspace/tools/chrome-bridge/package.json');
const puppeteer = require('puppeteer-core');
import fs from 'node:fs';

const [,, html, out, w = '1920', h = '1080'] = process.argv;
if (!html || !out) { console.error('usage: node shot.mjs <html> <png> [w h]'); process.exit(2); }

const browser = await puppeteer.launch({
  executablePath: '/home/hatch/workspace/tools/chrome-bridge/chrome-bridge.mjs',
  args: ['--no-sandbox', '--disable-gpu', '--hide-scrollbars',
         '--force-device-scale-factor=1'],
  headless: true,
  protocolTimeout: 120000,
});
try {
  const page = await browser.newPage();
  await page.setViewport({ width: +w, height: +h, deviceScaleFactor: 1 });
  await page.goto('file://' + fs.realpathSync(html), { waitUntil: 'load', timeout: 60000 });
  await new Promise(r => setTimeout(r, 800));
  await page.screenshot({ path: out, type: 'png' });
  console.log('wrote', out);
} finally {
  await browser.close();
}

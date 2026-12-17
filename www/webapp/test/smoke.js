// Smoke test: serves the built webapp (dist/) and checks in a browser that pages render.
// Uses the installed Chrome; set CHROME_PATH to use another Chromium-based browser.
import {fileURLToPath} from 'node:url';
import {chromium} from 'playwright-core';
import {preview} from 'vite';

// Paths to load, each with a text that the rendered page shows.
const PAGES = [
  ['/', 'Modern DNS Hosting for Everyone'],
  ['/signup', 'Create new Account'],  // lazy-loaded route
];
const TIMEOUT = 15000;  // milliseconds

const server = await preview({
  root: fileURLToPath(new URL('..', import.meta.url)),
  configFile: false,
  logLevel: 'error',
  preview: {host: '127.0.0.1'},
});
const browser = await chromium.launch(
  process.env.CHROME_PATH ? {executablePath: process.env.CHROME_PATH} : {channel: 'chrome'},
);

let failures = 0;
try {
  for (const [path, text] of PAGES) {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error));
    try {
      await page.goto(new URL(path, server.resolvedUrls.local[0]).href, {timeout: TIMEOUT});
      await page.locator('#app').getByText(text).first().waitFor({state: 'visible', timeout: TIMEOUT});
    } catch (error) {
      errors.push(error);
    }
    failures += errors.length > 0;
    console.log(`${errors.length ? 'FAIL' : 'ok  '} ${path}`);
    errors.forEach(error => console.log(`     ${error.message.split('\n')[0]}`));
    await page.close();
  }
} finally {
  await browser.close();
  await server.close();
}
process.exit(failures ? 1 : 0);

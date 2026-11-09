let playwright;
try { playwright = require('@playwright/test'); }
catch { playwright = require('../frontend/node_modules/@playwright/test'); }
module.exports = playwright.defineConfig({
  testDir: './tests', testMatch: 'current.spec.cjs', workers: 1, fullyParallel: false, timeout: 30000,
  reporter: [['list'], ['json', { outputFile: './verification/playwright.json' }]],
  outputDir: './verification/test-results',
  use: { baseURL: 'http://127.0.0.1:5185', channel: 'msedge', headless: true,
    viewport: {width:390,height:844}, isMobile: true, hasTouch: true,
    screenshot: 'only-on-failure', trace: 'retain-on-failure' }
});

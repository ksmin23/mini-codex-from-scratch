import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile, readdir, stat } from 'node:fs/promises';
import { createServer } from 'node:http';
import { join, resolve, sep } from 'node:path';
import { test } from 'node:test';
import { setTimeout as delay } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

const site = fileURLToPath(new URL('.', import.meta.url));
const repo = resolve(site, '..');
const zipName = 'mini-codex-complete-macos-arm64.zip';
const chapters = [
  ['ch01-core', 7], ['ch02-coding-agent', 5],
  ['ch03-agent-extensions', 6], ['ch04-agent-capstone', 3],
];
const chapterTitles = ['1 · 공통 Lab', '2 · 코딩 Agent', '3 · Agent 심화', '4 · 마무리 실습'];
const contentTypes = {
  html: 'text/html; charset=utf-8', js: 'text/javascript', css: 'text/css',
  json: 'application/json', png: 'image/png', jpg: 'image/jpeg', webp: 'image/webp', svg: 'image/svg+xml', woff2: 'font/woff2', zip: 'application/zip',
};

async function serve(directory, base) {
  const server = createServer(async (request, response) => {
    try {
      const path = decodeURIComponent(new URL(request.url, 'http://localhost').pathname);
      if (!path.startsWith(`${base}/`)) throw new Error('Outside deployment base');
      let file = resolve(directory, path.slice(base.length + 1));
      if (file !== directory && !file.startsWith(`${directory}${sep}`)) throw new Error('Outside artifact');
      if ((await stat(file)).isDirectory()) file = join(file, 'index.html');
      const type = contentTypes[file.split('.').pop()] || 'application/octet-stream';
      response.writeHead(200, { 'Content-Type': type }).end(await readFile(file));
    } catch {
      response.writeHead(404).end('Not found');
    }
  });
  await new Promise((done) => server.listen(0, '127.0.0.1', done));
  return { server, origin: `http://127.0.0.1:${server.address().port}` };
}

async function assertCopied(page, expected, label) {
  // Only the clipboard reads are retried. A second click would hide the regression.
  const deadline = Date.now() + 1500;
  let actual;
  do {
    actual = await page.evaluate(() => navigator.clipboard.readText());
    if (actual === expected) return;
    await delay(30);
  } while (Date.now() < deadline);
  assert.equal(actual, expected, label);
}

const sha256 = (bytes) => createHash('sha256').update(bytes).digest('hex');
const normalize = (text) => text.replace(/^\d+\.\s+/, '').replace(/[`*]/g, '').replace(/\s+/g, ' ').trim();
const sourceLocales = [];
for (const entry of await readdir(join(site, 'content'), { withFileTypes: true })) {
  if (!entry.isDirectory()) continue;
  const guide = await stat(join(site, 'content', entry.name, 'guide.toml')).catch(error => {
    if (error.code !== 'ENOENT') throw error;
  });
  if (guide?.isFile()) sourceLocales.push(entry.name);
}


async function verifyEnglishPreview(page, origin, base) {
  const english = `${base}/en`;
  const article = page.locator('article');
  await article.getByRole('heading', { name: 'Build Mini-Codex with Codex', level: 1 }).waitFor();
  await article.getByRole('link', { name: 'workspace setup', exact: true }).click();
  await article.getByRole('heading', { name: 'Set up your workspace', level: 1 }).waitFor();
  assert.equal(await article.locator('#live-agents-setup').count(), 1);
  await article.getByRole('link', { name: 'platform tools for Tauri', exact: true }).click();
  await article.getByRole('heading', { name: 'Run the desktop app', level: 1 }).waitFor();
  assert.equal(await article.getByRole('link', { name: 'Run the completed app', exact: true }).getAttribute('href'),
    `${english}/ch04-03-inline-change-feedback#ch04-03-inline-change-feedback-app-run`);

  await page.goto(`${origin}${english}/`);
  const chapterLinks = await article.locator(`li a[href^="${english}/ch"]`).evaluateAll(
    links => links.map(link => link.getAttribute('href')));
  assert.deepEqual(chapterLinks, chapters.map(([chapter]) => `${english}/${chapter}`));

  let previousLesson;
  let previousFolder;
  let liveLessons = 0;
  for (const [chapter, count] of chapters) {
    const chapterHref = `${english}/${chapter}`;
    const prefix = chapter.split('-')[0];
    await page.goto(`${origin}${chapterHref}/`);
    const lessonLinks = await article.locator(`li a[href^="${english}/${prefix}-0"]`).evaluateAll(
      links => links.map(link => link.getAttribute('href')));
    assert.equal(lessonLinks.length, count);
    const lastSlug = lessonLinks.at(-1).split('/').pop();
    assert.equal(await article.getByRole('link', { name: 'Run the completed chapter app', exact: true }).getAttribute('href'),
      `${lessonLinks.at(-1)}#${lastSlug}-app-run`);

    for (const href of lessonLinks) {
      await article.locator(`li a[href="${href}"]`).click();
      const slug = href.split('/').pop();
      const stage = slug.slice(prefix.length + 1);
      const folder = `${chapter}/${stage}`;
      const readme = await readFile(join(site, 'content/en', folder, 'README.md'), 'utf8');
      const prompt = article.locator('.guide-prompt');
      const expectedPrompt = readme.match(/^```text\n([\s\S]+?)\n```$/m)[1];
      assert.equal(await prompt.locator('pre code').textContent(), expectedPrompt);
      assert.equal(await page.locator('html').getAttribute('lang'), 'en');
      await article.getByRole('heading', { name: readme.split('\n')[0].slice(2), exact: true, level: 1 }).waitFor();

      const repoTree = 'https://github.com/ksmin23/mini-codex-from-scratch/tree/main';
      assert.equal(await article.getByRole('link', { name: 'Starting folder', exact: true }).getAttribute('href'),
        `${repoTree}/${previousFolder ?? folder}`);
      assert.equal(await article.getByRole('link', { name: 'Reference app and original README', exact: true }).getAttribute('href'),
        `${repoTree}/${folder}`);
      const screenshot = `learning-resources/${folder}/screenshots/`;
      const screenshotLink = await article.locator(`a[href*="/${screenshot}"]`).getAttribute('href');
      const screenshotName = new URL(screenshotLink).pathname.split('/').pop();
      assert.ok((await stat(join(repo, screenshot, screenshotName))).isFile());
      if (previousLesson) {
        assert.equal(await article.getByRole('link', { name: 'Previous lesson', exact: true }).getAttribute('href'), previousLesson);
      }
      previousLesson = href;
      previousFolder = folder;

      await article.locator(`#${slug}-app-run`).waitFor();
      await article.getByRole('heading', { name: /^Automated checks/, level: 2 }).waitFor();
      assert.equal(await article.getByRole('link', { name: 'Browser app', exact: true }).getAttribute('href'), 'http://127.0.0.1:1420/');
      const runSection = readme.split('## Run the app from this folder')[1];
      const expectedBlocks = Array.from(runSection.matchAll(/```(?:sh|toml)\n([\s\S]+?)\n```/g), match => match[1]);
      const renderedBlocks = (await article.locator('pre code').allTextContents()).slice(1).map(block => block.trim());
      assert.deepEqual(renderedBlocks, expectedBlocks);
      assert.ok(renderedBlocks.includes('npm run tauri -- dev'));
      assert.ok(renderedBlocks.some(command => command.includes('--fixture')));
      if (readme.includes('### Live API verification in Tauri')) {
        await article.getByRole('heading', { name: 'Live API verification in Tauri', level: 3 }).waitFor();
        liveLessons++;
      }

      await page.evaluate(() => navigator.clipboard.writeText('before English prompt copy'));
      await prompt.getByRole('button', { name: 'Copy code to clipboard', exact: true }).click();
      await assertCopied(page, expectedPrompt, `First click did not copy the English prompt for ${folder}`);
      await page.goBack();
      await article.locator(`li a[href="${href}"]`).waitFor();
    }
  }
  assert.equal(liveLessons, 17);

  await page.goto(`${origin}${english}/`);
  await article.getByRole('link', { name: '한국어', exact: true }).click();
  await page.waitForURL(`${origin}${base}/`);
  await article.getByRole('heading', { name: '완성 앱 먼저 체험하기' }).waitFor();
  assert.equal(await page.locator('html').getAttribute('lang'), 'ko');
}


for (const [target, directory, base] of [
  ['GitHub Pages', 'pages', process.env.MINI_CODEX_PAGES_BASE ?? '/mini-codex-from-scratch'],
  ['ChatGPT Sites', 'sites/dist', ''],
]) {
  const locales = [];
  for (const locale of sourceLocales) {
    const index = join(site, 'dist', directory, locale === 'ko' ? '' : locale, 'index.html');
    const file = await stat(index).catch(error => error.code === 'ENOENT' ? null : Promise.reject(error));
    if (file?.isFile()) locales.push(locale);
  }
  const expectEnglishPreview = process.env.MINI_CODEX_EXPECT_ENGLISH_PREVIEW;
  if (expectEnglishPreview !== undefined) {
    assert.ok(['0', '1'].includes(expectEnglishPreview), 'Set MINI_CODEX_EXPECT_ENGLISH_PREVIEW to 0 or 1');
    assert.equal(locales.includes('en'), expectEnglishPreview === '1', `${target}: English preview availability`);
  }
  const appOrigin = 'https://github.com/ksmin23/mini-codex-from-scratch/tree/main';
  test(`${target}: Prep prompts copy on the first click before MyST hydrates`, { timeout: 30_000 }, async (t) => {
    const { server, origin } = await serve(join(site, 'dist', directory), base);
    t.after(() => { server.closeAllConnections(); server.close(); });
    const browser = await chromium.launch();
    t.after(() => browser.close());
    const context = await browser.newContext({ permissions: ['clipboard-read', 'clipboard-write'] });
    // Serve the HTML immediately and prevent MyST from hydrating.
    let blockedScripts = 0;
    await context.route('**/*', route => {
      const request = route.request();
      if (new URL(request.url()).origin !== origin) return route.abort();
      if (request.resourceType() === 'script') {
        blockedScripts++;
        return route.abort();
      }
      return route.continue();
    });
    const page = await context.newPage();
    for (const route of [
      'ch01-02-execution-options', 'ch01-04-navigation-steering-compaction',
      'ch02-04-approval-ux', 'ch03-01-shared-approval', 'ch03-04-long-work-foundation',
    ]) {
      const blockedBeforeNavigation = blockedScripts;
      const response = await page.goto(`${origin}${base}/${route}/`, { waitUntil: 'commit' });
      const prompt = page.locator('article pre code').first();
      const expected = await prompt.textContent();
      assert.ok(expected.trimStart().startsWith('이 단원의 변경을'));
      await page.evaluate(() => navigator.clipboard.writeText('before first click'));
      const copyButton = page.getByRole('button', { name: 'Copy code to clipboard', exact: true }).first();
      await copyButton.click();
      await assertCopied(page, expected, `First click did not copy ${route}`);
      await page.mouse.move(0, 0);
      await copyButton.evaluate(button => button.blur());
      assert.equal(await copyButton.getAttribute('aria-pressed'), 'true');
      assert.equal(await copyButton.evaluate(button => getComputedStyle(button).opacity), '1');
      await page.waitForLoadState('load');
      assert.ok(blockedScripts > blockedBeforeNavigation, `No client script was blocked for ${route}`);
      assert.match((await response.body()).subarray(0, 1024).toString('utf8'), /\bcharset=["']utf-8["']/i);
    }
  });

  test(`${target}: ZIP, 4 chapters, 21 prompts, screen checks and lesson resources`, { timeout: 120_000 }, async (t) => {
    const { server, origin } = await serve(join(site, 'dist', directory), base);
    t.after(() => { server.closeAllConnections(); server.close(); });
    const browser = await chromium.launch();
    t.after(() => browser.close());
    const context = await browser.newContext({ permissions: ['clipboard-read', 'clipboard-write'] });
    await context.route('**/*', route => route.request().url().startsWith(`${origin}/`) ? route.continue() : route.abort());
    const page = await context.newPage();
    page.setDefaultTimeout(8_000);
    const localErrors = [];
    page.on('response', (response) => {
      if (response.url().startsWith(`${origin}/`) && response.status() >= 400) localErrors.push(response.url());
    });
    page.on('pageerror', (error) => localErrors.push(error.message));
    const article = page.locator('article');
    await page.goto(`${origin}${base}/`);
    await article.getByRole('heading', { name: '완성 앱 먼저 체험하기' }).waitFor();
    assert.equal(await page.locator('html').getAttribute('lang'), 'ko');
    const englishLink = article.getByRole('link', { name: 'English', exact: true });
    if (locales.includes('en')) {
      await englishLink.click();
      const english = `${base}/en/`;
      await page.waitForURL(`${origin}${english}`);
      assert.equal(await page.locator('html').getAttribute('lang'), 'en');
      assert.equal(await article.locator(`a[href="${english}downloads/${zipName}"]`).count(), 1);
      await verifyEnglishPreview(page, origin, base);
    } else {
      assert.equal(await englishLink.count(), 0);
    }
    const downloadLink = article.getByRole('link', { name: '완성 앱 ZIP 다운로드' });
    assert.equal(await downloadLink.getAttribute('href'), `${base}/downloads/${zipName}`);
    const download = page.waitForEvent('download');
    await downloadLink.click();
    const result = await download;
    assert.equal(result.suggestedFilename(), zipName);
    const zipPath = process.env.MINI_CODEX_DEMO_ZIP ?? join(repo, 'dist/education', zipName);
    assert.equal(sha256(await readFile(await result.path())), sha256(await readFile(zipPath)));

    await article.getByRole('heading', { name: /^Appendix/ }).waitFor();
    const appendixFolder = page.locator('nav[aria-label="Table of Contents"] .myst-toc-item')
      .filter({ has: page.getByText('Appendix', { exact: true }) })
      .getByRole('button', { name: 'Open Folder' });
    const appendixId = await appendixFolder.getAttribute('aria-controls');
    await appendixFolder.click();
    const appendix = page.locator(`[id="${appendixId}"]`);
    const appendixLabels = await appendix.locator(`a[href="${base}/desktop"], [title="실습 참고 자료"]`).allTextContents();
    assert.deepEqual(appendixLabels.map(label => label.trim()), ['데스크톱 앱 실행', '실습 참고 자료']);
    const resourcesFolder = appendix.locator('.myst-toc-item')
      .filter({ has: page.getByText('실습 참고 자료', { exact: true }) })
      .getByRole('button', { name: 'Open Folder' });
    const resourcesId = await resourcesFolder.getAttribute('aria-controls');
    await resourcesFolder.click();
    const resourcesPanel = appendix.locator(`[id="${resourcesId}"]`);
    await resourcesPanel.locator(`a[href="${base}/resources-shared"]`).waitFor();
    assert.equal(await resourcesPanel.locator(`a[href^="${base}/resources-ch"]`).count(),
      chapters.reduce((total, [, count]) => total + count, 0));
    await article.getByRole('link', { name: '데스크톱 앱 실행', exact: true }).click();
    await article.getByRole('heading', { name: '데스크톱 앱 실행', exact: true }).waitFor();
    assert.equal(new URL(page.url()).pathname.replace(/\/$/, ''), `${base}/desktop`);
    const desktopGuide = await article.innerText();
    await article.getByRole('heading', { name: '공통 준비', level: 2 }).waitFor();
    await article.getByRole('heading', { name: '최종 데스크톱 앱 빌드와 확인', level: 2 }).waitFor();
    assert.ok(desktopGuide.includes('npm run tauri -- build --debug -- --locked'));
    assert.equal(await article.locator('pre code').count(), 1);
    assert.doesNotMatch(desktopGuide, /Santa|npm run tauri -- dev|챕터 공통 실행 순서|챕터별 데스크톱 실행/);
    const finalRunLink = article.getByRole('link', { name: '최종 앱 백엔드와 실행 안내', exact: true });
    assert.equal(await finalRunLink.getAttribute('href'), `${base}/ch04-03-inline-change-feedback#ch04-03-inline-change-feedback-app-run`);
    await finalRunLink.click();
    await article.locator('#ch04-03-inline-change-feedback-app-run').waitFor();
    await page.goBack();
    await article.getByRole('heading', { name: '데스크톱 앱 실행', exact: true }).waitFor();
    await page.goBack();

    await article.getByRole('link', { name: '실습 준비', exact: true }).click();
    await article.getByRole('heading', { name: '실습 준비', exact: true }).waitFor();
    const setupGuide = await article.innerText();
    assert.equal(setupGuide.includes('영어 가이드는 번역이 준비되면'), locales.length === 1);
    assert.ok(setupGuide.includes('실제 Agents API 실행 준비'));
    assert.ok(setupGuide.includes('키 없는 fixture 자동 검사와 Tauri 창 검증을 직접 실행'));
    assert.ok(setupGuide.includes('OPENAI_API_KEY'));
    await page.goto(`${origin}${base}/`);
    await article.locator(`a[href="${base}/ch01-core"]`).click();
    let actualApiStages = 0;
    let previousStage;
    let previousApp;
    for (const [index, [chapter, count]] of chapters.entries()) {
      const chapterTitle = chapterTitles[index];
      await article.getByRole('heading', { name: chapterTitle, exact: true }).waitFor();
      const breadcrumb = page.locator('nav[aria-label="Breadcrumb"]');
      assert.equal(await breadcrumb.getByText(chapterTitle, { exact: true }).count(), 1);
      const sidebar = page.locator('nav[aria-label="Table of Contents"]');
      for (const [navIndex, [chapterPath]] of chapters.entries()) {
        const link = sidebar.locator(`a[href="${base}/${chapterPath}"]`);
        assert.equal((await link.textContent()).trim(), chapterTitles[navIndex]);
      }
      assert.equal(await article.locator('pre code').count(), 0);
      const prefix = chapter.split('-')[0];
      const stageLinks = await article.locator(`ul a[href^="${base}/${prefix}-0"]`).evaluateAll(links => links.map(link => link.getAttribute('href')));
      assert.equal(stageLinks.length, count);
      const lesson = stageLinks.at(-1);
      const runId = `${lesson.split('/').pop()}-app-run`;
      const chapterRunLink = article.getByRole('link', { name: '완료 앱 데스크톱 실행 안내', exact: true });
      assert.equal(await chapterRunLink.getAttribute('href'), `${lesson}#${runId}`);
      await chapterRunLink.click();
      await article.locator(`#${runId}`).waitFor();
      await page.goBack();
      await article.getByRole('heading', { name: chapterTitle, exact: true }).waitFor();
      for (const href of stageLinks) {
        await article.locator(`ul a[href="${href}"]`).click();
        await article.getByRole('heading', { name: /^Codex 프롬프트/ }).waitFor();
        const stage = href.split('/').pop().slice(prefix.length + 1);
        const stageApp = `${chapter}/${stage}`;
        const readme = await readFile(join(repo, stageApp, 'README.md'), 'utf8');
        assert.equal(await article.getByRole('link', { name: '시작 폴더', exact: true }).getAttribute('href'),
          `${appOrigin}/${previousApp ?? stageApp}`);
        assert.equal(await article.getByRole('link', { name: '기준 앱과 원본 안내', exact: true }).getAttribute('href'),
          `${appOrigin}/${stageApp}`);
        previousApp = stageApp;
        const expected = readme.match(/^```text\n([\s\S]+?)\n```$/m)?.[1];
        assert.ok(expected, `Missing README prompt for ${stageApp}`);
        assert.match(expected, /검증도 직접 실행해줘/);
        assert.match(expected, /npm run tauri -- dev/);
        assert.match(expected, /통과·실패·미실행·해당 없음/);
        if (/^### Tauri 실제 API 확인$/m.test(readme)) {
          actualApiStages++;
          assert.match(expected, /실제 검증 한도는 .+ 최대 [1-3]회, 실제 모드 시작 후 최대 5분/);
        } else {
          assert.match(expected, /실제 모델 입력 한도는 0회/);
        }
        const preparation = article.getByRole('heading', { name: /^시작 조건과 준비/ });
        await preparation.waitFor();
        const prepText = readme.split('## 시작 조건과 준비\n')[1].split(/\n## |\n```text\n/)[0];
        const expectedPrep = prepText.trim().split('\n').map(line => normalize(line.replace(/^- /, '')));
        const prepList = await preparation.evaluate(heading => {
          const list = heading.nextElementSibling;
          return list?.tagName === 'UL' ? Array.from(list.children, item => item.textContent) : [];
        });
        assert.deepEqual(prepList.map(normalize), expectedPrep);
        const startHint = previousStage ? /이 단원부터 시작할 때만 아래 시작 폴더를 한 번 복사/ : /공통 시작점 폴더를 한 번 복사/;
        await article.getByText(startHint).waitFor();
        const screenHeading = article.getByRole('heading', { name: /^기준 화면/ });
        await screenHeading.waitFor();
        const screenshotBeforePrompt = await screenHeading.evaluate(heading => {
          for (let element = heading.nextElementSibling; element && element.tagName !== 'H2'; element = element.nextElementSibling) {
            if (element.matches('img') || element.querySelector('img')) return true;
          }
          return false;
        });
        assert.ok(screenshotBeforePrompt, `Missing design reference for ${stageApp}`);
        const prompt = article.locator('.guide-prompt');
        const renderedPrompt = await prompt.locator('pre code').textContent();
        assert.equal(renderedPrompt, expected);
        const desktopViewport = page.viewportSize();
        for (const viewport of [desktopViewport, { width: 390, height: 844 }]) {
          await page.setViewportSize(viewport);
          const layout = await prompt.locator('.myst-code-body').evaluate(block => ({
            wrap: getComputedStyle(block.querySelector('code')).whiteSpace,
            clientWidth: block.clientWidth,
            scrollWidth: block.scrollWidth,
          }));
          assert.equal(layout.wrap, 'pre-wrap', `Missing prompt wrapping in ${stageApp}`);
          assert.ok(layout.clientWidth > 0 && layout.scrollWidth <= layout.clientWidth + 1,
            `Prompt overflows at ${viewport.width}px in ${stageApp}`);
          await page.evaluate(() => navigator.clipboard.writeText(''));
          await prompt.getByRole('button', { name: 'Copy code to clipboard', exact: true }).click();
          await assertCopied(page, expected, `First click did not copy ${stageApp} at ${viewport.width}px`);
        }
        await page.setViewportSize(desktopViewport);
        const checkHeading = article.getByRole('heading', { name: /^실행 후 확인/ });
        const manualCheckText = await checkHeading.evaluate(heading => {
          const parts = [];
          for (let element = heading.nextElementSibling; element && element.tagName !== 'H2'; element = element.nextElementSibling) {
            parts.push(element.innerText);
          }
          return parts.join(' ');
        });
        const browserLink = article.getByRole('link', { name: '브라우저 앱', exact: true });
        assert.equal(await browserLink.getAttribute('href'), 'http://127.0.0.1:1420/');
        const observation = readme.match(/^\[브라우저 앱\]\(http:\/\/127\.0\.0\.1:1420\/\)([^\n]*)(?:\n\n([^\n]+))?/m);
        const isOpeningOnly = ['을 연다.', '또는 열린 **Mini-Codex** 창에서 확인한다.'].includes(observation[1].trim());
        const expectedCheck = isOpeningOnly ? observation[2] : observation[1];
        assert.ok(normalize(manualCheckText).includes(normalize(expectedCheck)), `Missing observation in ${chapter}/${stage}`);
        const runHeading = article.getByRole('heading', { name: /^이 폴더의 앱 실행/ });
        assert.equal(await runHeading.getAttribute('id'), `${href.split('/').pop()}-app-run`);
        const runBlocks = await runHeading.evaluate(heading => {
          const commands = [];
          for (let element = heading.nextElementSibling; element && element.tagName !== 'H2'; element = element.nextElementSibling) {
            commands.push(...Array.from(element.querySelectorAll('pre code'), code => ({
              text: code.textContent.trim(),
              whiteSpace: getComputedStyle(code).whiteSpace,
            })));
          }
          return commands;
        });
        const runSection = readme.split('## 이 폴더의 앱 실행')[1].split('[브라우저 앱]')[0];
        const expectedCommands = Array.from(runSection.matchAll(/```sh\n([\s\S]+?)\n```/g), match => match[1]);
        assert.deepEqual(runBlocks.map(command => command.text), expectedCommands);
        assert.ok(runBlocks.every(command => command.whiteSpace === 'pre'));
        assert.ok(runBlocks.some(command => command.text.includes('npm run tauri -- dev')));
        if (stage === '06-persistent-goals') {
          assert.match(renderedPrompt, /async = false/);
          assert.match(manualCheckText, /async = false/);
        }
        if (stage === '01-g2-validation') {
          assert.match(renderedPrompt, /실제 모델 입력 한도는 0회/);
          assert.match(manualCheckText, /--fixture --goal-auto-fixture/);
        }
        if (stage === '01-streaming-chat') {
          assert.ok(runBlocks.some(command => command.text.includes('uv run --project backend --locked')));
          assert.ok(runBlocks.some(command => command.text.includes('--fixture')));
          assert.ok(manualCheckText.includes('동일 Session의 서로 다른 Turn'));
        }
        if (chapter !== 'ch01-core') {
          await article.getByRole('heading', { name: /^Tauri (실제 API|완료) 확인/ }).waitFor();
        }
        await article.getByText('데스크톱 앱으로 실행', { exact: true }).waitFor();
        assert.equal(await article.getByRole('link', { name: '데스크톱 앱 실행', exact: true }).count(), 0);
        if (previousStage) assert.equal(await article.getByRole('link', { name: '직전 단계 안내', exact: true }).getAttribute('href'), previousStage);
        previousStage = href;
        const linkLabel = '요구사항·구현 상세·검증 기록과 실행 화면';
        const resources = article.getByRole('link', { name: linkLabel, exact: true });
        const resourceHref = `${base}/resources-${prefix}-${stage}`;
        assert.equal(await resources.getAttribute('href'), resourceHref);
        await resources.click();
        await page.waitForURL(url => url.pathname.replace(/\/$/, '') === resourceHref);
        for (const heading of ['요구사항', '구현 상세', '검증 요약', '실행 화면']) {
          await article.getByRole('heading', { name: new RegExp(`^${heading}`) }).waitFor();
        }
        const returnLink = article.getByRole('link', { name: '단원 실행 안내', exact: true });
        assert.equal(await returnLink.getAttribute('href'), href);
        const resourceDir = join(repo, 'learning-resources', chapter, stage);
        const resourceReadme = await readFile(join(resourceDir, 'README.md'), 'utf8');
        const [, alt, imageFile] = resourceReadme.match(/^!\[([^\]]+)\]\((screenshots\/[^)]+)\)$/m);
        const image = article.getByRole('img', { name: alt, exact: true });
        await image.scrollIntoViewIfNeeded();
        const screenshotURL = await image.evaluate(async img => { await img.decode(); return img.currentSrc; });
        assert.ok(screenshotURL.startsWith(`${origin}${base}/`), screenshotURL);
        // MyST may display a WebP derivative while keeping the original in the img fallback.
        const fallbackURL = new URL(await image.getAttribute('src'), page.url()).href;
        assert.ok(fallbackURL.startsWith(`${origin}${base}/`), fallbackURL);
        const response = await context.request.get(fallbackURL);
        assert.ok(response.ok(), fallbackURL);
        assert.equal(sha256(await response.body()), sha256(await readFile(join(resourceDir, imageFile))), fallbackURL);
        const provenanceLink = article.getByRole('link', { name: '원본 출처', exact: true });
        assert.equal(await provenanceLink.count(), 0);
        const sourcePath = `${base}/resources-${prefix}-${stage.split('-')[0]}-sources/`;
        assert.equal((await context.request.get(`${origin}${sourcePath}`)).status(), 404, sourcePath);
        for (const [label, filename, heading] of [
          ['요구사항 문서', 'requirements', '수용 기준'],
          ['구현 상세 문서', 'implementation', '관련 코드'],
        ]) {
          const detailHref = `${base}/resources-${prefix}-${stage.split('-')[0]}-${filename}`;
          const link = article.getByRole('link', { name: label, exact: true });
          assert.equal(await link.getAttribute('href'), detailHref);
          await link.click();
          await page.waitForURL(url => url.pathname.replace(/\/$/, '') === detailHref);
          await article.getByRole('heading', { name: new RegExp(`^${heading}`) }).waitFor();
          assert.equal(await article.getByRole('link', { name: '단원 참고 자료', exact: true }).getAttribute('href'), resourceHref);
          assert.equal(await article.locator('a[href*="github.com/"][href*="/blob/"]').count(), 0);
          await page.goBack();
          await article.getByRole('link', { name: '단원 실행 안내', exact: true }).waitFor();
        }
        await page.goBack();
        await checkHeading.waitFor();
        await page.goBack();
        await article.locator(`ul a[href="${href}"]`).waitFor();
      }
      if (index + 1 < chapters.length) await article.getByRole('link', { name: /^다음 챕터 →/ }).click();
    }
    assert.equal(actualApiStages, 17);
    await page.goto(`${origin}${base}/resources-shared/`);
    const sharedProvenance = article.getByRole('link', { name: '공통 문서 원본 출처', exact: true });
    assert.equal(await sharedProvenance.count(), 0);
    assert.equal((await context.request.get(`${origin}${base}/resources-shared-sources/`)).status(), 404);
    assert.deepEqual(localErrors, []);
  });
}

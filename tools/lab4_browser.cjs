const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs/promises');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium, firefox, webkit, devices } = require('playwright');

const root = path.join(__dirname, '..');
const evidence = path.join(root, 'docs/lab4-evidence/browser');
const baseURL = process.env.LAB4_BASE_URL || 'http://127.0.0.1:8044';

function createData(kind) {
  return JSON.parse(execFileSync(process.env.LAB4_PYTHON || 'python', [
    path.join(__dirname, 'lab4_seed.py'), kind,
  ], { encoding: 'utf8' }));
}

class ClinicPage {
  constructor(page) { this.page = page; }
  async open(url) {
    const response = await this.page.goto(url, { waitUntil: 'load' });
    assert.equal(response.status(), 200);
    await this.page.locator('main').waitFor({ state: 'visible' });
  }
  async goHome() {
    await this.page.locator('.navbar-brand').click();
    await this.page.waitForURL(new URL('/', baseURL).href);
  }
}

class CatalogPage extends ClinicPage {
  constructor(page) {
    super(page);
    this.search = page.locator('#id_search');
    this.submit = page.getByRole('button', { name: 'Найти' });
  }
  async find(query) {
    await this.search.fill(query);
    await this.submit.click();
    await this.page.waitForURL(url => url.searchParams.get('search') === query);
  }
}

class BookingPage extends ClinicPage {
  async login({ username, password }) {
    await this.open('/accounts/login/');
    await this.page.locator('input[name=username]').fill(username);
    await this.page.locator('input[name=password]').fill(password);
    await this.page.locator('main button[type=submit]').click();
    await this.page.waitForURL(new URL('/', baseURL).href);
  }
  async book({ doctor, slot, suffix }) {
    await this.open('/appointment/create/');
    await this.page.locator('#id_doctor').selectOption(String(doctor));
    await this.page.locator('#id_appointment_date').fill(slot);
    await this.page.locator('#id_notes').fill(`Браузерный тест ${suffix}`);
    await this.page.getByRole('button', { name: 'Записаться' }).click();
    await this.page.waitForURL('**/cabinet/');
    await this.page.getByText('Запись успешно создана!').waitFor();
  }
  async cancel() {
    this.page.once('dialog', dialog => dialog.accept());
    await this.page.getByRole('button', { name: 'Отменить', exact: true }).click();
    await this.page.getByText('Нет предстоящих записей.').waitFor();
  }
}

function monitor(page) {
  const issues = new Set();
  page.on('pageerror', error => issues.add(error.message));
  page.on('console', message => {
    if (message.type() === 'error') issues.add(message.text());
  });
  page.on('response', response => {
    if (response.status() >= 400) issues.add(`${response.status()} ${response.url()}`);
  });
  page.on('requestfailed', request => {
    const message = request.failure()?.errorText || '';
    if (!/ERR_ABORTED|cancelled|NS_BINDING_ABORTED/i.test(message)) {
      issues.add(`${message} ${request.url()}`);
    }
  });
  return issues;
}

async function measureLayout(page) {
  return page.evaluate(() => {
    const cards = [...document.querySelectorAll('main .card-title')].map(title => ({
      rect: title.closest('.card').getBoundingClientRect().toJSON(),
      overflow: title.scrollWidth > title.clientWidth + 1,
    }));
    const horizontalOverflow = document.documentElement.scrollWidth - document.documentElement.clientWidth;
    const aligned = cards.length >= 2 && (innerWidth >= 1000
      ? Math.abs(cards[0].rect.top - cards[1].rect.top) <= 2 &&
        cards[0].rect.right <= cards[1].rect.left
      : cards[0].rect.bottom <= cards[1].rect.top + 2);
    return { horizontalOverflow, aligned, titleOverflow: cards.filter(card => card.overflow).length };
  });
}

async function catalogChecks(page, data, save, check) {
  const catalog = new CatalogPage(page);
  await catalog.open(`/services/?category=${data.category}`);
  const layout = await measureLayout(page);
  check('Сетка и обычные блоки', layout.aligned, JSON.stringify(layout));
  check('Ширина и длинные строки', layout.horizontalOverflow <= 1 && !layout.titleOverflow, JSON.stringify(layout));
  check('Много элементов и короткая строка',
    await page.locator('main .card-title').count() === 34 &&
    await page.getByRole('heading', { name: 'Я', exact: true }).isVisible());
  await save('catalog', { fullPage: false });
  const icon = await page.locator('link[rel=icon]').first().getAttribute('href');
  check('Favicon', Boolean(icon) && (await page.request.get(icon)).ok());
  await catalog.search.click();
  check('Фокус поля', await catalog.search.evaluate(input => document.activeElement === input));
  const mobile = page.viewportSize().width <= 360;
  if (!mobile) {
    const before = await catalog.submit.evaluate(button => getComputedStyle(button).backgroundColor);
    await catalog.submit.hover();
    await page.waitForFunction(color =>
      getComputedStyle(document.querySelector('main button[type=submit]')).backgroundColor !== color,
    before, { timeout: 2000 }).catch(() => {});
    check('Реакция при наведении',
      await catalog.submit.evaluate(button => getComputedStyle(button).backgroundColor) !== before);
  } else {
    check('Реакция при наведении', null, 'На устройстве без hover.');
    await page.getByRole('button', { name: 'Открыть меню' }).tap();
    await page.locator('header a[href="/services/"]').waitFor({ state: 'visible' });
    check('Мобильное меню', true);
  }
  await catalog.find(data.service_name);
  await page.getByRole('heading', { name: data.service_name, exact: true }).waitFor();
  assert.equal(await page.locator('main .card-title').count(), 1);
  await page.getByRole('link', { name: 'Подробнее' }).click();
  await page.waitForURL(`**/services/${data.service}/`);
  await catalog.goHome();
  const logo = page.locator('.navbar-brand img');
  const imageOkay = await logo.evaluate(img => img.complete && img.naturalWidth > 0);
  const brandAligned = await logo.evaluate(img => {
    const picture = img.getBoundingClientRect();
    const header = img.closest('nav').getBoundingClientRect();
    return picture.left >= header.left && picture.right <= header.right &&
      picture.top >= header.top && picture.bottom <= header.bottom;
  });
  const heroAligned = await page.locator('main h1').evaluate(heading => {
    const text = heading.getBoundingClientRect();
    const image = heading.previousElementSibling.getBoundingClientRect();
    return image.right <= text.left && text.right <= innerWidth + 1;
  });
  check('Ссылки, кнопки, логотип, изображение', imageOkay && brandAligned && heroAligned);
  const homeOverflow = await page.evaluate(() =>
    document.documentElement.scrollWidth - document.documentElement.clientWidth);
  check('Ширина главной с длинной строкой', homeOverflow <= 1, `Переполнение ${homeOverflow}px`);
  await save('home', { fullPage: false });
  if (homeOverflow > 1) {
    await page.locator(`main section a[href="/services/${data.long_service}/"]`).evaluate(link =>
      link.scrollIntoView({ block: 'center', inline: 'start' }));
    await save('home-overflow', { fullPage: false });
  }
  if (!mobile) {
    await catalog.open(`/services/?category=${data.category}`);
    await page.addStyleTag({ content: 'body { zoom: 1.25; }' });
    const overflow = await page.evaluate(() =>
      document.documentElement.scrollWidth - document.documentElement.clientWidth);
    check('Масштаб 125% (CSS zoom)', overflow <= 1, `Переполнение ${overflow}px`);
    await save('zoom-125', { fullPage: false });
  } else {
    check('Масштаб 125% (CSS zoom)', null, 'Проверяется на настольном профиле.');
  }
  await catalog.open('/services/');
  await catalog.find(`нет-${data.suffix}`);
  await page.getByText('Услуги не найдены.', { exact: false }).waitFor();
  check('Пустая выдача', await page.locator('main .card-title').count() === 0);
  await save('empty', { fullPage: false });
}

async function run(browser, profile, options, name, kind, test, results) {
  const context = await browser.newContext({ baseURL, ...options });
  const page = await context.newPage();
  page.setDefaultTimeout(8000);
  const issues = monitor(page);
  const title = `${profile}-${name}`;
  const resultStart = results.length;
  const save = (suffix, options = {}) => page.screenshot({
    path: path.join(evidence, `${title}-${suffix}.png`), animations: 'disabled', ...options,
  });
  const check = (check, passed, detail = '') => results.push({ profile, check, passed, detail });
  try {
    await test(page, createData(kind), save, check);
    check(name, true);
  } catch (error) {
    check(name, false, error.message);
    await save('failure');
  } finally {
    check(`Console / Network (${name})`, !issues.size, [...issues].join('\n'));
    if (results.slice(resultStart).some(r => r.passed === false)) {
      await save('observed-issues');
    }
    await context.close();
  }
}

async function main() {
  await fs.mkdir(evidence, { recursive: true });
  const results = [];
  const versions = {};
  for (const [engine, type, launch, mobile] of [
    ['chrome', chromium, { channel: 'chrome' }, { ...devices['Pixel 7'], viewport: { width: 360, height: 800 } }],
    ['firefox', firefox, {}, { viewport: { width: 360, height: 800 }, hasTouch: true }],
    ['webkit', webkit, {}, { ...devices['iPhone 13'], viewport: { width: 360, height: 800 } }],
  ]) {
    let browser;
    try {
      browser = await type.launch(launch);
      versions[engine] = browser.version();
      await run(browser, engine, { viewport: { width: 1366, height: 850 } },
        'catalog', 'search', catalogChecks, results);
      await run(browser, `${engine}-360`, mobile, 'catalog', 'search', catalogChecks, results);
      await run(browser, engine, { viewport: { width: 1366, height: 850 } }, 'booking', 'booking',
        async (page, data, save) => {
          const booking = new BookingPage(page);
          await booking.login(data);
          await booking.book(data);
          await save('scheduled');
          await booking.cancel();
          await save('cancelled');
        }, results);
      if (engine === 'chrome') {
        const page = await browser.newPage({ viewport: { width: 1380, height: 940 } });
        await page.goto(pathToFileURL(path.join(root, 'docs/lab3-evidence/report.html')).href);
        await page.screenshot({ path: path.join(root, 'docs/lab3-evidence/protocol.png'), fullPage: true });
        await page.close();
      }
    } catch (error) {
      results.push({ profile: engine, check: 'Запуск браузера', passed: false, detail: error.message });
    } finally {
      await browser?.close();
    }
  }
  await fs.writeFile(path.join(evidence, 'browser.json'), JSON.stringify({ versions, results }, null, 2));
  console.table(results.filter(r => r.passed === false));
  if (results.some(r => r.passed === false)) process.exitCode = 1;
}

main().catch(error => { console.error(error); process.exitCode = 1; });

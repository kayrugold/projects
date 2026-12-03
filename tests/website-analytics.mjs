import test from 'node:test';
import assert from 'node:assert/strict';
import { interactionForLink, publicSection, startWebsiteAnalytics } from '../src/websiteAnalytics.mjs';

const origin = 'https://andysdevstudio.pages.dev';
const route = (path) => new URL(path, origin);

test('only curated public hashes and paths are eligible', () => {
  for (const path of ['/admin', '/dashboard/', '/api/support', '/apps/factor-hunter.html', '/#support-inbox', '/#rookery', '/#user@example.org']) {
    assert.equal(publicSection(route(path)), null, path);
  }
  assert.equal(publicSection(route('/?token=secret#route-weather')), 'route-weather');
  assert.equal(publicSection(route('/#infinite-drafting')), 'infinite-drafting');
  assert.equal(publicSection(route('/#downloads')), 'cargo-bay');
});

test('link classification uses fixed product identifiers', () => {
  assert.deepEqual(interactionForLink(new URL('https://play.google.com/store/apps/details?id=com.andysdevstudio.routeweather&email=test@example.org')), ['google_play_click', 'route-weather']);
  assert.deepEqual(interactionForLink(route('/assets/freebies/bear0_ads_bundle.zip')), ['product_download', 'bear-cutout']);
  assert.equal(interactionForLink(route('/private/report.zip')), null);
});

test('consent, history events, private routes and withdrawal control event generation', () => {
  const handlers = {};
  const buttons = {};
  const panel = {};
  const settings = {
    setAttribute() {}, querySelector: (selector) => selector === '[data-panel]' ? panel : { setAttribute() {}, focus() {} },
    addEventListener: (_, callback) => { buttons.click = callback; },
  };
  const scripts = [];
  const doc = {
    getElementById: () => null, createElement: (type) => type === 'aside' ? settings : {},
    body: { append() {} }, head: { append: (script) => scripts.push(script) },
    addEventListener: (key, callback) => { handlers[key] = callback; },
    cookie: '_ga=old-value', referrer: 'https://example.org/path?email=test@example.org',
  };
  const win = {
    location: route('/?email=test@example.org#route-weather'),
    addEventListener: doc.addEventListener, localStorage: new Map(),
  };
  win.localStorage.getItem = win.localStorage.get.bind(win.localStorage);
  win.localStorage.setItem = win.localStorage.set.bind(win.localStorage);
  const choose = (action) => buttons.click({ target: { closest: () => ({ dataset: { action } }) } });
  const play = () => handlers.click({ type: 'click', target: { closest: () => ({
    href: 'https://play.google.com/store/apps/details?id=com.andysdevstudio.routeweather',
  }) } });
  const events = () => win.dataLayer ? win.dataLayer.map((args) => Array.from(args)).filter(([type]) => type === 'event') : [];
  const setEligibility = startWebsiteAnalytics(win, doc);
  assert.equal(settings.hidden, true);
  setEligibility(true);
  play();
  assert.equal(scripts.length, 0);
  choose('granted');
  handlers.hashchange();
  handlers.popstate();
  assert.equal(scripts.length, 1);
  assert.equal(events().length, 1);
  assert.deepEqual(events()[0][2], {
    page_location: origin + '/sections/route-weather', page_title: 'route-weather', page_referrer: 'https://example.org/',
  });
  play();
  win.location = route('/#support-inbox');
  handlers.hashchange();
  play();
  assert.equal(win['ga-disable-G-100T48639Y'], true);
  assert.equal(settings.hidden, true);
  assert.deepEqual(events().map((event) => event[1]), ['page_view', 'google_play_click_route_weather']);
  win.location = route('/#infinite-drafting');
  handlers.hashchange();
  assert.equal(events().length, 3);
  setEligibility(false);
  play();
  assert.equal(events().length, 3);
  assert.equal(settings.hidden, true);
  setEligibility(true);
  assert.equal(events().length, 4);
  choose('denied');
  play();
  assert.equal(events().length, 4);
  assert.equal(win['ga-disable-G-100T48639Y'], true);
});

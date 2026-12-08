const measurementId = 'G-100T48639Y';
const origin = 'https://andysdevstudio.pages.dev';
const preferenceKey = 'studio-analytics-consent';
const disableKey = `ga-disable-${measurementId}`;
const publicSections = new Set([
  'field-desk', 'forge', 'ledger', 'cargo-bay', 'chronicles', 'guild-hall', 'developer', 'version',
  'route-weather', 'infinite-drafting', 'thegeneral', 'stride-hunter', 'factor-hunter', 'gnomonicus',
  'gnomon-navigator', 'lattice-explorer', 'residue-scanner', 'andysaudiolooper', 'xyrtania-specs',
  'factor-hunter-ultimate', 'xyrtania', 'eulers-cc',
]);
const aliases = new Map([
  ['downloads', 'cargo-bay'], ['freebies', 'cargo-bay'], ['bear-cutout', 'cargo-bay'],
  ['the-forge', 'forge'], ['route-weather-demo-and-feedback', 'chronicles'],
]);
const playProducts = new Map([
  ['com.andysdevstudio.routeweather', 'route-weather'],
  ['com.andysdevstudio.infinitedrafting', 'infinite-drafting'],
]);

export function publicSection(url) {
  if (!['/', '/index.html'].includes(url.pathname)) return null;
  const hash = url.hash.slice(1) || 'field-desk';
  return aliases.get(hash) ?? (publicSections.has(hash) ? hash : null);
}

export function interactionForLink(url) {
  if (url.origin === 'https://play.google.com' && url.pathname === '/store/apps/details') {
    const product = playProducts.get(url.searchParams.get('id'));
    return product ? ['google_play_click', product] : null;
  }
  if (url.origin === origin && /^\/assets\/freebies\/(bear0_ads\.(?:png|pdf)|bear0_ads_bundle\.zip|bear0\.svg)$/.test(url.pathname)) {
    return ['product_download', 'bear-cutout'];
  }
  if (url.origin === 'https://github.com' && /^\/kayrugold\/route-weather\/archive\/refs\/tags\/v[\d.]+\.zip$/.test(url.pathname)) {
    return ['product_download', 'route-weather'];
  }
  if (url.origin === 'https://route-weather.andy-596.workers.dev' && url.pathname === '/') {
    return ['product_demo_click', 'route-weather'];
  }
  if (url.origin === 'https://kayrugold.itch.io' && url.pathname === '/infinite-drafting') {
    return ['product_demo_click', 'infinite-drafting'];
  }
  return null;
}

export function startWebsiteAnalytics(win = window, doc = document, eligible = false) {
  if (win.location.origin !== origin || doc.getElementById('studio-analytics-settings')) return;
  let consent;
  try { consent = win.localStorage.getItem(preferenceKey); } catch { /* Session-only preference. */ }
  let lastSection = null;
  let previousPage = '';
  let initialized = false;
  const section = () => eligible ? publicSection(new URL(win.location.href)) : null;
  const page = (id) => id === 'field-desk' ? `${origin}/` : `${origin}/sections/${id}`;
  const settings = doc.createElement('aside');
  settings.id = 'studio-analytics-settings';
  settings.setAttribute('aria-label', 'Website analytics preferences');
  settings.innerHTML = '<button type="button" data-action="settings">Analytics settings</button><div data-panel hidden><p>Allow optional Google Analytics to measure visits and product links? <a href="/privacy.html#website-analytics">Privacy policy</a></p><button type="button" data-action="granted">Allow analytics</button> <button type="button" data-action="denied">Decline analytics</button></div>';
  doc.body.append(settings);
  if (settings.style) Object.assign(settings.style, { position: 'static', margin: '1rem' });
  const panel = settings.querySelector('[data-panel]');
  const toggle = settings.querySelector('[data-action="settings"]');
  const showPanel = (open) => {
    panel.hidden = !open;
    toggle.setAttribute('aria-expanded', String(open));
  };
  showPanel(false);

  function gtag() { win.dataLayer.push(arguments); }
  const changeRoute = () => {
    const id = section();
    settings.hidden = !id;
    win[disableKey] = !id || consent !== 'granted';
    if (win[disableKey]) {
      lastSection = null;
      previousPage = '';
      return;
    }
    if (id === lastSection) return;
    const params = { page_location: page(id), page_title: id, page_referrer: previousPage };
    if (!initialized) {
      initialized = true;
      const referrer = doc.referrer ? new URL(doc.referrer) : null;
      if (referrer && ['http:', 'https:'].includes(referrer.protocol) && referrer.origin !== origin) {
        params.page_referrer = `${referrer.origin}/`;
      }
      win.dataLayer = win.dataLayer || [];
      win.gtag = gtag;
      gtag('consent', 'default', {
        analytics_storage: 'granted', ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied',
      });
      gtag('js', new Date());
      gtag('config', measurementId, {
        send_page_view: false, allow_google_signals: false, allow_ad_personalization_signals: false,
        cookie_domain: win.location.hostname, ...params,
      });
      const tag = doc.createElement('script');
      tag.async = true;
      tag.referrerPolicy = 'no-referrer';
      tag.src = `https://www.googletagmanager.com/gtag/js?id=${measurementId}`;
      doc.head.append(tag);
    }
    gtag('set', params);
    gtag('event', 'page_view', params);
    lastSection = id;
    previousPage = page(id);
  };

  function saveConsent(action) {
    if (action !== 'granted' && action !== 'denied') return;
    consent = action;
    try { win.localStorage.setItem(preferenceKey, consent); } catch { /* Session-only preference. */ }
    if (initialized && action === 'denied') {
      win[disableKey] = true;
      gtag('consent', 'update', { analytics_storage: 'denied' });
      for (const cookie of doc.cookie.split(';')) {
        const name = cookie.split('=')[0].trim();
        if (/^_ga(?:_[A-Z0-9]+)?$/.test(name)) {
          doc.cookie = `${name}=; Max-Age=0; Path=/`;
          doc.cookie = `${name}=; Max-Age=0; Path=/; Domain=${win.location.hostname}`;
        }
      }
    } else if (initialized) {
      win[disableKey] = false;
      gtag('consent', 'update', { analytics_storage: 'granted' });
    }
    showPanel(false);
    changeRoute();
  }

  win.addEventListener('studio-analytics-choice', (event) => saveConsent(event.detail));

  settings.addEventListener('click', (event) => {
    const action = event.target.closest('button')?.dataset.action;
    if (action === 'settings') showPanel(panel.hidden);
    else {
      saveConsent(action);
      toggle.focus();
    }
  });

  const trackLink = (event) => {
    if (!initialized || consent !== 'granted' || !section() || (event.type === 'auxclick' && event.button !== 1)) return;
    const link = event.target.closest?.('a[href]');
    if (!link) return;
    const interaction = interactionForLink(new URL(link.href));
    if (interaction) {
      const [action, product] = interaction;
      gtag('event', `${action}_${product.replaceAll('-', '_')}`, { page_location: page(section()) });
    }
  };
  doc.addEventListener('click', trackLink);
  doc.addEventListener('auxclick', trackLink);
  win.addEventListener('hashchange', changeRoute);
  win.addEventListener('popstate', changeRoute);
  changeRoute();
  return (allowed) => {
    eligible = allowed;
    changeRoute();
  };
}

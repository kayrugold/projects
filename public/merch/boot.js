const boot = document.querySelector("#merch-boot");
const preference = document.querySelector("#merch-consent");
const settings = document.querySelector("#merch-preferences");
const key = "studio-analytics-consent";
const status = document.querySelector("#boot-status");
const measurement = document.querySelector('meta[name="studio-analytics-id"]')?.content;
let loaded = false;

function analytics(allowed) {
  if (!measurement || !/^G-[A-Z0-9]+$/.test(measurement)) return;
  window[`ga-disable-${measurement}`] = !allowed;
  if (!allowed && !loaded) return;
  window.dataLayer ||= [];
  function gtag() { window.dataLayer.push(arguments); }
  gtag("consent",loaded ? "update" : "default",{analytics_storage:allowed ? "granted" : "denied",
    ad_storage:"denied",ad_user_data:"denied",ad_personalization:"denied"});
  if (allowed && !loaded) {
    loaded = true;
    gtag("js",new Date());
    gtag("config",measurement,{allow_google_signals:false,allow_ad_personalization_signals:false});
    const script = document.createElement("script");
    script.src = `https://www.googletagmanager.com/gtag/js?id=${measurement}`;
    script.async = true;
    script.referrerPolicy = "no-referrer";
    document.head.append(script);
  }
}

function stored() {
  try { return localStorage.getItem(key); } catch { return null; }
}

function save() {
  try { localStorage.setItem(key,preference.checked ? "granted" : "denied"); } catch { /* Session only. */ }
  analytics(preference.checked);
}

async function checkUpdate() {
  try {
    const registration = await navigator.serviceWorker?.getRegistration();
    if (registration && navigator.onLine) await registration.update();
    status.textContent = registration ? "Studio files checked." : "Studio ready.";
  } catch { status.textContent = "Studio ready. Update check unavailable."; }
}

preference.checked = stored() === "granted";
preference.closest("label").hidden = !measurement;
settings.hidden = !measurement;
settings.addEventListener("click",() => boot.showModal());
boot.querySelector("form").addEventListener("submit",save);
if (document.referrer && new URL(document.referrer).origin === location.origin) analytics(preference.checked);
else { boot.showModal(); void checkUpdate(); }

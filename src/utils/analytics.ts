const CONSENT_KEY = 'studio-analytics-consent';
const MEASUREMENT_ID = (import.meta.env.VITE_GA_MEASUREMENT_ID || '').trim();

declare global {
  interface Window {
    dataLayer?: unknown[];
    gtag?: (...args: unknown[]) => void;
    __studioGaLoaded?: boolean;
  }
}

export function getAnalyticsConsent(): 'granted' | 'denied' | null {
  try {
    const val = localStorage.getItem(CONSENT_KEY);
    return val === 'granted' || val === 'denied' ? val : null;
  } catch {
    return null;
  }
}

export function loadGoogleAnalytics(): void {
  if (!MEASUREMENT_ID || !/^G-[A-Z0-9]+$/i.test(MEASUREMENT_ID)) return;
  if (typeof window === 'undefined' || window.__studioGaLoaded) return;
  window.__studioGaLoaded = true;
  window.dataLayer = window.dataLayer || [];
  window.gtag = function gtag(...args: unknown[]) {
    window.dataLayer!.push(args);
  };
  window.gtag('js', new Date());
  window.gtag('config', MEASUREMENT_ID, { anonymize_ip: true });
  const script = document.createElement('script');
  script.async = true;
  script.src = `https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(MEASUREMENT_ID)}`;
  document.head.appendChild(script);
}

export function saveAnalyticsConsent(choice: 'granted' | 'denied'): void {
  try {
    localStorage.setItem(CONSENT_KEY, choice);
  } catch {
    // Ignore storage errors in private browsing modes.
  }
  if (choice === 'granted') {
    loadGoogleAnalytics();
  }
}

export function initStoredAnalytics(): void {
  if (getAnalyticsConsent() === 'granted') {
    loadGoogleAnalytics();
  }
}

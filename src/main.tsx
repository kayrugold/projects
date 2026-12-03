import {StrictMode} from 'react';
import {createRoot} from 'react-dom/client';
import App from './App.tsx';
import { CommunityProvider } from './components/Community';
import './index.css';
import { registerSW } from 'virtual:pwa-register';
import { startWebsiteAnalytics } from './websiteAnalytics.mjs';

const setAnalyticsEligibility = import.meta.env.VITE_STUDIO_ANALYTICS === 'true' ? startWebsiteAnalytics() : undefined;

const updateSW = registerSW({
  onNeedRefresh() {
    if (confirm('New content available. Reload?')) {
      updateSW(true);
    }
  },
  onOfflineReady() {
    console.log('App ready to work offline');
  },
});

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <CommunityProvider onIdentityLoaded={setAnalyticsEligibility}><App /></CommunityProvider>
  </StrictMode>,
);

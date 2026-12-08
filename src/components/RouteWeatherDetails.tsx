import { ArrowLeft, ArrowUpRight, CloudSun, Map, Mic, Route } from 'lucide-react';
import { ContextDiscussion } from './Community';
import { RouteAtlasSupport } from './RouteAtlasSupport';

const demoUrl = 'https://route-weather.andy-596.workers.dev/';
const demoEmbedOrigin = 'https://andysdevstudio.pages.dev';
const playStoreUrl = 'https://play.google.com/store/apps/details?id=com.andysdevstudio.routeweather&hl=en_US';

const routerCommands = [
  ['Navigate to a destination', 'Navigate to Stockton', 'Take me to Stockton'],
  ['Open radar', 'Show radar', 'Open radar'],
  ['Change your view', 'Zoom out four times', 'Return to drive mode'],
  ['Show or hide forecast points', 'Toggle weather points'],
  ['Tune the CB', 'Channel 17', 'Switch to channel 19'],
  ['Start transmitting on the CB', 'Transmit', 'Key mic'],
] as const;


export function RouteWeatherDetails({ onGoHome }: { onGoHome: () => void }) {
  return <article className="studio-page route-weather-project">
    <section className="route-weather-demo" aria-labelledby="route-weather-title">
      <header>
        <div>
          <h1 id="route-weather-title">Route Atlas: GPS &amp; Weather</h1>
          <p>Live browser demo · Available now on Google Play</p>
        </div>
        <div className="studio-actions" style={{ margin: 0 }}>
          <a className="drafting-button" href={playStoreUrl} target="_blank" rel="noopener noreferrer">
            Get on Google Play · $9.99 <ArrowUpRight size={15} />
          </a>
          <a className="studio-button" href={demoUrl} target="_blank" rel="noopener noreferrer">
            Open demo in new tab <ArrowUpRight size={15} />
          </a>
          <button type="button" className="studio-button" onClick={() => document.getElementById("route-atlas-support")?.scrollIntoView({block:"start"})}>Support &amp; bug reports</button>
        </div>
      </header>
      {window.location.origin === demoEmbedOrigin
        ? <iframe src={demoUrl} title="Route Atlas: GPS & Weather live browser demo"
            allow="geolocation https://route-weather.andy-596.workers.dev" />
        : <p className="studio-footnote">Use Open demo in new tab to try Route Atlas from this preview.</p>}
      <p className="studio-footnote">Open Plan, enter a start and destination, and calculate a route. Select a forecast point along the route, or try Radar and Layers. Open the demo in a new tab to use its location or voice features.</p>
    </section>

    <section className="studio-welcome drafting-grid route-weather-intro" aria-labelledby="route-weather-intro">
      <div>
        <h2 id="route-weather-intro">See the weather you’ll drive into.</h2>
        <p>A forecast at either end can miss what’s happening along the way. Route Atlas: GPS &amp; Weather puts forecasts on your route at the times you expect to reach them, so you can see where conditions might change.</p>
        <div className="studio-tags"><span>Available on Google Play (Early Access)</span><span>$9.99 US · one-time purchase</span></div>
        <div className="studio-actions" style={{ marginTop: '14px' }}>
          <a className="drafting-button" href={playStoreUrl} target="_blank" rel="noopener noreferrer">
            Get on Google Play · $9.99 <ArrowUpRight size={15} />
          </a>
        </div>
      </div>
      <img src="/assets/route-weather.svg" alt="Route Atlas: GPS & Weather app icon" width="192" height="192" />
    </section>

    <section className="route-weather-features" aria-label="Route Atlas: GPS & Weather features">
      <div className="studio-panel">
        <CloudSun aria-hidden="true" />
        <h3>Forecasts along your route</h3>
        <p>Check precipitation, wind, visibility and temperature against your estimated arrival times.</p>
      </div>
      <div className="studio-panel">
        <Map aria-hidden="true" />
        <h3>Radar and road conditions</h3>
        <p>See radar and available state road reports. Enable live traffic when you need it.</p>
      </div>
      <div className="studio-panel">
        <Route aria-hidden="true" />
        <h3>GPS and spoken turns</h3>
        <p>Follow your position on the map and switch spoken directions on or off during a planned trip.</p>
      </div>
    </section>

    <section className="studio-panel" aria-labelledby="router-voice-guide">
      <h2 id="router-voice-guide" className="flex items-center gap-2"><Mic size={20} aria-hidden="true" /> Meet Router</h2>
      <p><strong>Router</strong> is your wake word. On Android, allow microphone access and turn on <strong>Hands-Free “Router”</strong> in the app menu. Say <strong>“Router”</strong> followed by what you want to do. You can also tap the mic and say the command directly. Some commands require a newer build.</p>
      <dl className="grid gap-3 sm:grid-cols-2">
        {routerCommands.map(([task, ...phrases]) => <div key={task} className="rounded-md border border-white/10 p-3">
          <dt className="font-semibold">{task}</dt>
          {phrases.map(phrase => <dd key={phrase}>“Router, {phrase.charAt(0).toLowerCase() + phrase.slice(1)}”</dd>)}
        </div>)}
      </dl>
      <p>For CB, both drivers need a connection, the same channel, and reception range that reaches each other. Say <strong>“Router, channel 17”</strong>, then <strong>“Router, transmit”</strong> when you’re ready to speak.</p>
    </section>

    <section className="studio-panel route-weather-video" aria-labelledby="route-weather-preview-video">
      <div className="route-weather-video-head">
        <div>
          <span className="studio-kicker">30-SECOND PREVIEW</span>
          <h3 id="route-weather-preview-video">See Route Atlas in action</h3>
        </div>
        <a className="studio-button" href="https://www.youtube.com/watch?v=JA3ckbB4Flg" target="_blank" rel="noopener noreferrer">
          Watch on YouTube <ArrowUpRight size={15} />
        </a>
      </div>
      <iframe
        src="https://www.youtube-nocookie.com/embed/JA3ckbB4Flg?rel=0"
        title="Route Atlas: GPS & Weather — Official App Preview"
        loading="lazy"
        allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
        referrerPolicy="strict-origin-when-cross-origin"
        allowFullScreen
      />
    </section>

    <section className="studio-panel">
      <h3>Before you head out</h3>
      <p>Use an address, town, live GPS, or map pin. Route Atlas uses standard driving and community OpenStreetMap data and does not guarantee commercial truck height, weight, hazmat, or bridge restrictions—always obey posted signs and verify with a dedicated commercial truck GPS.</p>
      <p>Live traffic, forecasts, and road reports depend on coverage and provider availability. Downloadable offline maps, offline routing, and offline neural voices keep core navigation working through dead zones.</p>
    </section>

    <section className="studio-panel">
      <h3>Independent app disclaimer &amp; official government sources</h3>
      <p><strong>Route Atlas: GPS &amp; Weather is an independent third-party application developed by Andy’s Dev Studio.</strong> It is not affiliated with, endorsed by, or representing NOAA, the National Weather Service (NWS), Caltrans, the Federal Highway Administration (FHWA), the National Interagency Fire Center (NIFC), or any government entity. Public government feeds are displayed as-is without modification—always verify critical alerts directly with the official agencies. As an early release, live DOT road-work and incident feeds are actively expanding across all continental US states, Canadian provinces, and Mexican districts, with official agency links updated as new feeds are added:</p>
      <ul>
        <li>Weather forecasts, radar &amp; alerts: <a href="https://www.weather.gov" target="_blank" rel="noopener noreferrer">National Weather Service (weather.gov)</a> &amp; <a href="https://www.noaa.gov" target="_blank" rel="noopener noreferrer">NOAA (noaa.gov)</a></li>
        <li>National state DOT &amp; toll directories: <a href="https://highways.fhwa.dot.gov/traffic-info" target="_blank" rel="noopener noreferrer">FHWA (highways.fhwa.dot.gov/traffic-info)</a> &amp; <a href="https://data.transportation.gov" target="_blank" rel="noopener noreferrer">data.transportation.gov</a></li>
        <li>Wildfire incidents &amp; perimeters: <a href="https://www.nifc.gov" target="_blank" rel="noopener noreferrer">NIFC (nifc.gov)</a></li>
        <li>Active state &amp; provincial DOT feeds (26 jurisdictions): <a href="https://algotraffic.com/" target="_blank" rel="noopener noreferrer">AL (ALGO)</a> · <a href="https://www.az511.gov/" target="_blank" rel="noopener noreferrer">AZ (AZ511)</a> · <a href="https://quickmap.dot.ca.gov/" target="_blank" rel="noopener noreferrer">CA (Caltrans QuickMap)</a> · <a href="https://deldot.gov/map/" target="_blank" rel="noopener noreferrer">DE (DelDOT)</a> · <a href="https://fl511.com/" target="_blank" rel="noopener noreferrer">FL (FL511)</a> · <a href="https://511.idaho.gov/" target="_blank" rel="noopener noreferrer">ID (511)</a> · <a href="https://511in.org/" target="_blank" rel="noopener noreferrer">IN (511)</a> · <a href="https://www.511ia.org/" target="_blank" rel="noopener noreferrer">IA (511)</a> · <a href="https://www.kandrive.gov/" target="_blank" rel="noopener noreferrer">KS (KanDrive)</a> · <a href="https://goky.ky.gov/" target="_blank" rel="noopener noreferrer">KY (GoKY)</a> · <a href="https://www.511la.org/" target="_blank" rel="noopener noreferrer">LA (511)</a> · <a href="https://chart.maryland.gov/" target="_blank" rel="noopener noreferrer">MD (CHART)</a> · <a href="https://511mn.org/" target="_blank" rel="noopener noreferrer">MN (511)</a> · <a href="https://www.mdottraffic.com/" target="_blank" rel="noopener noreferrer">MS (MDOT)</a> · <a href="https://traveler.modot.org/map/" target="_blank" rel="noopener noreferrer">MO (MoDOT)</a> · <a href="https://www.511nj.org/" target="_blank" rel="noopener noreferrer">NJ (511NJ)</a> · <a href="https://travel.dot.nd.gov/" target="_blank" rel="noopener noreferrer">ND (ND Roads)</a> · <a href="https://www.oktraffic.org/" target="_blank" rel="noopener noreferrer">OK (OK Traffic)</a> · <a href="https://www.tripcheck.com/" target="_blank" rel="noopener noreferrer">OR (TripCheck)</a> · <a href="https://www.sd511.org/" target="_blank" rel="noopener noreferrer">SD (511)</a> · <a href="https://smartway.tn.gov/traffic" target="_blank" rel="noopener noreferrer">TN (TDOT SmartWay)</a> · <a href="https://drivetexas.org/" target="_blank" rel="noopener noreferrer">TX (DriveTexas)</a> · <a href="https://wsdot.com/travel/real-time/roadconditions" target="_blank" rel="noopener noreferrer">WA (WSDOT)</a> · <a href="https://511wi.gov/" target="_blank" rel="noopener noreferrer">WI (511)</a> · <a href="https://www.drivebc.ca/" target="_blank" rel="noopener noreferrer">BC (DriveBC)</a> · <a href="https://www.quebec511.info/" target="_blank" rel="noopener noreferrer">QC (Québec 511)</a></li>
        <li>Mexico federal portals: <a href="https://www.gob.mx/capufe" target="_blank" rel="noopener noreferrer">CAPUFE (gob.mx/capufe)</a> &amp; <a href="https://www.gob.mx/sct" target="_blank" rel="noopener noreferrer">SICT (gob.mx/sct)</a></li>
      </ul>
      <p><strong>Privacy &amp; permissions:</strong> Route Atlas has its own dedicated <a href={demoUrl + 'route-weather-privacy.html'} target="_blank" rel="noopener noreferrer">Privacy Policy &amp; Disclaimers</a> (separate from Andy’s Dev Studio’s offline-only apps) explaining exactly why GPS location, microphone, and network access are used. We do not sell user data or run ad trackers.</p>
    </section>

    <RouteAtlasSupport />
    <footer className="studio-actions">
      <button className="studio-button" onClick={onGoHome}><ArrowLeft size={15} /> The Field Desk</button>
      <a className="studio-button" href="#route-weather-demo-and-feedback">The Chronicles</a>
      <a className="studio-button" href="#rookery">Support &amp; community</a>
      <a className="studio-button" href={demoUrl + 'route-weather-privacy.html'} target="_blank" rel="noopener noreferrer">Privacy policy</a>
      <a className="studio-button" href="https://github.com/kayrugold/route-weather/archive/refs/tags/v0.21.zip">Download GPLv3 source</a>
    </footer>
    <ContextDiscussion scope="Route Weather" title="Route Atlas: GPS & Weather" />
  </article>;
}

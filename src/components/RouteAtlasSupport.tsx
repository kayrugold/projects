import { useState } from 'react';
import { Bug, Lightbulb, Mail, MessageSquare, ClipboardList } from 'lucide-react';

export function RouteAtlasSupport() {
  const [kind, setKind] = useState('Bug report');
  const [version, setVersion] = useState('');
  const [device, setDevice] = useState('');
  const [description, setDescription] = useState('');
  const [notice, setNotice] = useState('');
  const report = () => ['Project: Route Atlas: GPS & Weather', 'Type: '+kind, 'Version: '+(version.trim() || 'Not specified'), 'Device: '+(device.trim() || 'Not specified'), '', description.trim()].join('\n');
  return <section id="route-atlas-support" className="studio-panel" aria-labelledby="route-atlas-support-title">
    <span className="studio-kicker">THE ROOKERY · PRODUCT SUPPORT</span>
    <h2 id="route-atlas-support-title">Route Atlas Support</h2>
    <p>Built by a driver. Improved by its community.</p>
    <div className="studio-actions">
      <button type="button" className="studio-button" aria-pressed={kind==='Bug report'} onClick={()=>{setKind('Bug report');setNotice('');}}><Bug size={16}/> Report a bug</button>
      <button type="button" className="studio-button" aria-pressed={kind==='Feature request'} onClick={()=>{setKind('Feature request');setNotice('');}}><Lightbulb size={16}/> Suggest a feature</button>
      <a className="studio-button" href="#rookery"><ClipboardList size={16}/> Community &amp; bug tracker</a>
      <a className="studio-button" href="https://discord.gg/nXtrdRYWfH" target="_blank" rel="noopener noreferrer"><MessageSquare size={16}/> Join the studio Discord</a>
    </div>
    <form className="studio-report community-compose" onSubmit={e=>{e.preventDefault();if(!description.trim())return;window.location.href='mailto:andys.dev.studio@gmail.com?subject='+encodeURIComponent('[Route Atlas] '+kind)+'&body='+encodeURIComponent(report());setNotice('Review and send the draft in your email app. Nothing has been submitted yet.');}}>
      <h3>{kind}</h3>
      <p>No community membership is required to prepare a private email report. Public discussions and bug tracking use your existing studio identity. Discord membership is separate; follow the server’s verification instructions when joining.</p>
      <div className="studio-two-column">
        <label>App version (optional)<input value={version} maxLength={40} onChange={e=>setVersion(e.target.value)} placeholder="e.g. 0.40"/></label>
        <label>Device (optional)<input value={device} maxLength={100} onChange={e=>setDevice(e.target.value)} placeholder="e.g. Galaxy Note 20"/></label>
      </div>
      <label>{kind==='Bug report'?'What happened?':'What would you like added?'}<textarea required rows={5} maxLength={3000} value={description} onChange={e=>setDescription(e.target.value)} placeholder={kind==='Bug report'?'Steps to reproduce, expected result, actual result':'Describe your idea and how it would help.'}/></label>
      <p className="studio-footnote">Do not include passwords, promo codes, home addresses or precise location. Report only when safely parked. For immediate road hazards, use official sources.</p>
      <div className="studio-actions">
        <button className="drafting-button" disabled={!description.trim()} type="submit"><Mail size={16}/> Open email draft</button>
        <button className="studio-button" disabled={!description.trim()} type="button" onClick={async()=>{try{await navigator.clipboard.writeText(report());setNotice('Report copied. Paste into a private message or email.');}catch{setNotice('Clipboard unavailable. Use the email draft instead.');}}}>Copy report</button>
      </div>
      <p role="status">{notice}</p>
    </form>
    <h3>Known issues &amp; development</h3>
    <p><strong>v0.40 — Set Dest without an active route:</strong> A fix is pending. Try planning the trip through the Plan Trip menu instead. Verify your route before driving.</p>
    <p><strong>International offline maps:</strong> International pilot downloads are being tested on Android. Offline map display and routing are not yet verified; international coverage is not part of the current public release.</p>
  </section>;
}

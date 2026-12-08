import { useEffect, useRef, useState } from 'react';
import { communityRequest, type Configuration } from '../utils/community';
import './community.css';
import { Bug, Lightbulb, Mail, MessageSquare, ClipboardList } from 'lucide-react';

export function RouteAtlasSupport() {
  const [kind, setKind] = useState('Bug report');
  const [version, setVersion] = useState('');
  const [device, setDevice] = useState('');
  const [description, setDescription] = useState('');
  const [notice, setNotice] = useState('');
  const [config,setConfig]=useState<Configuration|null>(null);
  const [token,setToken]=useState('');
  const [attempt,setAttempt]=useState(0);
  const [busy,setBusy]=useState(false);
  const widget=useRef<HTMLDivElement>(null);
  useEffect(()=>{communityRequest('config').then(setConfig).catch(()=>{});},[]);
  useEffect(()=>{
    if(!config?.supportReady||!config.siteKey)return;
    let cancelled=false,id:string|undefined;
    const render=()=>{const api=(window as any).turnstile;if(cancelled||id||!api||!widget.current)return;id=api.render(widget.current,{sitekey:config.siteKey,action:'support-submit',callback:setToken,'expired-callback':()=>setToken(''),'error-callback':()=>{setToken('');setNotice('Human check unavailable. You can still use email.');}});};
    let script=document.querySelector<HTMLScriptElement>('script[data-community-turnstile]');
    if(!script&&!(window as any).turnstile){script=document.createElement('script');script.src='https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';script.dataset.communityTurnstile='true';script.async=true;document.head.appendChild(script);}
    script?.addEventListener('load',render);render();
    return()=>{cancelled=true;script?.removeEventListener('load',render);if(id)(window as any).turnstile?.remove(id);};
  },[config,attempt]);
  async function submit(){
    if(busy||!token||description.trim().length<10)return;
    setBusy(true);setNotice('');
    try{
      const r=await fetch('/api/community/support-submit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({kind,version:version.trim(),device:device.trim(),description:description.trim(),token}),signal:AbortSignal.timeout(20000)});
      const result=await r.json();
      if(!r.ok||!result.id)throw Error(result.error||'Report could not be submitted.');
      setNotice('Report received. Reference: '+result.id);setDescription('');
    }catch(e){setNotice((e as Error).message+' You can retry or use email.');}
    finally{setBusy(false);setToken('');setAttempt(v=>v+1);}
  }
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
    <form className="studio-report community-compose route-atlas-support-form" onSubmit={e=>{e.preventDefault();void submit();}}>
      {/* Email remains available if the private inbox is unavailable. */}

      <h3>{kind}</h3>
      <p>You can send a private report without a studio account. If you want a reply, use the email option.</p>
      {config?.supportReady && <p className="studio-footnote">The studio moderator can read the report text and any app version or device you provide. The site records submission time and status, and Cloudflare processes network information for spam prevention. The daily studio briefing receives only counts. To request deletion, email the studio with the reference shown after submission. <a className="studio-text-link" href="/privacy.html#website-support">Support privacy details</a></p>}
      <div className="studio-two-column">
        <label>App version (optional)<input value={version} maxLength={40} onChange={e=>setVersion(e.target.value)} placeholder="e.g. 0.40"/></label>
        <label>Device (optional)<input value={device} maxLength={100} onChange={e=>setDevice(e.target.value)} placeholder="e.g. Galaxy Note 20"/></label>
      </div>
      <label>{kind==='Bug report'?'What happened?':'What would you like added?'}<textarea required rows={5} maxLength={3000} value={description} onChange={e=>setDescription(e.target.value)} placeholder={kind==='Bug report'?'Steps to reproduce, expected result, actual result':'Describe your idea and how it would help.'}/></label>
      <p className="studio-footnote">Do not include passwords, promo codes, home addresses or precise location. Report only when safely parked. For immediate road hazards, use official sources.</p>
      {config?.supportReady&&<div ref={widget}/>}
      <div className="studio-actions">
        {config?.supportReady&&<button className="drafting-button" disabled={busy||!token||description.trim().length<10} type="submit">{busy?'Submitting…':'Submit private report'}</button>}
        <button className="studio-button" disabled={busy||!description.trim()} type="button" onClick={()=>{window.location.href='mailto:andys.dev.studio@gmail.com?subject='+encodeURIComponent('[Route Atlas] '+kind)+'&body='+encodeURIComponent(report());setNotice('Review and send the draft in your email app. Nothing has been submitted yet.');}}><Mail size={16}/> Open email draft</button>
        <button className="studio-button" disabled={!description.trim()} type="button" onClick={async()=>{try{await navigator.clipboard.writeText(report());setNotice('Report copied. Paste into a private message or email.');}catch{setNotice('Clipboard unavailable. Use the email draft instead.');}}}>Copy report</button>
      </div>
      <p role="status">{notice}</p>
    </form>
    <h3>Known issues &amp; development</h3>
    <p><strong>v0.40 — Set Dest without an active route:</strong> A fix is pending. Try planning the trip through the Plan Trip menu instead. Verify your route before driving.</p>
    <p><strong>International offline maps:</strong> International pilot downloads are being tested on Android. Offline map display and routing are not yet verified; international coverage is not part of the current public release.</p>
  </section>;
}

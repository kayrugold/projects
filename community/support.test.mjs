import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';
import { canonical, handleCommunity, hex } from './api.mjs';
import { localDatabase } from './local.mjs';

const origin = 'https://studio.example';
const summaryToken = 'a'.repeat(64);
const encoder = new TextEncoder();

async function member(db) {
  const pair = await crypto.subtle.generateKey({ name: 'ECDSA', namedCurve: 'P-256' }, true, ['sign', 'verify']);
  const spki = await crypto.subtle.exportKey('spki', pair.publicKey);
  const id = hex(await crypto.subtle.digest('SHA-256', spki));
  const key = Buffer.from(spki).toString('base64');
  await db.prepare('INSERT INTO members(id,public_key,created) VALUES(?,?,?)').bind(id, key, Date.now()).run();
  return { id, key, privateKey: pair.privateKey };
}

async function request(path, body, identity, host = origin) {
  const url = new URL('/api/community/' + path, host);
  if (body === undefined) return new Request(url);
  const raw = JSON.stringify(body);
  const headers = { 'Content-Type': 'application/json', Origin: origin, 'CF-Connecting-IP': '192.0.2.10' };
  if (identity) {
    const time = String(Date.now());
    const nonce = crypto.randomUUID();
    const signature = await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, identity.privateKey, encoder.encode(canonical('POST', url.pathname, time, nonce, raw)));
    Object.assign(headers, {
      'x-studio-key': identity.key,
      'x-studio-signature': Buffer.from(signature).toString('base64'),
      'x-studio-time': time,
      'x-studio-nonce': nonce,
    });
  }
  return new Request(url, { method: 'POST', headers, body: raw });
}

test('private intake, moderator access and aggregate-only briefing', async t => {
  const DB = await localDatabase();
  t.after(() => DB.close());
  const moderator = await member(DB);
  const customer = await member(DB);
  const env = {
    DB, SITE_ORIGIN: origin, MODERATOR_KEY_ID: moderator.id,
    TURNSTILE_SITE_KEY: 'test-site', TURNSTILE_SECRET: 'test-secret', ABUSE_SALT: 'test-salt',
    SUPPORT_SUMMARY_TOKEN: summaryToken,
  };
  const call = async (...args) => handleCommunity(await request(...args), env);
  const report = { kind: 'Bug report', description: 'Synthetic private report', token: 'single-use-token' };
  const disabled = await (await call('config')).json();
  assert.equal(disabled.supportReady, false);
  assert.equal(disabled.supportInboxReady, true);
  assert.equal((await call('support-submit', report)).status, 503);
  env.SUPPORT_INTAKE_ENABLED = 'true';
  // A whitespace-only intake setting must keep the form disabled.
  const siteKey = env.TURNSTILE_SITE_KEY;
  env.TURNSTILE_SITE_KEY = ' ';
  const missingSiteKey = await (await call('config')).json();
  assert.equal(missingSiteKey.supportReady, false);
  assert.equal(missingSiteKey.supportInboxReady, true);
  assert.equal((await call('support-submit', report)).status, 503);
  env.TURNSTILE_SITE_KEY = siteKey;
  assert.equal((await (await call('config')).json()).supportReady, true);
  const unavailableDB = { ...env, DB: { prepare() { throw new Error('Database unavailable'); } } };
  const configResponse = await handleCommunity(await request('config'), unavailableDB);
  assert.equal(configResponse.status, 200);
  assert.equal((await configResponse.json()).supportReady, false);
  assert.equal((await call('support-submit', report, null, 'https://preview.example')).status, 404);

  let redeemed = false;
  t.mock.method(globalThis, 'fetch', async (_url, options) => {
    if (options.body.get('response') !== report.token || redeemed) return Response.json({ success: false });
    redeemed = true;
    return Response.json({ success: true, hostname: 'studio.example', action: 'support-submit' });
  });
  assert.equal((await call('support-submit', { ...report, token: 'invalid' })).status, 403);
  const receipt = await call('support-submit', report);
  assert.equal(receipt.status, 201);
  const { id } = await receipt.json();
  assert.ok(id);
  assert.equal((await call('support-submit', report)).status, 403);
  assert.equal((await call('support-desk')).status, 404);
  assert.equal((await call('support-desk', {})).status, 401);
  assert.equal((await call('support-desk', {}, customer)).status, 403);
  assert.equal((await call('support-status', { id, status: 'closed' }, customer)).status, 403);
  assert.deepEqual(await (await call('entries?kind=bug')).json(), { entries: [] });
  const inbox = await call('support-desk', {}, moderator);
  assert.equal(inbox.headers.get('Cache-Control'), 'no-store');
  assert.equal((await inbox.json()).reports[0].description, report.description);
  assert.equal((await call('support-status', { id, status: 'closed' }, moderator)).status, 200);

  const savedRequest = await request('support-desk', {}, moderator);
  assert.equal((await handleCommunity(savedRequest.clone(), env)).status, 200);
  assert.equal((await handleCommunity(savedRequest, env)).status, 409);

  const summary = token => handleCommunity(new Request(origin + '/api/community/support-summary', {
    headers: { Authorization: 'Bearer ' + token },
  }), env);
  assert.equal((await summary('b'.repeat(64))).status, 401);
  const response = await summary(summaryToken);
  assert.equal(response.headers.get('Cache-Control'), 'no-store');
  assert.deepEqual(await response.json(), {
    newLast24Hours: 1,
    counts: { open: 0, investigating: 0, planned: 0, fixed: 0, closed: 1 },
  });
});

test('support migration is repeatable and preserves existing community identity and posts', t => {
  const db = new DatabaseSync(':memory:');
  t.after(() => db.close());
  db.exec(readFileSync(new URL('./schema.sql', import.meta.url), 'utf8'));
  db.exec('DROP TABLE support_reports');
  db.prepare('INSERT INTO members(id,public_key,created) VALUES(?,?,?)').run('member', 'public-key', 1);
  db.prepare('INSERT INTO entries(id,kind,project,title,body,author,created) VALUES(?,?,?,?,?,?,?)')
    .run('post', 'forum', 'Studio', 'Title', 'Existing post', 'member', 2);

  const sql = readFileSync(new URL('./support-inbox.sql', import.meta.url), 'utf8');
  db.exec(sql);
  db.exec(sql);
  assert.equal(db.prepare("SELECT public_key FROM members WHERE id='member'").get().public_key, 'public-key');
  assert.equal(db.prepare("SELECT body FROM community_entries WHERE id='post'").get().body, 'Existing post');
  assert.equal(db.prepare("SELECT name FROM sqlite_master WHERE type='index' AND name='support_reports_created'").get().name, 'support_reports_created');
  assert.equal(db.prepare('SELECT COUNT(*) AS total FROM support_reports').get().total, 0);
});

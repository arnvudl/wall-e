/* Pages (hash router), navigation and the Romo/WALL-E conversation. dashboard.js keeps the controls; it calls
   WallEUI.onState(state) after every state read. No polling here. */
(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  const ROUTES = ['cellule', 'journal', 'reglages/motion', 'reglages/grasp', 'reglages/recognition', 'reglages/model', 'reglages/performance', 'romo', 'vision'];
  const TITLES = {cellule: 'Cellule', journal: 'Journal', reglages: 'Réglages', romo: 'Romo', vision: 'Vision'};

  const current = () => {
    const raw = (location.hash.replace(/^#\/?/, '') || 'cellule').replace(/\/$/, '');
    if (raw === 'reglages') return 'reglages/motion';
    return ROUTES.includes(raw) ? raw : 'cellule';
  };
  const matches = (pattern, route) => pattern === route || (pattern.endsWith('/*') && route.startsWith(pattern.slice(0, -1)));

  function apply() {
    const route = current(), family = route.split('/')[0];
    document.querySelectorAll('[data-route]').forEach(el => { el.hidden = !el.dataset.route.split(' ').some(p => matches(p, route)); });
    document.querySelectorAll('[data-nav]').forEach(a => { const on = a.dataset.nav === family; a.classList.toggle('active', on); if (on) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
    document.querySelectorAll('[data-sub]').forEach(a => { const on = a.dataset.sub === route; a.classList.toggle('active', on); a.setAttribute('aria-selected', String(on)); a.setAttribute('role', 'tab'); });
    document.title = `${TITLES[family]} · SO-101 · WALL-E`;
    if (family === 'journal') { scrollChat(true); }
    const main = document.querySelector('main'); if (main) main.scrollTop = 0;
  }
  window.addEventListener('hashchange', apply);

  // --- the conversation ---------------------------------------------------------------------------------------------
  // The server keeps the journal (numbered, 500 messages, one `session` per start or « Effacer »). We ask only for what
  // we have not seen (`since`), and only while this page is shown: nothing is fetched on the other pages.
  const NAMES = {romo: 'Romo', walle: 'WALL-E', system: ''};
  const open = new Set();
  let session = null, next = 0, pulling = false, count = 0;
  const chat = () => $('chat');
  const atBottom = () => { const c = chat(); return c.scrollHeight - c.scrollTop - c.clientHeight < 80; };
  function scrollChat(force) { const c = chat(); if (c && (force || atBottom())) c.scrollTop = c.scrollHeight; }

  function bubble(m) {
    const row = document.createElement('div'); row.className = `msg ${m.speaker} ${m.kind}`;
    if (m.speaker !== 'system') {
      const who = document.createElement('span'); who.className = 'avatar'; who.setAttribute('aria-hidden', 'true'); who.textContent = m.speaker === 'romo' ? 'R' : 'W'; row.append(who);
    }
    const body = document.createElement('div'); body.className = 'bubble';
    if (NAMES[m.speaker]) { const n = document.createElement('b'); n.textContent = NAMES[m.speaker]; body.append(n); }
    const text = document.createElement('p'); text.textContent = m.text; body.append(text);
    const meta = document.createElement('span'); meta.className = 'meta'; meta.textContent = m.time; body.append(meta);
    if (m.kind === 'wire') {                  // tap a bubble to see the message exactly as it travelled (kept by message number)
      row.tabIndex = 0; row.setAttribute('role', 'button'); row.setAttribute('aria-expanded', 'false');
      const raw = document.createElement('code'); raw.className = 'raw'; raw.textContent = m.raw; raw.hidden = true; body.append(raw);
      const toggle = () => { open.has(m.n) ? open.delete(m.n) : open.add(m.n); raw.hidden = !open.has(m.n); row.setAttribute('aria-expanded', String(open.has(m.n))); };
      row.onclick = toggle; row.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(); } };
    }
    row.append(body); return row;
  }
  function empty(c) { const p = document.createElement('p'); p.className = 'chat-empty'; p.textContent = 'Aucun message pour le moment. Romo et WALL-E parleront ici.'; c.replaceChildren(p); count = 0; }
  function reset() { session = null; next = 0; open.clear(); empty(chat()); }

  async function pull(again) {
    if (pulling || document.hidden || !window.WallEChat) return;
    pulling = true;
    try {
      const response = await fetch('/api/journal?since=' + next, {cache: 'no-store'});
      if (!response.ok) return;
      const data = await response.json(), c = chat();
      if (session !== null && data.session !== session) { reset(); session = data.session; pulling = false; return pull(true); }   // new session: start again from 0
      session = data.session;
      if (data.lines.length) {
        const stick = atBottom() || count === 0;
        if (count === 0) c.replaceChildren();
        for (const line of data.lines) { c.append(bubble(Object.freeze({...window.WallEChat.parseLine(line.text), n: line.n}))); count++; }
        while (count > window.WallEChat.MAX_MESSAGES) { c.removeChild(c.firstChild); count--; }
        if (stick) scrollChat(true); else $('chatBottom').hidden = false;
      } else if (count === 0 && !c.firstChild) empty(c);
      next = data.next;
    } catch (error) { /* page and cell reconnect on their own: try again at the next state read */ }
    finally { pulling = false; }
  }
  const onJournal = () => current() === 'journal';
  document.addEventListener('DOMContentLoaded', () => { chat().addEventListener('scroll', () => { $('chatBottom').hidden = atBottom(); }, {passive: true}); $('chatBottom').onclick = () => scrollChat(true); });

  // The bar's one-line message says the same thing as the conversation: « Je voudrais une étoile. », not the raw frame.
  const say = state => { const last = state.log && state.log[state.log.length - 1]; if (last && window.WallEChat) $('msg').textContent = window.WallEChat.parseLine(last).text; };
  window.WallEUI = Object.freeze({onState(state) { say(state); if (onJournal()) pull(); }, route: current});
  window.addEventListener('hashchange', () => { if (onJournal()) pull(); });
  apply();
  if (onJournal()) pull();
})();

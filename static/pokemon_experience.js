/* =========================================================
   POKÉDEX FAN EXPERIENCE
   Recursos sem assets externos: sons via WebAudio, vibração,
   efeitos 3D, temas, progresso e controles flutuantes.
   ========================================================= */
(function(){
  'use strict';

  const LS_SOUND = 'dex_sound_enabled';
  const LS_THEME = 'dex_theme';
  let audioCtx = null;

  function getAudioCtx(){
    if(!audioCtx){
      const AC = window.AudioContext || window.webkitAudioContext;
      if(AC) audioCtx = new AC();
    }
    return audioCtx;
  }

  function soundEnabled(){
    return localStorage.getItem(LS_SOUND) === '1';
  }

  function playTone(freq=440, duration=0.08, type='square', gain=0.035){
    if(!soundEnabled()) return;
    const ctx = getAudioCtx();
    if(!ctx) return;
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = type;
    osc.frequency.value = freq;
    g.gain.value = gain;
    osc.connect(g);
    g.connect(ctx.destination);
    const now = ctx.currentTime;
    g.gain.setValueAtTime(0.0001, now);
    g.gain.exponentialRampToValueAtTime(gain, now + 0.01);
    g.gain.exponentialRampToValueAtTime(0.0001, now + duration);
    osc.start(now);
    osc.stop(now + duration + 0.02);
  }

  function dexSound(kind){
    if(kind === 'open') { playTone(660, .07, 'square'); setTimeout(()=>playTone(880,.08,'square'),70); }
    else if(kind === 'collect') { playTone(523,.06,'triangle'); setTimeout(()=>playTone(784,.08,'triangle'),60); setTimeout(()=>playTone(1046,.09,'triangle'),125); }
    else if(kind === 'remove') { playTone(220,.08,'sawtooth'); setTimeout(()=>playTone(165,.08,'sawtooth'),70); }
    else if(kind === 'scan') { playTone(980,.04,'square'); setTimeout(()=>playTone(1220,.04,'square'),55); setTimeout(()=>playTone(760,.06,'square'),110); }
    else { playTone(520,.045,'square',.018); }
  }

  window.dexSound = dexSound;

  function vibrate(ms=12){
    if(navigator.vibrate) navigator.vibrate(ms);
  }

  function installProgressBar(){
    if(document.getElementById('dex-scroll-progress')) return;
    const bar = document.createElement('div');
    bar.id = 'dex-scroll-progress';
    document.body.appendChild(bar);
    const update = () => {
      const doc = document.documentElement;
      const max = Math.max(1, doc.scrollHeight - doc.clientHeight);
      const pct = Math.min(100, Math.max(0, (doc.scrollTop / max) * 100));
      bar.style.width = pct + '%';
    };
    document.addEventListener('scroll', update, {passive:true});
    update();
  }

  function installFloatingTools(){
    if(document.querySelector('.dex-floating-tools')) return;
    const wrap = document.createElement('div');
    wrap.className = 'dex-floating-tools';
    wrap.innerHTML = `
      <button class="dex-float-btn" id="dexThemeBtn" title="Temas"><i class="fas fa-palette"></i></button>
      <button class="dex-float-btn ${soundEnabled() ? '' : 'is-muted'}" id="dexSoundBtn" title="Som da Pokédex"><i class="fas fa-volume-up"></i></button>
      <button class="dex-float-btn" id="dexTopBtn" title="Voltar ao topo"><i class="fas fa-arrow-up"></i></button>
    `;
    document.body.appendChild(wrap);

    const panel = document.createElement('div');
    panel.className = 'dex-theme-panel';
    panel.innerHTML = `
      <h3>Temas da Pokédex</h3>
      <div class="dex-theme-grid">
        <button class="dex-theme-choice" data-theme="default">Clássico</button>
        <button class="dex-theme-choice" data-theme="electric">Elétrico</button>
        <button class="dex-theme-choice" data-theme="fire">Fogo</button>
        <button class="dex-theme-choice" data-theme="water">Água</button>
        <button class="dex-theme-choice" data-theme="rocket">Rocket</button>
      </div>
    `;
    document.body.appendChild(panel);

    document.getElementById('dexTopBtn').addEventListener('click', () => {
      dexSound('open'); vibrate(10); window.scrollTo({top:0, behavior:'smooth'});
    });
    document.getElementById('dexSoundBtn').addEventListener('click', e => {
      const next = !soundEnabled();
      localStorage.setItem(LS_SOUND, next ? '1' : '0');
      e.currentTarget.classList.toggle('is-muted', !next);
      if(next) { getAudioCtx(); dexSound('collect'); }
    });
    document.getElementById('dexThemeBtn').addEventListener('click', () => {
      panel.classList.toggle('open'); dexSound('open'); vibrate(8);
    });
    panel.addEventListener('click', e => {
      const btn = e.target.closest('[data-theme]');
      if(!btn) return;
      applyTheme(btn.dataset.theme);
      localStorage.setItem(LS_THEME, btn.dataset.theme);
      panel.classList.remove('open');
      dexSound('collect'); vibrate(16);
    });
  }

  function applyTheme(theme){
    document.body.classList.remove('dex-theme-electric','dex-theme-fire','dex-theme-water','dex-theme-rocket');
    if(theme && theme !== 'default') document.body.classList.add('dex-theme-' + theme);
  }

  function enhanceCards(){
    const selector = '.card-item, .mini-card, .wish-card, .album-card-inner';
    document.querySelectorAll(selector).forEach(card => {
      if(card.dataset.dexEnhanced) return;
      card.dataset.dexEnhanced = '1';
      card.addEventListener('pointermove', e => {
        if(window.matchMedia('(max-width: 800px)').matches) return;
        const r = card.getBoundingClientRect();
        const x = (e.clientX - r.left) / r.width - .5;
        const y = (e.clientY - r.top) / r.height - .5;
        card.style.transform = `perspective(900px) rotateY(${x*8}deg) rotateX(${-y*8}deg) translateY(-4px)`;
      });
      card.addEventListener('pointerleave', () => { card.style.transform = ''; });
      card.addEventListener('click', () => { dexSound('open'); vibrate(12); });
    });
  }

  function classifyRarities(){
    document.querySelectorAll('[data-rarity]').forEach(el => {
      const r = (el.dataset.rarity || '').toLowerCase();
      if(r.includes('secret') || r.includes('rainbow')) el.classList.add('dex-rarity-secret');
      else if(r.includes('ultra') || r.includes('rare holo') || r.includes('illustration')) el.classList.add('dex-rarity-ultra');
      else if(r.includes('rare')) el.classList.add('dex-rarity-rare');
      else el.classList.add('dex-rarity-common');
    });
  }

  function bindGlobalClicks(){
    document.addEventListener('click', e => {
      const collect = e.target.closest('[data-dex-sound="collect"], .btn-collect, .btnTenho, .collect-btn');
      const scan = e.target.closest('[data-dex-sound="scan"], .btn-scan');
      const nav = e.target.closest('.nav-link, .btn-dex, .btn-ver-set, .album-btn');
      if(collect){ dexSound('collect'); vibrate(18); }
      else if(scan){ dexSound('scan'); vibrate(20); }
      else if(nav){ dexSound('open'); vibrate(8); }
    }, {capture:true});
  }

  function observeDynamicContent(){
    const mo = new MutationObserver(() => { enhanceCards(); classifyRarities(); });
    mo.observe(document.body, {childList:true, subtree:true});
  }

  document.addEventListener('DOMContentLoaded', () => {
    applyTheme(localStorage.getItem(LS_THEME) || 'default');
    installProgressBar();
    installFloatingTools();
    enhanceCards();
    classifyRarities();
    bindGlobalClicks();
    observeDynamicContent();
  });
})();

(function(){
  const APP = 'MinhaPokedexTCG';
  const K = {
    USER: APP + ':usuario',
    CARDS: APP + ':cartas',
    QUEUE: APP + ':filaSync',
    API_CACHE: APP + ':apiCache:',
    ONLINE_HINT: APP + ':onlineHint'
  };

  function read(key, fallback){ try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch(e){ return fallback; } }
  function write(key, value){ localStorage.setItem(key, JSON.stringify(value)); }
  function getCards(){ return read(K.CARDS, []); }
  function setCards(cards){ write(K.CARDS, cards); }
  function getQueue(){ return read(K.QUEUE, []); }
  function setQueue(q){ write(K.QUEUE, q); }
  function cacheKey(url){ return K.API_CACHE + url; }
  function online(){ return navigator.onLine; }

  window.PokedexOffline = {
    read, write,
    usuario(){ return read(K.USER, null); },
    setUsuario(u){ write(K.USER, u); },
    getCards, setCards,
    getQueue, setQueue,
    isOnline: online,
    async syncNow(){ return syncNow(); }
  };

  async function bootstrap(){
    if (!online()) return;
    try {
      const r = await fetch('/api/offline/bootstrap', {cache:'no-store'});
      if (!r.ok) return;
      const data = await r.json();
      if (data.ok) {
        write(K.USER, data.usuario);
        setCards(data.cartas || []);
      }
    } catch(e) {}
  }

  async function syncNow(){
    if (!online()) return false;
    const fila = getQueue();
    if (!fila.length) return true;
    try {
      const r = await fetch('/api/offline/sync', {
        method:'POST',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({acoes:fila})
      });
      const data = await r.json();
      if (data.ok) {
        setQueue([]);
        window.showToast && showToast('Cartas sincronizadas com o servidor.', 'success');
        return true;
      }
    } catch(e) {}
    return false;
  }

  const originalFetch = window.fetch.bind(window);
  window.fetch = async function(input, init){
    const url = typeof input === 'string' ? input : input.url;
    const method = (init && init.method ? init.method : (typeof input !== 'string' && input.method) || 'GET').toUpperCase();

    if (method === 'POST' && url.includes('/api/colecionar')) {
      try {
        const resp = await originalFetch(input, init);
        const clone = resp.clone();
        clone.json().then(data => updateLocalCard(init, data)).catch(()=>{});
        return resp;
      } catch(e) {
        const data = JSON.parse(init.body || '{}');
        const cards = getCards();
        const idx = cards.findIndex(c => c.card_id === data.card_id);
        let status;
        if (idx >= 0) {
          cards.splice(idx, 1);
          status = 'removida';
        } else {
          cards.push({card_id:data.card_id, set_id:data.set_id, coletada_em:new Date().toISOString()});
          status = 'coletada';
        }
        setCards(cards);
        const fila = getQueue();
        fila.push({card_id:data.card_id, set_id:data.set_id, status, feito_em:new Date().toISOString()});
        setQueue(fila);
        return new Response(JSON.stringify({status, offline:true}), {headers:{'Content-Type':'application/json'}});
      }
    }

    if (method === 'GET') {
      try {
        const resp = await originalFetch(input, init);
        if (resp.ok && (url.includes('/api/tcg/') || url.includes('api.pokemontcg.io') || url.includes('api.tcgdex.net') || url.includes('/api/stats') || url.includes('/api/minhas-cartas/'))) {
          const clone = resp.clone();
          clone.text().then(t => localStorage.setItem(cacheKey(url), t)).catch(()=>{});
        }
        return resp;
      } catch(e) {
        if (url.includes('/api/stats')) {
          const cards = getCards();
          const porSet = {};
          cards.forEach(c => porSet[c.set_id] = (porSet[c.set_id] || 0) + 1);
          return new Response(JSON.stringify({total:cards.length, por_set:Object.entries(porSet).map(([set_id,qtd])=>({set_id,qtd}))}), {headers:{'Content-Type':'application/json'}});
        }
        if (url.includes('/api/minhas-cartas/')) {
          const setId = url.split('/').pop();
          const coletadas = getCards().filter(c => c.set_id === setId).map(c => c.card_id);
          return new Response(JSON.stringify({coletadas}), {headers:{'Content-Type':'application/json'}});
        }
        const cached = localStorage.getItem(cacheKey(url));
        if (cached) return new Response(cached, {headers:{'Content-Type':'application/json'}});
        throw e;
      }
    }
    return originalFetch(input, init);
  };

  function updateLocalCard(init, responseData){
    try {
      const data = JSON.parse(init.body || '{}');
      if (!data.card_id || !data.set_id || !responseData.status) return;
      let cards = getCards().filter(c => c.card_id !== data.card_id);
      if (responseData.status === 'coletada') cards.push({card_id:data.card_id, set_id:data.set_id, coletada_em:new Date().toISOString()});
      setCards(cards);
    } catch(e) {}
  }

  function badge(){
    const el = document.createElement('div');
    el.id = 'offline-badge';
    el.style.cssText = 'position:fixed;left:12px;bottom:12px;z-index:99999;padding:8px 12px;border-radius:999px;font:800 12px Arial;background:#101820;color:#ffd166;border:1px solid rgba(255,209,102,.45);box-shadow:0 8px 24px rgba(0,0,0,.35);display:none';
    document.body.appendChild(el);
    function render(){
      const q = getQueue().length;
      el.style.display = (!online() || q) ? 'block' : 'none';
      el.textContent = !online() ? `Modo offline${q ? ' · '+q+' pendente(s)' : ''}` : `${q} ação(ões) para sincronizar`;
    }
    render();
    window.addEventListener('online', () => { render(); syncNow().then(render); });
    window.addEventListener('offline', render);
    setInterval(render, 4000);
  }

  if ('serviceWorker' in navigator) {
    window.addEventListener('load', () => navigator.serviceWorker.register('/sw.js').catch(()=>{}));
  }
  window.addEventListener('load', () => { badge(); bootstrap(); syncNow(); });
})();

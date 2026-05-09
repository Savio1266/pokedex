(function(){
  async function sha256(text){
    const enc = new TextEncoder().encode(text);
    const buf = await crypto.subtle.digest('SHA-256', enc);
    return Array.from(new Uint8Array(buf)).map(b => b.toString(16).padStart(2,'0')).join('');
  }

  function salvarCredencial(usuario, senhaHash){
    localStorage.setItem('MinhaPokedexTCG:credencial', JSON.stringify({nome:usuario.nome, email:usuario.email || '', id:usuario.id, senhaHash}));
    localStorage.setItem('MinhaPokedexTCG:usuario', JSON.stringify(usuario));
  }

  function abrirColecoes(){ window.location.href = '/colecoes'; }

  async function tratarForm(form){
    const fd = new FormData(form);
    const nome = (fd.get('nome') || '').trim();
    const senha = (fd.get('senha') || '').trim();
    const email = (fd.get('email') || '').trim();
    const senhaHash = await sha256(senha);
    const isCadastro = form.action.includes('/cadastrar');

    if (navigator.onLine) {
      try {
        const r = await fetch(isCadastro ? '/api/auth/cadastrar' : '/api/auth/login', {
          method:'POST', headers:{'Content-Type':'application/json'},
          body: JSON.stringify({nome, email, senha})
        });
        const data = await r.json();
        if (data.ok) {
          salvarCredencial(data.usuario, senhaHash);
          abrirColecoes();
          return;
        }
        alert(data.erro || 'Não foi possível entrar.');
        return;
      } catch(e) {}
    }

    const cred = JSON.parse(localStorage.getItem('MinhaPokedexTCG:credencial') || 'null');
    if (!cred) {
      alert('Para entrar offline, faça login uma vez com internet neste aparelho.');
      return;
    }
    if ((cred.nome === nome || (cred.email && cred.email === nome.toLowerCase())) && cred.senhaHash === senhaHash) {
      localStorage.setItem('MinhaPokedexTCG:usuario', JSON.stringify({id:cred.id, nome:cred.nome}));
      abrirColecoes();
    } else {
      alert('Login offline não encontrado neste aparelho ou senha incorreta.');
    }
  }

  window.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('form[action="/entrar"], form[action="/cadastrar"]').forEach(form => {
      form.addEventListener('submit', ev => { ev.preventDefault(); tratarForm(form); });
    });
  });
})();

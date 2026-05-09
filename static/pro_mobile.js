// Ajustes finais para experiência de app no Web2App / PWA
(function(){
    function ready(fn){
        if(document.readyState !== 'loading') fn();
        else document.addEventListener('DOMContentLoaded', fn);
    }

    ready(function(){
        const nav = document.querySelector('nav');
        if(nav && !document.querySelector('.mobile-menu-btn')){
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'mobile-menu-btn';
            btn.setAttribute('aria-label', 'Abrir menu');
            btn.innerHTML = '<i class="fas fa-bars"></i>';

            const backdrop = document.createElement('div');
            backdrop.className = 'mobile-menu-backdrop';
            document.body.appendChild(backdrop);

            const right = nav.querySelector('.nav-right');
            if(right) nav.insertBefore(btn, right);
            else nav.appendChild(btn);

            function closeMenu(){
                document.body.classList.remove('menu-open');
                btn.innerHTML = '<i class="fas fa-bars"></i>';
                btn.setAttribute('aria-label', 'Abrir menu');
            }
            function openMenu(){
                document.body.classList.add('menu-open');
                btn.innerHTML = '<i class="fas fa-times"></i>';
                btn.setAttribute('aria-label', 'Fechar menu');
            }
            btn.addEventListener('click', function(){
                document.body.classList.contains('menu-open') ? closeMenu() : openMenu();
            });
            backdrop.addEventListener('click', closeMenu);
            document.querySelectorAll('.nav-links a').forEach(a => a.addEventListener('click', closeMenu));
            document.addEventListener('keydown', e => { if(e.key === 'Escape') closeMenu(); });
        }

        // Lazy loading defensivo para imagens inseridas dinamicamente
        document.querySelectorAll('img:not([loading])').forEach(img => {
            img.setAttribute('loading', 'lazy');
            img.setAttribute('decoding', 'async');
        });

        // Melhora feedback de toque em WebView
        document.addEventListener('touchstart', function(){}, {passive:true});
    });
})();

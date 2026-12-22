/* ORBIT·76 General Store - Shared Site Scripts */
const App = (() => {
  const state = { user: null, cartCount: 0 };

  const ICON = {
    search: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
    cart: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 4h2l2.4 11.2a2 2 0 0 0 2 1.6h7.7a2 2 0 0 0 2-1.5L21 8H6.2"/><circle cx="10" cy="20.5" r="1.3"/><circle cx="17.5" cy="20.5" r="1.3"/></svg>',
    plus: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
    orbit: '<svg width="42" height="42" viewBox="0 0 42 42"><circle cx="21" cy="21" r="12" fill="#e4572e" stroke="#2b1d14" stroke-width="2.5"/><path d="M11 25h20M12.5 29h17" stroke="#f7c548" stroke-width="2"/><ellipse cx="21" cy="21" rx="19.5" ry="6.5" fill="none" stroke="#2b1d14" stroke-width="2.5" transform="rotate(-20 21 21)"/><circle cx="38" cy="15" r="2.6" fill="#2a9d8f" stroke="#2b1d14" stroke-width="1.5"/></svg>',
    star: '<svg width="22" height="22" viewBox="0 0 24 24" fill="#fff"><path d="M12 2.5l2.6 6.3 6.8.5-5.2 4.4 1.6 6.6L12 16.8l-5.8 3.5 1.6-6.6L2.6 9.3l6.8-.5z"/></svg>'
  };

  async function request(url, options = {}) {
    const opts = { credentials: 'same-origin', headers: {}, ...options };
    if (opts.body && !(opts.body instanceof FormData)) {
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(opts.body);
    }
    let res;
    try {
      res = await fetch(url, opts);
    } catch (e) {
      throw new Error('Network error. Please make sure the backend server is running');
    }
    let data = {};
    try { data = await res.json(); } catch (e) { /* Non-JSON response */ }
    if (!res.ok || data.ok === false) {
      const err = new Error(data.message || `Request failed (${res.status})`);
      err.status = res.status;
      throw err;
    }
    return data;
  }

  const api = {
    get: url => request(url),
    post: (url, body) => request(url, { method: 'POST', body: body || {} }),
    put: (url, body) => request(url, { method: 'PUT', body: body || {} }),
    del: url => request(url, { method: 'DELETE' }),
    upload: (url, formData) => request(url, { method: 'POST', body: formData })
  };

  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const money = n => Number(n || 0).toFixed(2);
  const priceHTML = n => `<span class="price"><small>$</small>${money(n)}</span>`;
  const qs = key => new URLSearchParams(location.search).get(key);
  const imgFallback = '/assets/images/placeholder.svg';

  function stars(rating) {
    const full = Math.max(0, Math.min(5, Math.round(Number(rating) || 0)));
    return `<span class="stars">${'★'.repeat(full)}<span class="off">${'★'.repeat(5 - full)}</span></span>`;
  }

  function toast(message, type = '') {
    let wrap = document.querySelector('.toast-wrap');
    if (!wrap) {
      wrap = document.createElement('div');
      wrap.className = 'toast-wrap';
      document.body.appendChild(wrap);
    }
    const el = document.createElement('div');
    el.className = `toast ${type}`;
    el.textContent = (type === 'success' ? '✓ ' : type === 'error' ? '✕ ' : '') + message;
    wrap.appendChild(el);
    setTimeout(() => { el.style.transition = '.3s'; el.style.opacity = '0'; }, 2200);
    setTimeout(() => el.remove(), 2600);
  }

  function dialog(title, html, { okText = 'Confirm', cancelText = 'Cancel', showCancel = true } = {}) {
    return new Promise(resolve => {
      const mask = document.createElement('div');
      mask.className = 'modal-mask';
      mask.innerHTML = `<div class="modal"><h3>${esc(title)}</h3><div class="modal-body">${html}</div>
        <div class="modal-actions">${showCancel ? `<button class="btn btn-outline" data-act="0">${cancelText}</button>` : ''}
        <button class="btn btn-primary" data-act="1">${okText}</button></div></div>`;
      mask.addEventListener('click', e => {
        const act = e.target.dataset.act;
        if (e.target === mask || act !== undefined) {
          mask.remove();
          resolve(act === '1');
        }
      });
      document.body.appendChild(mask);
    });
  }

  function goLogin() {
    location.href = '/login.html?next=' + encodeURIComponent(location.pathname + location.search);
  }

  function productCard(p) {
    const hot = /Hot|Best/i.test(p.badge || '');
    return `<a class="product-card" href="/product.html?id=${p.id}">
      <div class="product-thumb">
        ${p.badge ? `<span class="product-badge ${hot ? 'hot' : ''}">${esc(p.badge)}</span>` : ''}
        <img src="${esc(p.image)}" alt="${esc(p.name)}" loading="lazy" data-fallback="${imgFallback}">
      </div>
      <div class="product-info">
        <div class="product-cat">${esc(p.category_name || '')}</div>
        <div class="product-name">${esc(p.name)}</div>
        <div class="product-sub">${esc(p.subtitle)}</div>
        <div class="product-meta">
          <div>${priceHTML(p.price)} <span class="strike">$${money(p.original_price)}</span></div>
          <span class="sales">${Number(p.sales).toLocaleString()} sold</span>
        </div>
      </div>
      <button class="quick-add" title="Add to cart" data-add-cart="${p.id}">${ICON.plus}</button>
    </a>`;
  }

  function renderHeader(active) {
    const host = document.getElementById('site-header');
    if (!host) return;
    const nav = [
      ['home', '/', 'Home'],
      ['all', '/products.html', 'All products'],
      ['audio', '/products.html?category=audio', 'Audio'],
      ['workspace', '/products.html?category=workspace', 'Desk Gear'],
      ['wearables', '/products.html?category=wearables', 'Wearables'],
      ['imaging', '/products.html?category=imaging', 'Imaging']
    ];
    const user = state.user;
    const userArea = user
      ? `<div class="user-menu">
          <a class="user-chip" href="/account.html"><img src="${esc(user.avatar)}" alt="" data-fallback="/assets/images/avatar-default.svg"><span>${esc(user.nickname)}</span></a>
          <div class="dropdown">
            <div class="dropdown-head"><b>${esc(user.nickname)}</b><span class="muted">Wallet balance $${money(user.balance)}</span></div>
            <a href="/account.html">👤 My account</a>
            <a href="/account.html#orders">📦 My orders</a>
            <a href="/account.html#wallet">💳 Orbit Wallet</a>
            ${user.role === 'admin' ? '<a href="/admin.html">📊 Admin console</a>' : ''}
            <button type="button" id="logout-btn">↩ Log out</button>
          </div>
        </div>`
      : `<a class="btn btn-outline btn-sm" href="/login.html">Log in</a><a class="btn btn-primary btn-sm" href="/register.html">Sign up</a>`;

    host.innerHTML = `
      <div class="topbar"><div class="container">
        <span>Welcome to Orbit General Store · 100% authentic · Free shipping over $99</span>
        <div class="topbar-links"><a href="/account.html#orders">My orders</a><a href="/help.html">Help center</a><a href="/help.html#service">After-sales</a><a href="tel:+15550176">Hotline +1-555-0176</a></div>
      </div></div>
      <header class="site-header"><div class="container header-main">
        <a class="logo" href="/"><span class="logo-mark">${ICON.orbit}</span><span class="logo-text"><strong>ORBIT·76</strong><span>General Store</span></span></a>
        <nav class="main-nav">${nav.map(([key, href, text]) => `<a href="${href}" class="${key === active ? 'active' : ''}">${text}</a>`).join('')}</nav>
        <form class="search" action="/products.html">
          <input name="q" placeholder="Search products" value="${esc(qs('q') || '')}" autocomplete="off">
          <button type="submit" aria-label="Search">${ICON.search}</button>
        </form>
        <div class="header-actions">
          <a class="icon-btn" href="/cart.html" title="Cart">${ICON.cart}<span class="badge-count ${state.cartCount ? '' : 'hidden'}" id="cart-count">${state.cartCount}</span></a>
          ${userArea}
        </div>
      </div></header>`;

    const logout = document.getElementById('logout-btn');
    if (logout) {
      logout.addEventListener('click', async () => {
        await api.post('/api/auth/logout');
        location.href = '/';
      });
    }
  }

  function renderFooter() {
    const host = document.getElementById('site-footer');
    if (!host) return;
    host.innerHTML = `<footer class="site-footer"><div class="container">
      <div class="footer-service"><div><i>🛡️</i>100% authentic</div><div><i>🚚</i>Free shipping over $99</div><div><i>↩️</i>7-day easy returns</div><div><i>🔧</i>1-year warranty</div></div>
      <div class="footer-main">
        <div class="footer-brand"><a class="logo" href="/"><span class="logo-mark">${ICON.orbit}</span><span class="logo-text"><strong style="color:#fff">ORBIT·76</strong><span>General Store</span></span></a>
          <p>Curated electronics designed for everyday life.<br>Direct fulfillment · Next-day delivery · Nationwide warranty</p><div class="hotline">+1-555-0176</div><span>Daily 9:00 - 21:00</span></div>
        <div><h4>Shopping guide</h4><ul><li><a href="/help.html">How to order</a></li><li><a href="/register.html">Sign up</a></li><li><a href="/help.html">FAQ</a></li></ul></div>
        <div><h4>Shipping</h4><ul><li><a href="/help.html#delivery">Next-day delivery</a></li><li><a href="/help.html#delivery">Delivery areas</a></li><li><a href="/help.html#delivery">Shipping rates</a></li></ul></div>
        <div><h4>After-sales</h4><ul><li><a href="/help.html#service">Return policy</a></li><li><a href="/help.html#service">Warranty terms</a></li><li><a href="/account.html#orders">My orders</a></li></ul></div>
        <div><h4>About us</h4><ul><li><a href="/help.html#about">Our story</a></li><li><a href="/help.html#about">Contact us</a></li><li><a href="/help.html#about">Partnerships</a></li></ul></div>
      </div>
      <div class="footer-bottom"><span>© 2026 ORBIT·76 General Store. All rights reserved</span><span>Demo store, no real transactions</span></div>
    </div></footer>`;
  }

  function setCartCount(n) {
    state.cartCount = n;
    const el = document.getElementById('cart-count');
    if (el) {
      el.textContent = n > 99 ? '99+' : n;
      el.classList.toggle('hidden', !n);
    }
  }

  async function refreshMe() {
    try {
      const { data } = await api.get('/api/auth/me');
      state.user = data.user;
      state.cartCount = data.cart_count;
    } catch (e) {
      state.user = null;
      if (e.status === 503) toast(e.message, 'error');
    }
    return state.user;
  }

  async function addToCart(productId, quantity = 1) {
    if (!state.user) {
      toast('Please log in to add items to your cart');
      setTimeout(goLogin, 800);
      return false;
    }
    try {
      const res = await api.post('/api/cart', { product_id: productId, quantity });
      setCartCount(state.cartCount + quantity);
      toast(res.message, 'success');
      return true;
    } catch (e) {
      toast(e.message, 'error');
      return false;
    }
  }

  document.addEventListener('click', e => {
    const btn = e.target.closest('[data-add-cart]');
    if (btn) {
      e.preventDefault();
      e.stopPropagation();
      addToCart(Number(btn.dataset.addCart), 1);
    }
  });

  // Swap a broken image for the one named in data-fallback. Load errors do not bubble, hence the capture phase
  document.addEventListener('error', e => {
    const img = e.target;
    if (!(img instanceof HTMLImageElement) || !img.dataset.fallback) return;
    const fallback = img.dataset.fallback;
    delete img.dataset.fallback; // Try once only, in case the fallback is missing too
    img.src = fallback;
  }, true);

  async function init({ active = '', auth = false, admin = false } = {}) {
    await refreshMe();
    if ((auth || admin) && !state.user) {
      goLogin();
      return new Promise(() => {});
    }
    if (admin && state.user.role !== 'admin') {
      location.href = '/';
      return new Promise(() => {});
    }
    renderHeader(active);
    renderFooter();
    return state.user;
  }

  return { state, api, esc, money, priceHTML, qs, stars, toast, dialog, goLogin, productCard, setCartCount, refreshMe, addToCart, renderHeader, init, imgFallback };
})();

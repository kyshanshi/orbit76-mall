(async () => {
  const { api, esc, productCard, toast, money } = App;
  const user = await App.init({ active: 'home' });

  const slides = [...document.querySelectorAll('.slide')];
  const dots = document.getElementById('carousel-dots');
  let current = 0;
  let timer;
  dots.innerHTML = slides.map((_, i) => `<button class="${i === 0 ? 'active' : ''}" data-i="${i}" aria-label="Slide ${i + 1}"></button>`).join('');
  function go(i) {
    slides[current].classList.remove('active');
    dots.children[current].classList.remove('active');
    current = (i + slides.length) % slides.length;
    slides[current].classList.add('active');
    dots.children[current].classList.add('active');
  }
  function play() { clearInterval(timer); timer = setInterval(() => go(current + 1), 5000); }
  dots.addEventListener('click', e => { if (e.target.dataset.i) { go(Number(e.target.dataset.i)); play(); } });
  play();

  const welcome = document.getElementById('welcome-card');
  const quick = `<div class="quick-links">
      <a href="/account.html#orders"><i>📦</i>Orders</a><a href="/cart.html"><i>🛒</i>Cart</a>
      <a href="/account.html#wallet"><i>💳</i>Wallet</a><a href="/help.html#service"><i>🎧</i>Support</a></div>`;
  if (user) {
    welcome.innerHTML = `<img class="avatar-lg" src="${esc(user.avatar)}" alt="" onerror="this.src='/assets/images/avatar-default.svg'">
      <h3>Hi, ${esc(user.nickname)}</h3><p class="muted">Wallet balance $${money(user.balance)}</p>
      <div class="actions"><a class="btn btn-ghost btn-sm" href="/account.html">My account</a><a class="btn btn-primary btn-sm" href="/cart.html">Checkout</a></div>${quick}`;
    document.getElementById('promo-btn').textContent = 'Explore new gear';
    document.getElementById('promo-btn').href = '/products.html?sort=new';
  } else {
    welcome.innerHTML = `<img class="avatar-lg" src="/assets/images/avatar-default.svg" alt="">
      <h3>Welcome to Orbit General Store</h3><p class="muted">Log in for member perks and order tracking</p>
      <div class="actions"><a class="btn btn-primary btn-sm" href="/login.html">Log in</a><a class="btn btn-ghost btn-sm" href="/register.html">Sign up</a></div>${quick}`;
  }

  const icons = { audio: '🎧', workspace: '⌨️', wearables: '⌚', mobility: '🔋', imaging: '📷' };
  const skeleton = n => Array.from({ length: n }, () => '<div class="skeleton" style="height:340px"></div>').join('');
  document.getElementById('featured-grid').innerHTML = skeleton(4);
  document.getElementById('hot-grid').innerHTML = skeleton(4);

  try {
    const { data } = await api.get('/api/home');
    document.getElementById('category-grid').innerHTML = data.categories.map(c => `
      <a class="category-card cat-${esc(c.slug)}" href="/products.html?category=${encodeURIComponent(c.slug)}">
        <h3>${esc(c.name)}</h3><p>${esc(c.description)}</p><span class="cat-ico">${icons[c.slug] || '✨'}</span></a>`).join('');
    document.getElementById('featured-grid').innerHTML = data.featured.map(productCard).join('');
    document.getElementById('hot-grid').innerHTML = data.hot.map(productCard).join('');
    const anns = data.announcements;
    document.getElementById('notice-list').innerHTML = anns.map((a, i) =>
      `<li title="${esc(a.title)}" data-i="${i}">${App.esc(a.title)}</li>`).join('');
    document.getElementById('notice-list').addEventListener('click', e => {
      const li = e.target.closest('li');
      if (li) { const a = anns[Number(li.dataset.i)]; App.dialog(a.title, App.esc(a.content), { showCancel: false, okText: 'Got it' }); }
    });
  } catch (e) {
    toast(e.message, 'error');
    document.getElementById('featured-grid').innerHTML = `<div class="empty" style="grid-column:1/-1"><div class="ico">⚠️</div><h3>Failed to load products</h3><p>${esc(e.message)}</p></div>`;
    document.getElementById('hot-grid').innerHTML = '';
  }
})();

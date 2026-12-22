(async () => {
  const { api, esc, qs, money, priceHTML, stars, toast, productCard, imgFallback } = App;
  const pid = Number(qs('id'));
  const user = await App.init({ active: '' });
  const detail = document.getElementById('detail');

  let data;
  try {
    ({ data } = await api.get(`/api/products/${pid}`));
  } catch (e) {
    detail.innerHTML = `<div class="card empty"><div class="ico">📦</div><h3>${esc(e.message)}</h3><a class="btn btn-primary" href="/products.html">Browse other products</a></div>`;
    return;
  }
  const { product: p, reviews } = data;
  document.title = `${p.name} - ORBIT·76 General Store`;
  document.getElementById('crumb').innerHTML += `<span>/</span><a href="/products.html?category=${encodeURIComponent(p.category_slug)}">${esc(p.category_name)}</a><span>/</span><b>${esc(p.name)}</b>`;

  const save = Number(p.original_price) - Number(p.price);
  const stockTag = p.stock <= 0 ? '<span class="tag red">Out of stock</span>' : p.stock < 30 ? `<span class="tag orange">Only ${p.stock} left</span>` : '<span class="tag green">In stock · Ships in 24h</span>';
  detail.innerHTML = `<div class="detail-card">
    <div>
      <div class="gallery-main"><img id="main-img" src="${esc(p.image)}" alt="${esc(p.name)}" data-fallback="${imgFallback}"></div>
      <div class="gallery-thumbs">${[0, 1, 2, 3].map(i => `<div class="${i === 0 ? 'active' : ''}"><img src="${esc(p.image)}" alt="" style="transform:rotate(${[0, -12, 12, 0][i]}deg) scale(${[1, .9, .9, .75][i]})"></div>`).join('')}</div>
    </div>
    <div class="detail-info">
      <div class="detail-tags"><span class="tag">${esc(p.category_name)}</span>${p.badge ? `<span class="tag orange">${esc(p.badge)}</span>` : ''}<span class="tag gray">Direct</span></div>
      <h1>${esc(p.name)}</h1>
      <p class="detail-sub">${esc(p.subtitle)}</p>
      <div class="price-box">
        <div class="row">${priceHTML(p.price)}<span class="strike">$${money(p.original_price)}</span>${save > 0 ? `<span class="save">Save $${money(save)}</span>` : ''}</div>
        <div class="perks"><span>🎁 Free express air over $1000</span><span>💳 12-month 0% APR</span><span>🛡️ 30-day price match</span></div>
      </div>
      <div class="detail-row"><label>Rating</label>${stars(p.rating)} <b>${Number(p.rating).toFixed(1)}</b><span class="muted">${Number(p.sales).toLocaleString()} sold</span></div>
      <div class="detail-row"><label>Shipping</label><span>Flagship warehouse · Next-day delivery · Free over $99</span></div>
      <div class="detail-row"><label>Stock</label>${stockTag}</div>
      <div class="detail-row"><label>Quantity</label>
        <div class="stepper"><button type="button" id="minus">−</button><input id="qty" value="1" inputmode="numeric"><button type="button" id="plus">+</button></div>
      </div>
      <div class="detail-actions">
        <button class="btn btn-dark btn-lg" id="add-cart" ${p.stock <= 0 ? 'disabled' : ''}>Add to cart</button>
        <button class="btn btn-orange btn-lg" id="buy-now" ${p.stock <= 0 ? 'disabled' : ''}>Buy now</button>
      </div>
      <div class="detail-extra">
        <span>✅ 7-day easy returns</span><span>✅ 1-year warranty</span>
        <a href="/api/products/${p.id}/manual">📄 Download manual</a>
      </div>
    </div>
  </div>`;

  const qtyInput = document.getElementById('qty');
  const clampQty = v => Math.max(1, Math.min(Math.min(99, p.stock || 1), Number.parseInt(v, 10) || 1));
  document.getElementById('minus').onclick = () => { qtyInput.value = clampQty(Number(qtyInput.value) - 1); };
  document.getElementById('plus').onclick = () => { qtyInput.value = clampQty(Number(qtyInput.value) + 1); };
  qtyInput.onchange = () => { qtyInput.value = clampQty(qtyInput.value); };
  document.getElementById('add-cart').onclick = () => App.addToCart(p.id, clampQty(qtyInput.value));
  document.getElementById('buy-now').onclick = () => {
    if (!App.state.user) return App.goLogin();
    location.href = `/checkout.html?buy=${p.id}&qty=${clampQty(qtyInput.value)}`;
  };
  document.querySelectorAll('.gallery-thumbs div').forEach(div => div.addEventListener('click', () => {
    document.querySelectorAll('.gallery-thumbs div').forEach(d => d.classList.remove('active'));
    div.classList.add('active');
    document.getElementById('main-img').style.transform = div.querySelector('img').style.transform;
  }));

  document.getElementById('panel').classList.remove('hidden');
  document.getElementById('desc').textContent = p.description;
  document.getElementById('specs').innerHTML = Object.entries(p.specs || {}).map(([k, v]) => `<tr><th>${esc(k)}</th><td>${esc(v)}</td></tr>`).join('');
  const tabs = document.getElementById('tabs');
  function showTab(name) {
    [...tabs.children].forEach(b => b.classList.toggle('active', b.dataset.tab === name));
    document.querySelectorAll('[data-pane]').forEach(pane => pane.classList.toggle('hidden', pane.dataset.pane !== name));
  }
  tabs.addEventListener('click', e => { const b = e.target.closest('button'); if (b) showTab(b.dataset.tab); });
  if (location.hash === '#reviews') showTab('reviews');

  function renderReviews(list) {
    document.getElementById('review-count').textContent = `(${list.length})`;
    const avg = list.length ? list.reduce((s, r) => s + r.rating, 0) / list.length : Number(p.rating);
    const good = list.length ? Math.round(list.filter(r => r.rating >= 4).length / list.length * 100) : 100;
    document.getElementById('review-summary').innerHTML = `<div class="review-score">${avg.toFixed(1)}</div>
      <div>${stars(avg)}<div class="muted">${list.length} reviews · ${good}% positive</div></div>`;
    document.getElementById('review-list').innerHTML = list.length ? list.map(r => `<div class="review-item">
        <img src="${esc(r.avatar)}" alt="" data-fallback="/assets/images/avatar-default.svg">
        <div style="flex:1"><div class="who"><b>${esc(r.nickname)}</b><time>${esc(r.created_at)}</time></div>
        ${stars(r.rating)}<p>${App.esc(r.content)}</p></div></div>`).join('')
      : '<div class="empty"><div class="ico">💬</div><p>No reviews yet. Be the first to share your thoughts</p></div>';
  }
  renderReviews(reviews);

  let rating = 5;
  const picker = document.getElementById('star-picker');
  const drawStars = () => { picker.innerHTML = [1, 2, 3, 4, 5].map(i => `<span data-v="${i}" class="${i <= rating ? 'on' : ''}">★</span>`).join(''); };
  drawStars();
  picker.addEventListener('click', e => { if (e.target.dataset.v) { rating = Number(e.target.dataset.v); drawStars(); } });
  document.getElementById('review-form').addEventListener('submit', async e => {
    e.preventDefault();
    if (!user) return App.goLogin();
    const content = document.getElementById('review-content').value.trim();
    try {
      const res = await api.post(`/api/products/${p.id}/reviews`, { rating, content });
      toast(res.message, 'success');
      document.getElementById('review-content').value = '';
      const fresh = await api.get(`/api/products/${p.id}`);
      renderReviews(fresh.data.reviews);
    } catch (err) {
      toast(err.message, 'error');
    }
  });

})();

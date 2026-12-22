(async () => {
  const { api, esc, money, priceHTML, toast, imgFallback } = App;
  await App.init({ auth: true });
  const root = document.getElementById('cart-root');
  let items = [];

  async function load() {
    try {
      ({ data: items } = await api.get('/api/cart'));
      render();
    } catch (e) {
      root.innerHTML = `<div class="card empty"><div class="ico">⚠️</div><h3>${esc(e.message)}</h3></div>`;
    }
  }

  function render() {
    const count = items.reduce((s, i) => s + i.quantity, 0);
    App.setCartCount(count);
    if (!items.length) {
      root.innerHTML = `<div class="card empty"><div class="ico">🛒</div><h3>Your cart is empty</h3><p>Find some new gear to add</p><a class="btn btn-primary" href="/products.html">Browse products</a></div>`;
      return;
    }
    const total = items.reduce((s, i) => s + Number(i.price) * i.quantity, 0);
    const original = items.reduce((s, i) => s + Number(i.original_price) * i.quantity, 0);
    root.innerHTML = `<div class="cart-layout">
      <div class="card">
        <div class="card-title">Items <span class="muted" style="font-size:13px;font-weight:400">${count} items</span></div>
        ${items.map(i => `<div class="cart-item" data-id="${i.product_id}">
          <a class="thumb" href="/product.html?id=${i.product_id}"><img src="${esc(i.image)}" alt="" data-fallback="${imgFallback}"></a>
          <div><h4><a href="/product.html?id=${i.product_id}">${esc(i.name)}</a></h4><div class="sub">${esc(i.subtitle)}</div>
            <div style="margin-top:6px">${priceHTML(i.price)} <span class="strike">$${money(i.original_price)}</span></div></div>
          <div class="stepper"><button data-op="-1">−</button><input value="${i.quantity}" data-op="set" inputmode="numeric"><button data-op="1">+</button></div>
          <div class="line-total price">$${money(Number(i.price) * i.quantity)}</div>
          <button class="remove" data-op="del">Remove</button>
        </div>`).join('')}
      </div>
      <aside class="card summary-card">
        <div class="card-title">Order summary</div>
        <div class="summary-row"><span>Subtotal</span><span>$${money(original)}</span></div>
        <div class="summary-row"><span>Discount</span><span style="color:var(--price)">− $${money(original - total)}</span></div>
        <div class="summary-row"><span>Shipping</span><span>${total >= 99 ? 'Free' : '$10.00'}</span></div>
        <div class="summary-total"><span>Total</span>${priceHTML(total)}</div>
        <a class="btn btn-orange btn-lg btn-block" href="/checkout.html">Checkout (${count})</a>
        <p class="muted" style="font-size:12px;margin-top:12px;text-align:center">Pay with Orbit Wallet · 7-day easy returns</p>
      </aside>
    </div>`;
  }

  async function update(pid, quantity) {
    try {
      await api.put(`/api/cart/${pid}`, { quantity });
      items.find(i => i.product_id === pid).quantity = quantity;
    } catch (e) {
      toast(e.message, 'error');
    }
    render();
  }

  root.addEventListener('click', async e => {
    const op = e.target.dataset.op;
    const row = e.target.closest('.cart-item');
    if (!op || !row || op === 'set') return;
    const pid = Number(row.dataset.id);
    const item = items.find(i => i.product_id === pid);
    if (op === 'del') {
      if (!(await App.dialog('Remove item', `Remove “${esc(item.name)}” from your cart?`))) return;
      await api.del(`/api/cart/${pid}`);
      items = items.filter(i => i.product_id !== pid);
      toast('Removed', 'success');
      render();
    } else {
      const next = item.quantity + Number(op);
      if (next >= 1) update(pid, next);
    }
  });
  root.addEventListener('change', e => {
    if (e.target.dataset.op !== 'set') return;
    const pid = Number(e.target.closest('.cart-item').dataset.id);
    update(pid, Math.max(1, Number.parseInt(e.target.value, 10) || 1));
  });

  load();
})();

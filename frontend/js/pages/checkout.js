(async () => {
  const { api, esc, qs, money, priceHTML, toast, imgFallback } = App;
  const user = await App.init({ auth: true });
  const root = document.getElementById('checkout-root');
  const buyId = Number(qs('buy'));
  const buyQty = Math.max(1, Number(qs('qty')) || 1);

  let lines = [];
  try {
    if (buyId) {
      const { data } = await api.get(`/api/products/${buyId}`);
      const p = data.product;
      lines = [{ product_id: p.id, name: p.name, image: p.image, price: p.price, quantity: buyQty }];
    } else {
      ({ data: lines } = await api.get('/api/cart'));
    }
  } catch (e) {
    root.innerHTML = `<div class="card empty"><div class="ico">⚠️</div><h3>${esc(e.message)}</h3></div>`;
    return;
  }
  if (!lines.length) {
    root.innerHTML = `<div class="card empty"><div class="ico">🛒</div><h3>No items to check out</h3><a class="btn btn-primary" href="/products.html">Browse products</a></div>`;
    return;
  }

  const total = lines.reduce((s, l) => s + Number(l.price) * l.quantity, 0);
  root.innerHTML = `<div class="cart-layout">
    <div>
      <div class="card">
        <div class="card-title">📍 Shipping info</div>
        <form id="ship-form" class="form-grid">
          <div class="field"><label>Recipient<em>*</em></label><input name="shipping_name" value="${esc(user.nickname)}" maxlength="20" required></div>
          <div class="field"><label>Phone number<em>*</em></label><input name="shipping_phone" value="${esc(user.phone)}" maxlength="20" required></div>
          <div class="field full"><label>Shipping address<em>*</em></label><input name="shipping_address" value="${esc(user.address)}" maxlength="200" placeholder="Street, building, district, city" required></div>
          <div class="field full" style="margin-bottom:0"><label>Order note</label><input name="note" maxlength="200" placeholder="Optional: delivery window, invoice note, etc."></div>
        </form>
      </div>
      <div class="card">
        <div class="card-title">📦 Order items</div>
        ${lines.map(l => `<div class="checkout-item"><div class="thumb"><img src="${esc(l.image)}" alt="" data-fallback="${imgFallback}"></div>
          <div class="name">${esc(l.name)}</div><span class="muted">× ${l.quantity}</span><b style="width:110px;text-align:right">$${money(Number(l.price) * l.quantity)}</b></div>`).join('')}
      </div>
      <div class="card">
        <div class="card-title">💳 Payment method</div>
        <div class="pay-method"><span class="ico">$</span><div style="flex:1"><b>Orbit Wallet</b><div class="muted" style="font-size:13px">Available balance $${money(user.balance)}</div></div><span class="tag">Selected</span></div>
      </div>
    </div>
    <aside class="card summary-card">
      <div class="card-title">Payment summary</div>
      <div class="summary-row"><span>Subtotal</span><span>$${money(total)}</span></div>
      <div class="summary-row"><span>Shipping</span><span>Free</span></div>
      <div class="summary-total"><span>Total</span>${priceHTML(total)}</div>
      ${Number(user.balance) < total ? `<div class="wallet-line" style="background:#fef3f2;color:#d92d20">Insufficient balance, short by $${money(total - Number(user.balance))}</div>` : ''}
      <button class="btn btn-orange btn-lg btn-block" id="pay-btn">Pay $${money(total)}</button>
      <p class="muted" style="font-size:12px;margin-top:12px;text-align:center">By placing an order, you agree to the Orbit General Store Terms of Service</p>
    </aside>
  </div>`;

  document.getElementById('pay-btn').addEventListener('click', async e => {
    const form = document.getElementById('ship-form');
    const payload = Object.fromEntries(new FormData(form).entries());
    if (!/^\+?[0-9][0-9 -]{5,17}[0-9]$/.test(payload.shipping_phone)) return toast('Please enter a valid phone number', 'error');
    if (!payload.shipping_name.trim() || !payload.shipping_address.trim()) return toast('Please complete your shipping info', 'error');
    if (buyId) payload.buy_now = { product_id: buyId, quantity: buyQty };
    e.target.disabled = true;
    e.target.textContent = 'Processing payment...';
    try {
      const { data } = await api.post('/api/orders', payload);
      root.innerHTML = `<div class="card success-page"><div class="check">✓</div><h2>Payment successful</h2>
        <p class="muted" style="margin:8px 0 4px">Order #${esc(data.order_no)}</p><p>Paid ${priceHTML(data.total)}. We will ship your order soon</p>
        <div style="display:flex;gap:12px;justify-content:center;margin-top:24px">
          <a class="btn btn-outline" href="/">Continue shopping</a><a class="btn btn-primary" href="/order.html?id=${data.order_id}">View order</a></div></div>`;
      if (!buyId) App.setCartCount(0);
    } catch (err) {
      toast(err.message, 'error');
      e.target.disabled = false;
      e.target.textContent = `Pay $${money(total)}`;
    }
  });
})();

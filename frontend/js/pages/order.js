(async () => {
  const { api, esc, qs, money, priceHTML, toast, dialog, imgFallback } = App;
  const user = await App.init({ auth: true });
  const oid = Number(qs('id'));
  const root = document.getElementById('order-root');

  if (!oid) {
    root.innerHTML = '<div class="card empty"><div class="ico">📦</div><h3>Missing order ID</h3><a class="btn btn-primary" href="/account.html#orders">Back to My orders</a></div>';
    return;
  }

  async function load() {
    let order;
    try {
      ({ data: order } = await api.get(`/api/orders/${oid}`));
    } catch (e) {
      root.innerHTML = `<div class="card empty"><div class="ico">⚠️</div><h3>${esc(e.message)}</h3><a class="btn btn-primary" href="/account.html#orders">Back to My orders</a></div>`;
      return;
    }

    document.getElementById('crumb-no').textContent = order.order_no;
    document.title = `Order ${order.order_no} - ORBIT·76 General Store`;

    const isOwner = order.user_id === user.id;

    const ops = [];
    if (isOwner && order.status === 'Paid') {
      ops.push('<button class="btn btn-outline btn-sm" id="btn-cancel">Cancel order</button>');
    }
    if (isOwner && order.status === 'Shipped') {
      ops.push('<button class="btn btn-primary btn-sm" id="btn-confirm">Confirm receipt</button>');
    }
    if (user.role === 'admin' && order.status === 'Paid') {
      ops.push('<button class="btn btn-primary btn-sm" id="btn-ship">Ship now</button>');
    }

    root.innerHTML = `
      <div class="card">
        <div class="card-title">
          <div>
            <span>Order #${esc(order.order_no)}</span>
            <span class="status status-${esc(order.status)}" style="margin-left:10px">${esc(order.status)}</span>
          </div>
          <div class="order-ops">${ops.join('')}</div>
        </div>
        <p class="muted">Order status: <b>${esc(order.status)}</b>${order.status === 'Cancelled' ? '. Payment has been refunded to your account balance.' : ''}</p>
      </div>

      <div class="card">
        <div class="card-title">📍 Shipping & order info</div>
        <dl class="kv">
          <dt>Recipient</dt><dd>${esc(order.shipping_name)} (${esc(order.shipping_phone)})</dd>
          <dt>Shipping address</dt><dd>${esc(order.shipping_address)}</dd>
          <dt>Order date</dt><dd>${esc(order.created_at)}</dd>
          <dt>Shipping</dt><dd>Express · Direct from warehouse</dd>
          <dt>Order note</dt><dd>${esc(order.note || 'None')}</dd>
        </dl>
      </div>

      <div class="card">
        <div class="card-title">📦 Order items</div>
        ${(order.items || []).map(item => `
          <div class="checkout-item">
            <a class="thumb" href="/product.html?id=${item.product_id}">
              <img src="${esc(item.image)}" alt="" data-fallback="${imgFallback}">
            </a>
            <div class="name">
              <a href="/product.html?id=${item.product_id}">${esc(item.product_name)}</a>
              <div class="muted" style="font-size:12px">Unit price $${money(item.unit_price)}</div>
            </div>
            <span class="muted">× ${item.quantity}</span>
            <b style="width:110px;text-align:right">$${money(Number(item.unit_price) * item.quantity)}</b>
            ${order.status === 'Completed' ? `<a class="btn btn-ghost btn-sm" href="/product.html?id=${item.product_id}#reviews">Review</a>` : ''}
          </div>`).join('')}
        <div class="summary-total" style="margin-bottom:0">
          <span>Order total</span>
          ${priceHTML(order.total_amount)}
        </div>
      </div>
    `;

    const cancelBtn = document.getElementById('btn-cancel');
    if (cancelBtn) {
      cancelBtn.onclick = async () => {
        if (!(await dialog('Cancel order', 'Cancelling restores stock and refunds payment to your wallet. Cancel this order?'))) return;
        try {
          const res = await api.post(`/api/orders/${order.id}/cancel`);
          toast(res.message, 'success');
          load();
        } catch (err) {
          toast(err.message, 'error');
        }
      };
    }

    const confirmBtn = document.getElementById('btn-confirm');
    if (confirmBtn) {
      confirmBtn.onclick = async () => {
        if (!(await dialog('Confirm receipt', 'Please make sure your items arrived in good condition before confirming receipt.'))) return;
        try {
          const res = await api.post(`/api/orders/${order.id}/confirm`);
          toast(res.message, 'success');
          load();
        } catch (err) {
          toast(err.message, 'error');
        }
      };
    }

    const shipBtn = document.getElementById('btn-ship');
    if (shipBtn) {
      shipBtn.onclick = async () => {
        try {
          const res = await api.post(`/api/admin/orders/${order.id}/ship`);
          toast(res.message, 'success');
          load();
        } catch (err) {
          toast(err.message, 'error');
        }
      };
    }
  }

  load();
})();

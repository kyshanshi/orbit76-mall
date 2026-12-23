(async () => {
  const { api, esc, money, priceHTML, toast, dialog, imgFallback } = App;
  let user = await App.init({ auth: true });
  const sideProfile = document.getElementById('side-profile');
  const nav = document.getElementById('account-nav');
  const main = document.getElementById('account-main');

  function renderSide() {
    sideProfile.innerHTML = `
      <img src="${esc(user.avatar)}" alt="" data-fallback="/assets/images/avatar-default.svg">
      <h3>${esc(user.nickname)}</h3>
      <p class="muted" style="font-size:12px">@${esc(user.username)}</p>
      <div style="margin-top:10px">
        <span class="tag">${user.role === 'admin' ? 'Store admin' : 'Orbit member'}</span>
      </div>`;
  }

  function renderProfile() {
    main.innerHTML = `
      <div class="card">
        <div class="card-title">Profile</div>
        <div class="avatar-uploader">
          <img id="avatar-preview" src="${esc(user.avatar)}" alt="" data-fallback="/assets/images/avatar-default.svg">
          <div>
            <div style="font-weight:600;margin-bottom:4px">Avatar</div>
            <p class="muted" style="font-size:12px;margin-bottom:10px">Supports PNG, JPG, GIF, or WEBP up to 4MB</p>
            <input type="file" id="avatar-file" accept=".png,.jpg,.jpeg,.gif,.webp" class="hidden">
            <button type="button" class="btn btn-outline btn-sm" id="avatar-btn">Change avatar</button>
          </div>
        </div>
        <form id="profile-form" class="form-grid">
          <div class="field">
            <label>Username</label>
            <input value="${esc(user.username)}" disabled>
          </div>
          <div class="field">
            <label>Nickname<em>*</em></label>
            <input name="nickname" value="${esc(user.nickname)}" maxlength="20" required>
          </div>
          <div class="field">
            <label>Email<em>*</em></label>
            <input name="email" type="email" value="${esc(user.email)}" required>
          </div>
          <div class="field">
            <label>Phone number</label>
            <input name="phone" value="${esc(user.phone || '')}" maxlength="20" placeholder="Phone number">
          </div>
          <div class="field full">
            <label>Default shipping address</label>
            <input name="address" value="${esc(user.address || '')}" maxlength="200" placeholder="Street, building, district, city">
          </div>
          <div class="full">
            <button class="btn btn-primary" type="submit">Save changes</button>
          </div>
        </form>
      </div>`;

    const fileInput = document.getElementById('avatar-file');
    document.getElementById('avatar-btn').onclick = () => fileInput.click();
    fileInput.onchange = async () => {
      const file = fileInput.files[0];
      if (!file) return;
      const formData = new FormData();
      formData.append('avatar', file);
      try {
        const res = await api.upload('/api/profile/avatar', formData);
        user.avatar = res.data.avatar;
        App.state.user = user;
        document.getElementById('avatar-preview').src = user.avatar;
        renderSide();
        App.renderHeader('');
        toast(res.message, 'success');
      } catch (err) {
        toast(err.message, 'error');
      }
      fileInput.value = '';
    };

    document.getElementById('profile-form').onsubmit = async e => {
      e.preventDefault();
      const payload = Object.fromEntries(new FormData(e.target).entries());
      try {
        const res = await api.put('/api/profile', payload);
        user = res.data;
        App.state.user = user;
        renderSide();
        App.renderHeader('');
        toast(res.message, 'success');
      } catch (err) {
        toast(err.message, 'error');
      }
    };
  }

  let orderStatus = '';
  async function renderOrders() {
    const statuses = ['', 'Paid', 'Shipped', 'Completed', 'Cancelled'];
    main.innerHTML = `
      <div class="order-filter" id="order-filter">
        ${statuses.map(s => `<button data-s="${s}" class="${s === orderStatus ? 'active' : ''}">${s || 'All orders'}</button>`).join('')}
      </div>
      <div id="orders-list"><div class="skeleton" style="height:200px"></div></div>`;

    document.getElementById('order-filter').onclick = e => {
      if (e.target.dataset.s !== undefined) {
        orderStatus = e.target.dataset.s;
        renderOrders();
      }
    };

    const listEl = document.getElementById('orders-list');
    try {
      const url = orderStatus ? `/api/orders?status=${encodeURIComponent(orderStatus)}` : '/api/orders';
      const { data: orders } = await api.get(url);
      if (!orders.length) {
        listEl.innerHTML = '<div class="card empty"><div class="ico">📦</div><h3>No orders yet</h3><p>Explore our curated electronics</p><a class="btn btn-primary" href="/products.html">Browse products</a></div>';
        return;
      }
      listEl.innerHTML = orders.map(o => `
        <div class="order-card">
          <div class="order-head">
            <span>Order #<b>${esc(o.order_no)}</b> · ${esc(o.created_at)}</span>
            <span class="status status-${esc(o.status)}">${esc(o.status)}</span>
          </div>
          <div class="order-body">
            <div class="order-goods">
              ${(o.items || []).map(item => `
                <div class="order-good">
                  <a class="thumb" href="/product.html?id=${item.product_id}">
                    <img src="${esc(item.image)}" alt="" data-fallback="${imgFallback}">
                  </a>
                  <div>
                    <a href="/product.html?id=${item.product_id}" style="font-weight:500">${esc(item.product_name)}</a>
                    <div class="muted" style="font-size:12px">$${money(item.unit_price)} × ${item.quantity}</div>
                  </div>
                </div>`).join('')}
            </div>
            <div class="order-side">
              <div>Paid ${priceHTML(o.total_amount)}</div>
              <div class="order-ops">
                <a class="btn btn-outline btn-sm" href="/order.html?id=${o.id}">Order details</a>
                ${o.status === 'Paid' ? `<button class="btn btn-outline btn-sm" data-cancel="${o.id}">Cancel</button>` : ''}
                ${o.status === 'Shipped' ? `<button class="btn btn-primary btn-sm" data-confirm="${o.id}">Confirm receipt</button>` : ''}
              </div>
            </div>
          </div>
        </div>`).join('');

      listEl.onclick = async e => {
        const cancelId = e.target.dataset.cancel;
        const confirmId = e.target.dataset.confirm;
        if (cancelId) {
          if (!(await dialog('Cancel order', 'Your payment will be refunded to your Orbit Wallet. Cancel this order?'))) return;
          try {
            const res = await api.post(`/api/orders/${cancelId}/cancel`);
            toast(res.message, 'success');
            user = await App.refreshMe();
            App.renderHeader('');
            renderOrders();
          } catch (err) { toast(err.message, 'error'); }
        }
        if (confirmId) {
          if (!(await dialog('Confirm receipt', 'Confirm that you have received your order and mark it completed?'))) return;
          try {
            const res = await api.post(`/api/orders/${confirmId}/confirm`);
            toast(res.message, 'success');
            renderOrders();
          } catch (err) { toast(err.message, 'error'); }
        }
      };
    } catch (e) {
      listEl.innerHTML = `<div class="card empty"><div class="ico">⚠️</div><h3>${esc(e.message)}</h3></div>`;
    }
  }

  function renderWallet() {
    main.innerHTML = `
      <div class="card">
        <div class="card-title">Account balance</div>
        <div class="stat-card brand" style="max-width:320px">
          <span>Available balance</span>
          <b>$${money(user.balance)}</b>
        </div>
        <p class="muted" style="margin-top:14px">Use your balance to pay at checkout. Cancelled orders are refunded here automatically.</p>
      </div>`;
  }

  function renderSecurity() {
    main.innerHTML = `
      <div class="card">
        <div class="card-title">Change password</div>
        <form id="pwd-form" method="post" style="max-width:460px">
          <div class="field">
            <label>Current password<em>*</em></label>
            <input name="old_password" type="password" required>
          </div>
          <div class="field">
            <label>New password<em>*</em></label>
            <input name="new_password" type="password" minlength="6" placeholder="At least 6 characters" required>
          </div>
          <div class="field">
            <label>Confirm new password<em>*</em></label>
            <input name="confirm_password" type="password" minlength="6" required>
          </div>
          <button class="btn btn-primary" type="submit">Update password</button>
        </form>
      </div>`;

    document.getElementById('pwd-form').onsubmit = async e => {
      e.preventDefault();
      const data = Object.fromEntries(new FormData(e.target).entries());
      if (data.new_password !== data.confirm_password) {
        return toast('New passwords do not match', 'error');
      }
      try {
        const res = await api.post('/api/profile/password', {
          old_password: data.old_password,
          new_password: data.new_password
        });
        toast(res.message, 'success');
        e.target.reset();
      } catch (err) {
        toast(err.message, 'error');
      }
    };
  }

  function showPane(name) {
    const valid = ['profile', 'orders', 'wallet', 'security'].includes(name) ? name : 'profile';
    [...nav.children].forEach(a => a.classList.toggle('active', a.dataset.pane === valid));
    if (valid === 'profile') renderProfile();
    else if (valid === 'orders') renderOrders();
    else if (valid === 'wallet') renderWallet();
    else renderSecurity();
  }

  renderSide();
  window.addEventListener('hashchange', () => showPane(location.hash.replace('#', '')));
  showPane(location.hash.replace('#', ''));
})();

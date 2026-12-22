(async () => {
  const { api, esc, money, toast, imgFallback } = App;
  await App.init({ admin: true });

  const tabsEl = document.getElementById('admin-tabs');
  const contentEl = document.getElementById('admin-content');
  let activeTab = 'orders';

  async function renderOrders() {
    const { data: orders } = await api.get('/api/admin/orders');
    contentEl.innerHTML = `<div style="overflow-x:auto"><table class="admin-table">
      <thead><tr><th>Order #</th><th>Customer</th><th>Items</th><th>Amount</th><th>Status</th><th>Date</th><th>Action</th></tr></thead>
      <tbody>${orders.map(o => `<tr>
        <td><a href="/order.html?id=${o.id}" style="color:var(--brand);font-weight:600">${esc(o.order_no)}</a></td>
        <td>${esc(o.nickname)} <span class="muted">(@${esc(o.username)})</span></td>
        <td>${(o.items || []).map(i => `${esc(i.product_name)} ×${i.quantity}`).join('<br>')}</td>
        <td class="price">$${money(o.total_amount)}</td>
        <td><span class="status status-${esc(o.status)}">${esc(o.status)}</span></td>
        <td class="muted">${esc(o.created_at)}</td>
        <td>${o.status === 'Paid'
          ? `<button class="btn btn-primary btn-sm" data-ship="${o.id}">Ship</button>`
          : `<a class="btn btn-outline btn-sm" href="/order.html?id=${o.id}">View</a>`}</td>
      </tr>`).join('')}</tbody></table></div>`;

    contentEl.onclick = async e => {
      const oid = e.target.dataset.ship;
      if (!oid) return;
      try {
        const res = await api.post(`/api/admin/orders/${oid}/ship`);
        toast(res.message, 'success');
        renderOrders();
      } catch (err) {
        toast(err.message, 'error');
      }
    };
  }

  async function renderProducts() {
    const { data: products } = await api.get('/api/admin/products');
    contentEl.innerHTML = `<div style="overflow-x:auto"><table class="admin-table">
      <thead><tr><th>Product</th><th>Category</th><th>Price ($)</th><th>Stock</th><th>Sold</th><th>Badge</th><th>Featured</th><th>Action</th></tr></thead>
      <tbody>${products.map(p => `<tr data-pid="${p.id}">
        <td style="display:flex;align-items:center;gap:10px">
          <img src="${esc(p.image)}" alt="" data-fallback="${imgFallback}">
          <a href="/product.html?id=${p.id}" style="font-weight:500">${esc(p.name)}</a>
        </td>
        <td class="muted">${esc(p.category_name)}</td>
        <td><input type="number" step="0.01" min="0.01" data-f="price" value="${money(p.price)}"></td>
        <td><input type="number" min="0" data-f="stock" value="${p.stock}"></td>
        <td class="muted">${p.sales}</td>
        <td><input type="text" maxlength="16" data-f="badge" value="${esc(p.badge || '')}" placeholder="e.g. Hot"></td>
        <td><input type="checkbox" data-f="featured" ${p.featured ? 'checked' : ''} style="width:auto;height:auto"></td>
        <td><button class="btn btn-primary btn-sm" data-save="${p.id}">Save</button></td>
      </tr>`).join('')}</tbody></table></div>`;

    contentEl.onclick = async e => {
      const pid = e.target.dataset.save;
      if (!pid) return;
      const row = e.target.closest('tr');
      const payload = {
        price: row.querySelector('[data-f="price"]').value,
        stock: row.querySelector('[data-f="stock"]').value,
        badge: row.querySelector('[data-f="badge"]').value,
        featured: row.querySelector('[data-f="featured"]').checked
      };
      try {
        const res = await api.put(`/api/admin/products/${pid}`, payload);
        toast(res.message, 'success');
      } catch (err) {
        toast(err.message, 'error');
      }
    };
  }

  async function renderNotices() {
    const { data: notices } = await api.get('/api/announcements');
    contentEl.innerHTML = `
      <form id="notice-form" style="max-width:640px;margin-bottom:28px">
        <div class="field"><label>Title<em>*</em></label><input name="title" maxlength="60" placeholder="Enter title (2-60 characters)" required></div>
        <div class="field"><label>Content<em>*</em></label><textarea name="content" placeholder="Enter announcement text shown on home and help pages" required></textarea></div>
        <button class="btn btn-primary" type="submit">Publish announcement</button>
      </form>
      <h4 style="margin-bottom:12px">Published announcements (${notices.length})</h4>
      ${notices.map(n => `<div style="padding:14px 0;border-bottom:1px solid var(--line)">
        <div style="display:flex;justify-content:space-between"><b>${esc(n.title)}</b><span class="muted" style="font-size:12px">${esc(n.created_at)}</span></div>
        <p class="muted" style="margin-top:4px">${esc(n.content)}</p>
      </div>`).join('')}`;

    document.getElementById('notice-form').onsubmit = async e => {
      e.preventDefault();
      const payload = Object.fromEntries(new FormData(e.target).entries());
      try {
        const res = await api.post('/api/admin/announcements', payload);
        toast(res.message, 'success');
        renderNotices();
      } catch (err) {
        toast(err.message, 'error');
      }
    };
  }

  function switchTab(tab) {
    activeTab = tab;
    [...tabsEl.children].forEach(btn => btn.classList.toggle('active', btn.dataset.tab === tab));
    contentEl.innerHTML = '<div class="skeleton" style="height:220px"></div>';
    if (tab === 'orders') renderOrders();
    else if (tab === 'products') renderProducts();
    else renderNotices();
  }

  tabsEl.onclick = e => {
    const btn = e.target.closest('button');
    if (btn) switchTab(btn.dataset.tab);
  };

  switchTab(activeTab);
})();

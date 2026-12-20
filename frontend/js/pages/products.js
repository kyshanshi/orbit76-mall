(async () => {
  const { api, esc, qs, productCard, toast } = App;
  const params = { q: qs('q') || '', category: qs('category') || '', sort: qs('sort') || 'default' };
  await App.init({ active: params.category || (params.q ? '' : 'all') });

  const grid = document.getElementById('product-grid');
  const filter = document.getElementById('category-filter');
  const tabs = document.getElementById('sort-tabs');

  function buildUrl(next) {
    const merged = { ...params, ...next };
    const usp = new URLSearchParams();
    Object.entries(merged).forEach(([k, v]) => { if (v && !(k === 'sort' && v === 'default')) usp.set(k, v); });
    return '/products.html' + (usp.toString() ? '?' + usp : '');
  }

  try {
    const { data: categories } = await api.get('/api/categories');
    const total = categories.reduce((s, c) => s + Number(c.product_count), 0);
    filter.innerHTML = `<a href="${buildUrl({ category: '' })}" class="${params.category ? '' : 'active'}">All products<em>${total}</em></a>` +
      categories.map(c => `<a href="${buildUrl({ category: c.slug })}" class="${params.category === c.slug ? 'active' : ''}">${esc(c.name)}<em>${c.product_count}</em></a>`).join('');
    const current = categories.find(c => c.slug === params.category);
    const crumb = params.q ? `Search “${params.q}”` : current ? current.name : 'All products';
    document.getElementById('crumb').textContent = crumb;
    document.title = `${crumb} - ORBIT·76 General Store`;
  } catch (e) {
    toast(e.message, 'error');
  }

  [...tabs.children].forEach(btn => btn.classList.toggle('active', btn.dataset.sort === params.sort));
  tabs.addEventListener('click', e => {
    if (e.target.dataset.sort) location.href = buildUrl({ sort: e.target.dataset.sort });
  });

  grid.innerHTML = Array.from({ length: 6 }, () => '<div class="skeleton" style="height:340px"></div>').join('');
  try {
    const usp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => v && usp.set(k, v));
    const { data } = await api.get('/api/products?' + usp);
    document.getElementById('result-count').textContent = `${data.length} items`;
    grid.innerHTML = data.length
      ? data.map(productCard).join('')
      : `<div class="empty" style="grid-column:1/-1"><div class="ico">🔍</div><h3>No matching products</h3><p>Try another keyword or browse the full catalog</p><a class="btn btn-primary" href="/products.html">Browse all products</a></div>`;
  } catch (e) {
    grid.innerHTML = `<div class="empty" style="grid-column:1/-1"><div class="ico">⚠️</div><h3>Failed to load</h3><p>${esc(e.message)}</p></div>`;
  }
})();

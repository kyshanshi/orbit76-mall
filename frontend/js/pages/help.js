(async () => {
  const { api, esc } = App;
  await App.init({ active: '' });
  const host = document.getElementById('help-notices');
  try {
    const { data } = await api.get('/api/announcements');
    host.innerHTML = data.length
      ? data.map(a => `<div style="padding:14px 0;border-bottom:1px solid var(--line)">
          <div style="display:flex;justify-content:space-between;gap:12px">
            <b>${App.esc(a.title)}</b>
            <span class="muted" style="font-size:12px;flex-shrink:0">${esc(a.created_at)}</span>
          </div>
          <p class="muted" style="margin-top:6px">${App.esc(a.content)}</p>
        </div>`).join('')
      : '<p class="muted">No announcements yet</p>';
  } catch (e) {
    host.innerHTML = `<p class="muted">${esc(e.message)}</p>`;
  }
})();

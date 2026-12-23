// The page to go to after logging in. Browsers read addresses such as /\example.com or //example.com as another site
function sameSite(next) {
  try {
    const url = new URL(next || '/', location.origin);
    return url.origin === location.origin ? url.href : '/';
  } catch {
    return '/';
  }
}

(async () => {
  const { api, qs, toast } = App;
  const user = await App.init({ active: '' });
  const safeNext = sameSite(qs('next'));
  if (user) {
    location.href = safeNext;
    return;
  }

  const form = document.getElementById('login-form');
  const submitBtn = document.getElementById('submit-btn');

  form.addEventListener('submit', async e => {
    e.preventDefault();
    const payload = Object.fromEntries(new FormData(form).entries());
    payload.username = (payload.username || '').trim();
    if (!payload.username || !payload.password) {
      return toast('Please enter your username and password', 'error');
    }
    submitBtn.disabled = true;
    submitBtn.textContent = 'Logging in...';
    try {
      const res = await api.post('/api/auth/login', payload);
      toast(res.message || 'Logged in successfully', 'success');
      setTimeout(() => { location.href = safeNext; }, 500);
    } catch (err) {
      toast(err.message, 'error');
      submitBtn.disabled = false;
      submitBtn.textContent = 'Log in';
    }
  });
})();

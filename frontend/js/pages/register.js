(async () => {
  const { api, toast } = App;
  const user = await App.init({ active: '' });
  if (user) {
    location.href = '/account.html';
    return;
  }

  const form = document.getElementById('register-form');
  const submitBtn = document.getElementById('submit-btn');

  form.addEventListener('submit', async e => {
    e.preventDefault();
    const raw = Object.fromEntries(new FormData(form).entries());
    const username = (raw.username || '').trim();
    const nickname = (raw.nickname || '').trim();
    const email = (raw.email || '').trim();
    const phone = (raw.phone || '').trim();
    const password = raw.password || '';
    const confirmPassword = raw.confirm_password || '';

    if (!/^[A-Za-z0-9_]{3,20}$/.test(username)) {
      return toast('Username must be 3-20 letters, numbers, or underscores', 'error');
    }
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
      return toast('Please enter a valid email address', 'error');
    }
    if (phone && !/^\+?[0-9][0-9 -]{5,17}[0-9]$/.test(phone)) {
      return toast('Please enter a valid phone number', 'error');
    }
    if (password.length < 6) {
      return toast('Password must be at least 6 characters', 'error');
    }
    if (password !== confirmPassword) {
      return toast('Passwords do not match', 'error');
    }

    submitBtn.disabled = true;
    submitBtn.textContent = 'Creating account...';
    try {
      const res = await api.post('/api/auth/register', { username, nickname, email, phone, password });
      toast(res.message || 'Account created', 'success');
      setTimeout(() => { location.href = '/'; }, 600);
    } catch (err) {
      toast(err.message, 'error');
      submitBtn.disabled = false;
      submitBtn.textContent = 'Sign up & claim credit';
    }
  });
})();

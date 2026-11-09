document.addEventListener('DOMContentLoaded', () => {
  initRouteGuard();
  renderNavbar();
});

function initRouteGuard() {
  const path = window.location.pathname;
  const isAuth = api.isAuthenticated();

  const protectedPages = [
    '/dashboard.html',
    '/profile.html',
    '/restrictions.html',
    '/recommendations.html'
  ];

  const guestPages = [
    '/login.html',
    '/register.html'
  ];

  if (protectedPages.some(p => path.endsWith(p))) {
    if (!isAuth) {
      window.location.href = '/login.html';
    }
  }

  if (guestPages.some(p => path.endsWith(p))) {
    if (isAuth) {
      window.location.href = '/dashboard.html';
    }
  }
}

function renderNavbar() {
  const container = document.getElementById('navbar-container');
  if (!container) return;

  const isAuth = api.isAuthenticated();
  const user = api.getUser();
  const path = window.location.pathname;

  const isActive = (p) => (path.endsWith(p) || (p === '/index.html' && (path === '/' || path.endsWith('/index.html')))) ? 'active' : '';

  let linksHtml = '';
  if (isAuth) {
    const displayName = user ? (user.full_name || user.fullName || user.email.split('@')[0]) : 'User';
    linksHtml = `
      <a href="/dashboard.html" class="nav-link ${isActive('/dashboard.html')}">Dashboard</a>
      <a href="/recommendations.html" class="nav-link ${isActive('/recommendations.html')}">Adaptive Routines</a>
      <a href="/products.html" class="nav-link ${isActive('/products.html')}">Catalog</a>
      <a href="/restrictions.html" class="nav-link ${isActive('/restrictions.html')}" style="color: #F87171;">Safety Blacklist</a>
      <a href="/profile.html" class="nav-link ${isActive('/profile.html')}">Skin Profile</a>
      <div class="nav-user">
        <span style="font-size: 0.82rem; color: #94A3B8; font-weight: 500;">👤 ${displayName}</span>
        <button onclick="api.logout()" class="btn btn-secondary btn-sm" style="padding: 0.35rem 0.75rem; font-size: 0.8rem;">Logout</button>
      </div>
    `;
  } else {
    linksHtml = `
      <a href="/index.html" class="nav-link ${isActive('/index.html')}">Home</a>
      <a href="/products.html" class="nav-link ${isActive('/products.html')}">Product Catalog</a>
      <a href="/login.html" class="btn btn-secondary btn-sm">Sign In</a>
      <a href="/register.html" class="btn btn-primary btn-sm">Get Started</a>
    `;
  }

  container.innerHTML = `
    <nav class="navbar">
      <div class="nav-container">
        <a href="/index.html" class="brand">
          <div class="brand-icon">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
              <path d="m12 3-1.9 5.8a2 2 0 0 1-1.3 1.3L3 12l5.8 1.9a2 2 0 0 1 1.3 1.3L12 21l1.9-5.8a2 2 0 0 1 1.3-1.3L21 12l-5.8-1.9a2 2 0 0 1-1.3-1.3Z"/>
            </svg>
          </div>
          <span>Derma<span class="brand-accent">Adaptive</span></span>
        </a>
        <div class="nav-links">
          ${linksHtml}
        </div>
      </div>
    </nav>
  `;
}

function showAlert(containerId, message, type = 'error') {
  const container = document.getElementById(containerId);
  if (!container) return;
  if (!message) {
    container.innerHTML = '';
    return;
  }
  const alertClass = type === 'success' ? 'alert-success' : (type === 'info' ? 'alert-info' : 'alert-error');
  container.innerHTML = `<div class="alert ${alertClass}">${message}</div>`;
}

function showToast(message, type = 'info') {
  let toastContainer = document.getElementById('toast-container');
  if (!toastContainer) {
    toastContainer = document.createElement('div');
    toastContainer.id = 'toast-container';
    toastContainer.style.cssText = 'position: fixed; bottom: 24px; right: 24px; z-index: 9999; display: flex; flex-direction: column; gap: 10px; max-width: 360px;';
    document.body.appendChild(toastContainer);
  }

  const toast = document.createElement('div');
  const bg = type === 'success' ? '#065F46' : (type === 'error' ? '#991B1B' : '#1E293B');
  const border = type === 'success' ? '#10B981' : (type === 'error' ? '#EF4444' : '#38BDF8');
  const icon = type === 'success' ? '✅' : (type === 'error' ? '⚠️' : 'ℹ️');

  toast.style.cssText = `
    background: ${bg};
    border: 1px solid ${border};
    color: #F8FAFC;
    padding: 0.85rem 1.25rem;
    border-radius: 10px;
    box-shadow: 0 10px 25px rgba(0,0,0,0.4);
    font-size: 0.9rem;
    display: flex;
    align-items: center;
    gap: 0.65rem;
    transition: all 0.3s ease;
    opacity: 0;
    transform: translateY(10px);
  `;

  toast.innerHTML = `<span>${icon}</span><span style="flex: 1;">${message}</span>`;
  toastContainer.appendChild(toast);

  requestAnimationFrame(() => {
    toast.style.opacity = '1';
    toast.style.transform = 'translateY(0)';
  });

  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateY(10px)';
    setTimeout(() => toast.remove(), 300);
  }, 4000);
}

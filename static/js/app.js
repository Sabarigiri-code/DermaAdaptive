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
    const params = new URLSearchParams(window.location.search);
    if (isAuth && !params.has('google_success')) {
      window.location.href = '/dashboard.html';
    }
  }
}

function escapeHtml(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function getUserInitials(name, email) {
  const clean = String(name || '').replace(/\s*\([^)]*\)\s*/g, ' ').trim();
  if (clean) {
    const parts = clean.split(/\s+/).filter(Boolean);
    if (parts.length >= 2) {
      return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
    }
    return parts[0].slice(0, 2).toUpperCase();
  }
  const fallback = String(email || 'U').trim();
  return fallback.slice(0, 2).toUpperCase();
}

function getCompactDisplayName(user) {
  if (!user) return 'Account';
  const first = (user.first_name || user.firstName || '').trim();
  if (first) return first.split(/\s+/)[0];
  const full = (user.full_name || user.fullName || '').replace(/\s*\([^)]*\)\s*/g, ' ').trim();
  if (full) return full.split(/\s+/)[0];
  return (user.email || 'Account').split('@')[0];
}

function renderAvatarHtml(user, initials, sizeClass = '', showVerifiedBadge = false, isVerified = false) {
  const url = user && (user.avatar_url || user.avatarUrl);
  const safeUrl = url && /^https?:\/\//i.test(url) ? escapeHtml(url) : '';
  const inner = safeUrl
    ? `<img src="${safeUrl}" alt="" referrerpolicy="no-referrer" onerror="this.parentElement.textContent='${escapeHtml(initials)}'">`
    : escapeHtml(initials);
  const badgeHtml = showVerifiedBadge
    ? `<span class="profile-avatar-badge ${isVerified ? 'verified' : 'unverified'}" title="${isVerified ? 'Verified account' : 'Unverified email'}">${isVerified ? '✓' : '!'}</span>`
    : '';
  return `<span class="profile-avatar-wrap ${sizeClass ? 'wrap-lg' : ''}"><span class="profile-avatar ${sizeClass}">${inner}</span>${badgeHtml}</span>`;
}

function formatAuthProvider(provider) {
  const raw = String(provider || 'local').toLowerCase();
  const labels = [];
  if (raw.includes('google')) labels.push('Google');
  if (raw.includes('email_otp')) labels.push('Email OTP');
  if (raw.includes('local')) labels.push('Password');
  return labels.length ? labels.join(' + ') : 'Standard';
}

function formatRoleLabel(role) {
  const raw = String(role || 'ROLE_USER').toUpperCase();
  if (raw === 'ROLE_ADMIN') return 'Admin';
  return 'Member';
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
    const fullName = user ? (user.full_name || user.fullName || user.email.split('@')[0]) : 'User';
    const compactName = getCompactDisplayName(user);
    const email = user ? (user.email || '') : '';
    const initials = getUserInitials(fullName, email);
    const isVerified = Boolean(user && (user.email_verified || user.emailVerified));
    const providerLabel = formatAuthProvider(user && (user.auth_provider || user.authProvider));
    const roleLabel = formatRoleLabel(user && user.role);
    const mobile = user ? (user.mobile_number || user.mobileNumber || '') : '';
    const emailUpdates = user && (user.email_updates_opt_in ?? user.emailUpdatesOptIn);
    const memberTag = user && user.id ? `DA-${String(user.id).padStart(4, '0')}` : 'SKIN-ID';

    linksHtml = `
      <a href="/dashboard.html" class="nav-link ${isActive('/dashboard.html')}">Dashboard</a>
      <a href="/recommendations.html" class="nav-link ${isActive('/recommendations.html')}">Adaptive Routines</a>
      <a href="/products.html" class="nav-link ${isActive('/products.html')}">Catalog</a>
      <a href="/restrictions.html" class="nav-link ${isActive('/restrictions.html')}" style="color: #F87171;">Safety Blacklist</a>
      <a href="/profile.html" class="nav-link ${isActive('/profile.html')}">Skin Profile</a>
      <div class="nav-user">
        <div class="profile-menu" id="profile-menu">
          <button type="button" class="profile-trigger" id="profile-trigger" aria-haspopup="menu" aria-expanded="false" aria-controls="profile-dropdown">
            ${renderAvatarHtml(user, initials, '', true, isVerified)}
            <span class="profile-trigger-name" title="${escapeHtml(fullName)}">${escapeHtml(compactName)}</span>
            <svg class="profile-chevron" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <polyline points="6 9 12 15 18 9"></polyline>
            </svg>
          </button>
          <div class="profile-dropdown" id="profile-dropdown" role="menu">
            <div class="profile-id-banner">
              <div class="profile-id-top">
                <span class="profile-id-brand">DERMA SKIN ID</span>
                <span class="profile-id-code">${escapeHtml(memberTag)}</span>
              </div>
              <div class="profile-id-identity">
                ${renderAvatarHtml(user, initials, 'profile-avatar-lg', true, isVerified)}
                <div class="profile-dropdown-meta">
                  <div class="profile-dropdown-name" title="${escapeHtml(fullName)}">${escapeHtml(fullName)}</div>
                  ${email ? `<div class="profile-dropdown-email" title="${escapeHtml(email)}">${escapeHtml(email)}</div>` : ''}
                </div>
              </div>
            </div>

            <div class="profile-stats-grid" aria-label="Account skincare snapshot">
              <div class="profile-stat-tile">
                <span class="profile-stat-label">Skin Type</span>
                <strong class="profile-stat-value" id="profile-stat-skin">—</strong>
              </div>
              <div class="profile-stat-tile">
                <span class="profile-stat-label">Budget</span>
                <strong class="profile-stat-value" id="profile-stat-budget">—</strong>
              </div>
              <div class="profile-stat-tile">
                <span class="profile-stat-label">Scans</span>
                <strong class="profile-stat-value" id="profile-stat-scans">—</strong>
              </div>
            </div>

            <div class="profile-chip-row">
              <span class="profile-chip">
                <span class="profile-chip-dot dot-role"></span>${escapeHtml(roleLabel)}
              </span>
              <span class="profile-chip">
                <span class="profile-chip-dot dot-auth"></span>${escapeHtml(providerLabel)}
              </span>
              <span class="profile-chip">
                <span class="profile-chip-dot ${emailUpdates ? 'dot-on' : 'dot-off'}"></span>Alerts ${emailUpdates ? 'On' : 'Off'}
              </span>
              ${mobile ? `<span class="profile-chip"><span class="profile-chip-dot dot-role"></span>${escapeHtml(mobile)}</span>` : ''}
            </div>

            <div class="profile-card-footer">
              <button type="button" class="profile-logout-pill" id="profile-logout-btn" role="menuitem">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>
                <span>Sign Out</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    `;
  } else {
    linksHtml = `
      <a href="/index.html" class="nav-link ${isActive('/index.html')}">Home</a>
      <a href="/products.html" class="nav-link ${isActive('/products.html')}">Product Catalog</a>
      <a href="/login.html" class="btn btn-secondary btn-sm">Sign In</a>
      <a href="/register.html" class="btn btn-primary btn-sm" id="nav-create-account-btn">Create Account</a>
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

  initProfileMenu();
}

function formatProfileBudgetLabel(budget) {
  const budgetLabels = { LOW: '≤ ₹600', MEDIUM: '≤ ₹1.2K', HIGH: 'Flex' };
  return budgetLabels[String(budget || '').trim().toUpperCase()] || 'Unset';
}

function formatProfileSkinTypeLabel(skinType) {
  const clean = String(skinType || '').trim();
  if (!clean) return 'Unset';
  return clean.charAt(0).toUpperCase() + clean.slice(1).toLowerCase();
}

window.updateProfileCardSnapshot = function(partial = {}) {
  if (partial && Object.prototype.hasOwnProperty.call(partial, 'skinType')) {
    const skinEl = document.getElementById('profile-stat-skin');
    if (skinEl) skinEl.textContent = formatProfileSkinTypeLabel(partial.skinType);
  }
  if (partial && Object.prototype.hasOwnProperty.call(partial, 'budgetLevel')) {
    const budgetEl = document.getElementById('profile-stat-budget');
    if (budgetEl) budgetEl.textContent = formatProfileBudgetLabel(partial.budgetLevel);
  }
  if (partial && Object.prototype.hasOwnProperty.call(partial, 'scans')) {
    const scansEl = document.getElementById('profile-stat-scans');
    if (scansEl) scansEl.textContent = String(partial.scans);
  }
};

let profileSnapshotRequestId = 0;

async function loadProfileCardSnapshot() {
  const skinEl = document.getElementById('profile-stat-skin');
  const budgetEl = document.getElementById('profile-stat-budget');
  const scansEl = document.getElementById('profile-stat-scans');
  if (!skinEl && !budgetEl && !scansEl) return;

  const requestId = ++profileSnapshotRequestId;
  try {
    const [skinRes, prefRes, histRes] = await Promise.allSettled([
      api.get('/api/skin-profile'),
      api.get('/api/profile'),
      api.get('/api/analyses/history'),
    ]);

    if (requestId !== profileSnapshotRequestId) return;

    const analyses = histRes.status === 'fulfilled' && histRes.value && Array.isArray(histRes.value.data)
      ? histRes.value.data
      : [];
    if (scansEl) scansEl.textContent = String(analyses.length);

    let skinType = '';
    if (skinRes.status === 'fulfilled' && skinRes.value && skinRes.value.data) {
      skinType = skinRes.value.data.selfReportedSkinType || skinRes.value.data.self_reported_skin_type || '';
    }
    if (!skinType && analyses.length > 0) {
      const latestType = analyses[0].detectedSkinType || analyses[0].detected_skin_type || '';
      if (latestType && latestType.toLowerCase() !== 'unknown') skinType = latestType;
    }
    if (skinEl) {
      skinEl.textContent = formatProfileSkinTypeLabel(skinType);
    }

    let budget = '';
    if (prefRes.status === 'fulfilled' && prefRes.value && prefRes.value.data) {
      budget = prefRes.value.data.budgetLevel || prefRes.value.data.budget_level || '';
    }
    if (budgetEl) {
      budgetEl.textContent = formatProfileBudgetLabel(budget);
    }
  } catch (e) {
    // Leave neutral fallback dashes on transient failures
  }
}

function initProfileMenu() {
  const menu = document.getElementById('profile-menu');
  const trigger = document.getElementById('profile-trigger');
  const logoutBtn = document.getElementById('profile-logout-btn');
  if (!menu || !trigger) return;

  const closeMenu = () => {
    menu.classList.remove('open');
    trigger.setAttribute('aria-expanded', 'false');
  };

  trigger.addEventListener('click', (e) => {
    e.stopPropagation();
    const willOpen = !menu.classList.contains('open');
    menu.classList.toggle('open', willOpen);
    trigger.setAttribute('aria-expanded', String(willOpen));
    if (willOpen) {
      loadProfileCardSnapshot();
    }
  });

  if (logoutBtn) {
    logoutBtn.addEventListener('click', () => {
      closeMenu();
      api.logout();
    });
  }

  document.addEventListener('click', (e) => {
    if (!menu.contains(e.target)) closeMenu();
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeMenu();
  });
}

function parseApiDate(value) {
  if (!value) return new Date();
  if (value instanceof Date) return value;
  const raw = String(value).trim();
  if (!raw) return new Date();
  // Pure date (YYYY-MM-DD) should stay as a calendar date
  if (/^\d{4}-\d{2}-\d{2}$/.test(raw)) {
    return new Date(raw + 'T00:00:00');
  }
  // Backend stores UTC timestamps (SQLite omits trailing Z / offset)
  const normalized = raw.includes('T') ? raw : raw.replace(' ', 'T');
  const hasTz = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(normalized);
  return new Date(hasTz ? normalized : normalized + 'Z');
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

window.AuthUI = {
  GOOGLE_SVG: `<svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true"><path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/><path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"/><path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"/><path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/></svg>`,

  DEFAULT_COUNTRIES: [
    { iso: 'IN', name: 'India', dial_code: '+91', example: '9876543210' },
    { iso: 'US', name: 'United States', dial_code: '+1', example: '4155552671' },
    { iso: 'GB', name: 'United Kingdom', dial_code: '+44', example: '7911123456' },
    { iso: 'CA', name: 'Canada', dial_code: '+1', example: '4165550199' },
    { iso: 'AU', name: 'Australia', dial_code: '+61', example: '412345678' },
    { iso: 'SG', name: 'Singapore', dial_code: '+65', example: '81234567' },
    { iso: 'AE', name: 'United Arab Emirates', dial_code: '+971', example: '501234567' },
    { iso: 'DE', name: 'Germany', dial_code: '+49', example: '15123456789' },
    { iso: 'FR', name: 'France', dial_code: '+33', example: '612345678' },
    { iso: 'JP', name: 'Japan', dial_code: '+81', example: '9012345678' },
    { iso: 'KR', name: 'South Korea', dial_code: '+82', example: '1012345678' },
    { iso: 'MY', name: 'Malaysia', dial_code: '+60', example: '123456789' },
    { iso: 'SA', name: 'Saudi Arabia', dial_code: '+966', example: '501234567' },
    { iso: 'BR', name: 'Brazil', dial_code: '+55', example: '11912345678' }
  ],

  MOBILE_RULES: {
    IN: /^[6-9]\d{9}$/,
    US: /^[2-9]\d{9}$/,
    CA: /^[2-9]\d{9}$/,
    GB: /^7\d{9}$/,
    AU: /^4\d{8}$/,
    SG: /^[89]\d{7}$/,
    AE: /^5\d{8}$/,
    DE: /^1\d{9,10}$/,
    FR: /^[67]\d{8}$/,
    JP: /^[789]0\d{8}$/,
    KR: /^1\d{8,9}$/,
    MY: /^1\d{7,9}$/,
    SA: /^5\d{8}$/,
    BR: /^\d{2}9?\d{8}$/
  },

  validateEmailSyntax(email) {
    return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test((email || '').trim());
  },

  validateMobile(iso, rawMobile) {
    const digits = (rawMobile || '').replace(/[\s\-().]/g, '');
    if (!/^\d{6,15}$/.test(digits)) return false;
    const rule = this.MOBILE_RULES[(iso || '').toUpperCase()];
    return rule ? rule.test(digits) : true;
  },

  populateCountrySelect(selectEl, countries, hintEl = null) {
    const list = Array.isArray(countries) && countries.length ? countries : this.DEFAULT_COUNTRIES;
    const current = selectEl.value || 'IN';
    selectEl.innerHTML = list.map((c) => (
      `<option value="${c.iso}" data-dial="${c.dial_code}" data-example="${c.example}">${c.dial_code} (${c.name})</option>`
    )).join('');
    selectEl.value = list.some((c) => c.iso === current) ? current : list[0].iso;

    const updateHint = () => {
      if (!hintEl) return;
      const opt = selectEl.options[selectEl.selectedIndex];
      if (opt) {
        hintEl.textContent = `Format example for ${opt.textContent}: ${opt.dataset.example}`;
      }
    };
    selectEl.onchange = updateHint;
    updateHint();
  },

  setupOtpInputs(containerEl, onChange = null) {
    const inputs = Array.from(containerEl.querySelectorAll('.otp-digit'));
    inputs.forEach((input, idx) => {
      input.addEventListener('input', (e) => {
        const clean = e.target.value.replace(/\D/g, '');
        e.target.value = clean.slice(0, 1);
        if (clean && idx < inputs.length - 1) {
          inputs[idx + 1].focus();
        }
        if (onChange) onChange(this.getOtpValue(containerEl));
      });

      input.addEventListener('keydown', (e) => {
        if (e.key === 'Backspace' && !input.value && idx > 0) {
          inputs[idx - 1].focus();
        }
      });

      input.addEventListener('paste', (e) => {
        const text = (e.clipboardData || window.clipboardData).getData('text').replace(/\D/g, '').slice(0, 6);
        if (!text) return;
        e.preventDefault();
        text.split('').forEach((ch, offset) => {
          if (inputs[offset]) inputs[offset].value = ch;
        });
        const focusIdx = Math.min(text.length, inputs.length - 1);
        inputs[focusIdx].focus();
        if (onChange) onChange(this.getOtpValue(containerEl));
      });
    });
  },

  getOtpValue(containerEl) {
    return Array.from(containerEl.querySelectorAll('.otp-digit')).map((i) => i.value.trim()).join('');
  },

  clearOtpInputs(containerEl) {
    containerEl.querySelectorAll('.otp-digit').forEach((i) => {
      i.value = '';
      i.classList.remove('verified');
    });
  },

  setFieldError(el, msg) {
    if (!el) return;
    if (msg) {
      el.textContent = msg;
      el.classList.add('visible');
    } else {
      el.textContent = '';
      el.classList.remove('visible');
    }
  }
};

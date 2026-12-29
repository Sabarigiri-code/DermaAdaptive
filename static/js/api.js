const API_BASE = '/api';

const api = {
  getToken() {
    return localStorage.getItem('token') || null;
  },

  getUser() {
    const u = localStorage.getItem('user');
    try {
      return u ? JSON.parse(u) : null;
    } catch (e) {
      return null;
    }
  },

  isAuthenticated() {
    return !!this.getToken();
  },

  setAuth(token, user) {
    localStorage.setItem('token', token);
    localStorage.setItem('user', JSON.stringify(user));
  },

  async logout() {
    try {
      await fetch('/api/auth/logout', { method: 'POST', credentials: 'same-origin' });
    } catch (e) {
      // Ignore network error during logout cleanup
    }
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    window.location.href = '/login.html';
  },

  async request(endpoint, options = {}) {
    const url = endpoint.startsWith('http') ? endpoint : (endpoint.startsWith('/') ? endpoint : `${API_BASE}/${endpoint}`);
    const headers = options.headers || {};

    const token = this.getToken();
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    if (!(options.body instanceof FormData) && !headers['Content-Type']) {
      headers['Content-Type'] = 'application/json';
    }

    const response = await fetch(url, {
      credentials: 'same-origin',
      ...options,
      headers
    });

    if (response.status === 401 && !endpoint.includes('/auth/')) {
      this.logout();
      throw new Error('Session expired. Please log in again.');
    }

    const data = await response.json().catch(() => null);

    if (!response.ok) {
      const errorMsg = data && (data.detail || data.message) ? (data.detail || data.message) : `HTTP ${response.status} Error`;
      const err = new Error(errorMsg);
      err.status = response.status;
      err.errorCode = data && data.error_code ? data.error_code : null;
      err.data = data;
      throw err;
    }

    return data;
  },

  get(endpoint) {
    return this.request(endpoint, { method: 'GET' });
  },

  post(endpoint, data) {
    return this.request(endpoint, {
      method: 'POST',
      body: JSON.stringify(data)
    });
  },

  put(endpoint, data) {
    return this.request(endpoint, {
      method: 'PUT',
      body: JSON.stringify(data)
    });
  },

  delete(endpoint, data) {
    const options = { method: 'DELETE' };
    if (data !== undefined) {
      options.body = JSON.stringify(data);
    }
    return this.request(endpoint, options);
  },

  upload(endpoint, formData) {
    return this.request(endpoint, {
      method: 'POST',
      body: formData
    });
  },

  async login(email, password) {
    const res = await this.post('/api/auth/login', { email, password });
    if (res && res.token) {
      this.setAuth(res.token, res.user);
      return res;
    }
    throw new Error(res.message || 'Login failed');
  },

  async register(fullName, email, password) {
    const res = await this.post('/api/auth/register', { fullName, email, password });
    if (res && res.token) {
      this.setAuth(res.token, res.user);
      return res;
    }
    throw new Error(res.message || 'Registration failed');
  },

  getAuthConfig() {
    return this.get('/api/auth/config');
  },

  sendOtp(email, purpose = 'register', firstName = null) {
    return this.post('/api/auth/otp/send', { email, purpose, first_name: firstName });
  },

  async verifyOtp(email, otp, purpose = 'email_auth') {
    const res = await this.post('/api/auth/otp/verify', { email, otp, purpose });
    if (res && res.auth && res.auth.token) {
      this.setAuth(res.auth.token, res.auth.user);
    }
    return res;
  },

  async registerWithOtp(payload) {
    const res = await this.post('/api/auth/register/otp', payload);
    if (res && res.token) {
      this.setAuth(res.token, res.user);
      return res;
    }
    throw new Error((res && res.message) || 'Account creation failed');
  },

  async fetchSession() {
    const res = await this.get('/api/auth/session');
    if (res && res.token) {
      this.setAuth(res.token, res.user);
      return res;
    }
    throw new Error('No active session');
  }
};

// Global compatibility shims
window.api = api;
window.API = api;

window.Auth = {
  getToken: () => api.getToken(),
  getUser: () => api.getUser(),
  isAuthenticated: () => api.isAuthenticated(),
  requireAuth: () => {
    if (!api.isAuthenticated()) {
      window.location.href = '/login.html';
      return false;
    }
    return true;
  },
  logout: () => api.logout()
};

window.App = {
  notify: (msg, type = 'info') => {
    if (typeof showToast === 'function') {
      showToast(msg, type);
    } else {
      console.log(`[Notification ${type}]: ${msg}`);
      alert(msg);
    }
  }
};

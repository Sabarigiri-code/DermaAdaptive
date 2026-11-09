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

  logout() {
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
      ...options,
      headers
    });

    if (response.status === 401 && !endpoint.includes('/auth/login') && !endpoint.includes('/auth/register')) {
      this.logout();
      throw new Error('Session expired. Please log in again.');
    }

    const data = await response.json().catch(() => null);

    if (!response.ok) {
      const errorMsg = data && (data.detail || data.message) ? (data.detail || data.message) : `HTTP ${response.status} Error`;
      throw new Error(errorMsg);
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

  delete(endpoint) {
    return this.request(endpoint, { method: 'DELETE' });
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

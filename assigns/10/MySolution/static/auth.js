// Owns authentication state and CSRF. All secrets stay in memory or HttpOnly cookies.
export class AuthAdapter extends EventTarget {
  constructor() { super(); this.token = null; this.user = null; }
  async bootstrap() {
    const response = await fetch('/api/v1/auth/csrf', {credentials:'same-origin', referrerPolicy:'origin', headers:{'X-CSRF-Bootstrap':'1'}});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error?.message || 'Sign-in context unavailable.');
    this.token = data.csrf_token;
  }
  async request(path, method = 'GET', body) {
    if (!this.token && method !== 'GET') await this.bootstrap();
    const response = await fetch('/api/v1/auth/' + path, {method, credentials:'same-origin',
      headers:{'Content-Type':'application/json', 'X-CSRF-Token':this.token || ''},
      body:body === undefined ? undefined : JSON.stringify(body)});
    const data = response.status === 204 ? {} : await response.json();
    if (!response.ok) {
      const error = new Error(data.error?.message || 'Authentication request failed.');
      error.status = response.status; throw error;
    }
    if (data.csrf_token) this.token = data.csrf_token;
    if (data.user) this.user = data.user;
    return data;
  }
  expired() { this.dispatchEvent(new Event('expired')); }
  async me() { return this.request('me'); }
  async register(username, password) { return this.request('register','POST',{username,password}); }
  async login(username, password) {
    await this.bootstrap();
    return this.request('login','POST',{username,password});
  }
  async logout() { await this.request('logout','POST'); this.user = null; this.token = null; }
  async change(current_password,new_password) { return this.request('password','PUT',{current_password,new_password}); }
}
export const auth = new AuthAdapter();

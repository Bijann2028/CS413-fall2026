import {auth} from './auth.js';
// The only module that knows database routes, HTTP envelopes, or preconditions.
export class ApiError extends Error {
  constructor(status, error) {
    super(error.message || `HTTP ${status}`);
    this.status = status;
    this.code = error.code;
    this.currentRevision = error.current_revision;
  }
}

export class StorageAdapter {
  constructor(base = '/api/v1', fetcher = globalThis.fetch.bind(globalThis)) {
    this.base = base;
    this.fetcher = fetcher;
  }
  async request(path, method = 'GET', body, etag) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 8000);
    try {
      const headers = {};
      if (!['GET','HEAD'].includes(method)) {
        if (!auth.token) await auth.bootstrap();
        headers['X-CSRF-Token'] = auth.token;
      }
      if (body !== undefined) headers['Content-Type'] = 'application/json';
      if (etag !== undefined) headers['If-Match'] = etag;
      const response = await this.fetcher(this.base + path, {
        method, headers, signal: controller.signal, credentials:'same-origin',
        body: body === undefined ? undefined : JSON.stringify(body),
      });
      if (response.status === 204 && response.ok) return null;
      const data = await response.json();
      if (!response.ok) {
        if (response.status === 401) auth.expired();
        throw new ApiError(response.status, data.error || {});
      }
      return {data, etag: response.headers.get('ETag')};
    } catch (error) {
      if (error instanceof ApiError) throw error;
      throw new Error(`Database connection failed: ${error.message}`);
    } finally { clearTimeout(timeout); }
  }
  async all(kind) {
    const items = [];
    let cursor = null;
    do {
      const path = `/${kind}` + (cursor ? `?cursor=${encodeURIComponent(cursor)}` : '');
      const {data} = await this.request(path);
      items.push(...data.items);
      cursor = data.next_cursor;
    } while (cursor);
    return items;
  }
  async get(kind, id) {
    return this.unpack(kind, await this.request(`/${kind}/${encodeURIComponent(id)}`));
  }
  unpack(kind, response) {
    return {record: response.data[kind === 'programs' ? 'program' : 'collection'], etag: response.etag};
  }
  async save(kind, id, body, etag) {
    const path = `/${kind}` + (id ? `/${encodeURIComponent(id)}` : '');
    return this.unpack(kind, await this.request(path, id ? 'PUT' : 'POST', body, etag));
  }
  remove(kind, id, etag) {
    return this.request(`/${kind}/${encodeURIComponent(id)}`, 'DELETE', undefined, etag);
  }
  async saveCase(collectionId, caseId, body, etag) {
    const path = `/collections/${encodeURIComponent(collectionId)}/cases` +
      (caseId ? `/${encodeURIComponent(caseId)}` : '');
    return this.unpack('collections', await this.request(path, caseId ? 'PUT' : 'POST', body, etag));
  }
  async removeCase(collectionId, caseId, etag) {
    return this.unpack('collections', await this.request(
      `/collections/${encodeURIComponent(collectionId)}/cases/${encodeURIComponent(caseId)}`,
      'DELETE', undefined, etag));
  }
}

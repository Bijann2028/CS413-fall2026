// Execution uses Assign07, independently of the database storage adapter.
export class LanguageAdapter {
  constructor(url, fetcher = globalThis.fetch.bind(globalThis)) {
    this.url = url;
    this.fetcher = fetcher;
    this.sequence = 0;
  }
  async execute(source) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 8000);
    const id = ++this.sequence;
    try {
      const response = await this.fetcher(this.url, {
        method: 'POST', headers: {'Content-Type': 'application/json'}, signal: controller.signal,
        body: JSON.stringify({jsonrpc: '2.0', id, method: 'lambda.interpret', params: {source}}),
      });
      if (!response.ok) throw new Error(`Language service HTTP ${response.status}`);
      const data = await response.json();
      if (data.jsonrpc !== '2.0' || data.id !== id ||
          ('result' in data) === ('error' in data)) throw new Error('Invalid language response');
      if (data.error) {
        const category = {'-32010': 'syntax', '-32011': 'type'}[data.error.code];
        return category ? {kind: 'error', category} :
          {kind: 'failure', message: data.error.message || 'Unexpected language failure'};
      }
      if (typeof data.result?.value !== 'string') throw new Error('Missing formatted value');
      return {kind: 'value', value: data.result.value};
    } catch (error) {
      return {kind: 'failure', message: `Execution unavailable: ${error.message}`};
    } finally { clearTimeout(timeout); }
  }
}

export function matches(expected, actual) {
  if (actual.kind !== expected.kind) return false;
  if (expected.kind === 'value') return actual.value === expected.value;
  return expected.kind === 'error' && actual.category === expected.category;
}

export async function runCollection(collection, execute, onResult = () => {}) {
  // Capture every case before any await. Later edits cannot relabel a result.
  const snapshot = structuredClone(collection);
  const results = [];
  for (const test of snapshot.cases) {
    let actual;
    try { actual = await execute(test.source); }
    catch (error) { actual = {kind: 'failure', message: String(error)}; }
    const result = {collectionId: snapshot.id, collectionRevision: snapshot.revision,
      caseId: test.id, name: test.name, source: test.source, expected: test.expected,
      actual, passed: matches(test.expected, actual)};
    results.push(result);
    onResult(result);
  }
  return results;
}

import assert from 'node:assert/strict';
import test from 'node:test';

import {
  createLatestSearchRequest,
  getSearchViewState,
} from '../src/utils/searchRequest.js';

test('successful search results and empty responses have distinct states', async () => {
  const request = createLatestSearchRequest();

  assert.equal(
    getSearchViewState({ loading: true, error: '', results: [] }),
    'loading',
  );

  const results = await request.run(async () => [{ id: 1 }, { id: 2 }]);
  assert.deepEqual(results, { status: 'success', data: [{ id: 1 }, { id: 2 }] });
  assert.equal(
    getSearchViewState({ loading: false, error: '', results: results.data }),
    'results',
  );

  const empty = await request.run(async () => []);
  assert.deepEqual(empty, { status: 'success', data: [] });
  assert.equal(
    getSearchViewState({ loading: false, error: '', results: empty.data }),
    'empty',
  );
});

test('search failures show an error state instead of the empty state', async () => {
  const request = createLatestSearchRequest();
  const outcome = await request.run(async () => {
    throw new Error('Backend unavailable');
  });

  assert.equal(outcome.status, 'error');
  assert.equal(outcome.error.message, 'Backend unavailable');
  assert.equal(
    getSearchViewState({
      loading: false,
      error: outcome.error.message,
      results: [],
    }),
    'error',
  );
});

test('a late response from an older search cannot replace the latest response', async () => {
  const request = createLatestSearchRequest();
  let resolveOlder;
  let olderSignal;

  const olderRequest = request.run((signal) => {
    olderSignal = signal;
    return new Promise((resolve) => {
      resolveOlder = resolve;
    });
  });
  const latestRequest = request.run(async () => [{ id: 'latest' }]);

  assert.equal(olderSignal.aborted, true);
  assert.deepEqual(await latestRequest, {
    status: 'success',
    data: [{ id: 'latest' }],
  });

  resolveOlder([{ id: 'stale' }]);
  assert.deepEqual(await olderRequest, { status: 'stale' });
});

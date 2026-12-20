import assert from 'node:assert/strict';
import test from 'node:test';
import {
  PREFERRED_LOCALITY_OPTIONS,
  togglePreferredLocality,
} from '../src/utils/preferredLocalities.js';

test('preferred locality options are unique and support selecting multiple localities', () => {
  assert.equal(new Set(PREFERRED_LOCALITY_OPTIONS).size, PREFERRED_LOCALITY_OPTIONS.length);

  const selected = togglePreferredLocality(
    togglePreferredLocality([], 'Whitefield'),
    'Hebbal'
  );
  assert.deepEqual(selected, ['Whitefield', 'Hebbal']);
});

test('toggling an already selected locality removes it without duplicating other selections', () => {
  assert.deepEqual(
    togglePreferredLocality(['Whitefield', 'Hebbal'], 'Whitefield'),
    ['Hebbal']
  );
});

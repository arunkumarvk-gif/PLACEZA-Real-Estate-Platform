import assert from 'node:assert/strict';
import test from 'node:test';
import { getWorkspacePath } from '../src/utils/roleNavigation.js';

test('each PLACEZA role lands on its role-appropriate dashboard', () => {
  assert.equal(getWorkspacePath('buyer'), '/dashboard');
  assert.equal(getWorkspacePath('tenant'), '/dashboard');
  assert.equal(getWorkspacePath('seller'), '/seller/dashboard');
  assert.equal(getWorkspacePath('landlord'), '/seller/dashboard');
  assert.equal(getWorkspacePath('broker'), '/seller/dashboard');
  assert.equal(getWorkspacePath('admin'), '/admin');
});

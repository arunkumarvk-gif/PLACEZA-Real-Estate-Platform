import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';

import {
  validateName,
  validateIndianMobile,
} from '../src/utils/registrationValidation.js';

test('registration form source initializes every field empty', async () => {
  const source = await readFile(new URL('../src/pages/RegisterPage.jsx', import.meta.url), 'utf8');
  assert.match(
    source,
    /useState\(\{\s*full_name:\s*'',\s*email:\s*'',\s*phone:\s*'',\s*password:\s*'',\s*role:\s*'',\s*city:\s*'',\s*\}\)/s,
  );
});

test('registration fields have independent bindings and password is never reused', async () => {
  const source = await readFile(new URL('../src/pages/RegisterPage.jsx', import.meta.url), 'utf8');
  for (const field of ['full_name', 'email', 'phone', 'role', 'city', 'password']) {
    assert.ok(source.includes(`form.${field}`), `missing independent binding for ${field}`);
  }
  const passwordInput = source.match(/<input[\s\S]*?id="registration-password"[\s\S]*?>/)?.[0] || '';
  const cityInput = source.match(/<input[\s\S]*?id="registration-city"[\s\S]*?\/>/)?.[0] || '';
  assert.match(passwordInput, /type="password"/);
  assert.doesNotMatch(cityInput, /type="password"/);
});

test('registration form discourages browser autofill and uses unique names', async () => {
  const source = await readFile(new URL('../src/pages/RegisterPage.jsx', import.meta.url), 'utf8');
  assert.match(source, /<form[\s\S]*autoComplete="off"/);
  for (const field of ['full_name', 'email', 'phone', 'role', 'city', 'password']) {
    assert.ok(source.includes(`name="placeza_registration_${field}"`), `missing unique name for ${field}`);
  }
});

test('full name validation accepts legitimate names and rejects numbers', () => {
  for (const name of ['Arun Kumar', 'Mary Jane', 'Anne-Marie', "O'Connor", '张伟']) {
    assert.equal(validateName(name), '');
  }
  for (const name of ['Arun123', '12345', '@@@', '', '   ']) {
    assert.notEqual(validateName(name), '');
  }
});

test('phone validation remains restrictive', () => {
  assert.equal(validateIndianMobile('9876543210'), '');
  assert.notEqual(validateIndianMobile('1234567457'), '');
  assert.notEqual(validateIndianMobile('987654321'), '');
});


test('homepage keeps requirement submission on its dedicated page', async () => {
  const source = await readFile(new URL('../src/pages/LandingPage.jsx', import.meta.url), 'utf8');
  assert.match(source, /to="\/requirements\/new"|to="\/search"/);
  assert.doesNotMatch(source, /apiRequest\('\/requirements'/);
  assert.doesNotMatch(source, /home-property-requirement/);
});

test('matching results page loads only the selected requirement when an ID is provided', async () => {
  const source = await readFile(new URL('../src/pages/MatchingResultsPage.jsx', import.meta.url), 'utf8');
  assert.match(source, /useSearchParams/);
  assert.match(source, /`\/requirements\/\$\{encodeURIComponent\(requirementId\)\}`/);
});

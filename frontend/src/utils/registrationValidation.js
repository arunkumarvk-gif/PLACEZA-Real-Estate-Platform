export function normalizeName(value) {
  return (value || '').trim().replace(/\s+/g, ' ');
}

export function validateName(value) {
  const name = normalizeName(value);
  if (!name) return 'Name is required.';
  if (name.length < 2) return 'Name must contain at least 2 characters.';

  if (!/^[\p{L}\p{M} '\u2019-]+$/u.test(name)) {
    return 'Name can contain letters, spaces, hyphens, and apostrophes only.';
  }
  if (!/\p{L}/u.test(name)) {
    return 'Name must contain letters.';
  }
  return '';
}

export function normalizeIndianMobile(value) {
  if (!value?.trim()) return null;
  const raw = value.trim();
  if (/[A-Za-z]/.test(raw)) {
    throw new Error('Phone number must contain digits only.');
  }

  const plusCountryCode = raw.startsWith('+');
  let digits = raw.replace(/\D/g, '');
  if (plusCountryCode) {
    if (!digits.startsWith('91')) {
      throw new Error('Supported country code is +91.');
    }
    digits = digits.slice(2);
  } else if (digits.length === 12 && digits.startsWith('91')) {
    digits = digits.slice(2);
  }

  if (digits.length !== 10) {
    throw new Error('Indian mobile number must contain exactly 10 digits.');
  }
  if (!/[6789]/.test(digits[0])) {
    throw new Error('Indian mobile number must start with 6, 7, 8, or 9.');
  }
  return digits;
}

export function validateIndianMobile(value) {
  if (!value?.trim()) return '';
  try {
    normalizeIndianMobile(value);
    return '';
  } catch (error) {
    return error.message;
  }
}

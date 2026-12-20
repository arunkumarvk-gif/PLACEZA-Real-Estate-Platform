const SELLER_ROLES = new Set(['seller', 'landlord', 'broker']);

export function getWorkspacePath(role) {
  if (role === 'admin') return '/admin';
  if (SELLER_ROLES.has(role)) return '/seller/dashboard';
  return '/dashboard';
}

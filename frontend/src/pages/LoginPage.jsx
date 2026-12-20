import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { getWorkspacePath } from '../utils/roleNavigation';

const DEMO_ACCOUNTS = [
  { label: 'Buyer', email: 'buyer@placeza.demo' },
  { label: 'Tenant', email: 'tenant@placeza.demo' },
  { label: 'Seller', email: 'seller@placeza.demo' },
  { label: 'Landlord', email: 'landlord@placeza.demo' },
  { label: 'Broker', email: 'broker@placeza.demo' },
  { label: 'Admin', email: 'admin@placeza.demo' },
];

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const user = await login(email, password);
      navigate(getWorkspacePath(user.role));
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="container" style={{ maxWidth: '540px' }}>
      <div className="card card-accent">
        <h1 style={{ marginTop: 0 }}>Sign In to PLACEZA</h1>
        {error && <div className="alert alert-error">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label htmlFor="login-email">Email</label>
            <input
              id="login-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@placeza.demo"
            />
          </div>
          <div className="form-group">
            <label htmlFor="login-password">Password</label>
            <input
              id="login-password"
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter your account password"
            />
          </div>
          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? 'Signing In...' : 'Login'}
          </button>
        </form>

        <div style={{ marginTop: '1.25rem', paddingTop: '1rem', borderTop: '1px solid var(--border)' }}>
          <p className="muted" style={{ fontSize: '0.85rem', marginBottom: '0.5rem' }}>
            Demo Account Email Quick-Fill (enter the local demo password configured in your environment):
          </p>
          <div className="row">
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.email}
                type="button"
                className="btn btn-secondary"
                onClick={() => {
                  setEmail(acc.email);
                  document.getElementById('login-password')?.focus();
                }}
              >
                {acc.label}
              </button>
            ))}
          </div>
        </div>

        <p className="muted" style={{ marginTop: '1rem' }}>
          Need an account? <Link to="/register">Register here</Link>.
        </p>
      </div>
    </div>
  );
}

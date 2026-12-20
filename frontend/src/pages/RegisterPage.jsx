import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import {
  normalizeIndianMobile,
  normalizeName,
  validateIndianMobile,
  validateName,
} from '../utils/registrationValidation';
import { getWorkspacePath } from '../utils/roleNavigation';

export default function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    phone: '',
    password: '',
    role: '',
    city: '',
  });
  const [error, setError] = useState('');
  const [fieldErrors, setFieldErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    const nameError = validateName(form.full_name);
    const phoneError = validateIndianMobile(form.phone);
    setFieldErrors({ full_name: nameError, phone: phoneError });
    if (nameError || phoneError) return;

    let normalizedPhone = null;
    try {
      normalizedPhone = normalizeIndianMobile(form.phone);
    } catch (err) {
      setError(err.message);
      return;
    }

    setSubmitting(true);
    try {
      const user = await register({
        ...form,
        full_name: normalizeName(form.full_name),
        phone: normalizedPhone,
      });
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
        <h1 style={{ marginTop: 0 }}>Create PLACEZA Account</h1>
        <p className="muted">Register as a Buyer, Tenant, Seller, Landlord, or Broker.</p>

        {error && <div className="alert alert-error">{error}</div>}

        <form
          onSubmit={handleSubmit}
          autoComplete="off"
        >
          <div className="form-group">
            <label htmlFor="registration-full-name">Full Name</label>
            <input
              id="registration-full-name"
              name="placeza_registration_full_name"
              type="text"
              autoComplete="off"
              required
              minLength={2}
              value={form.full_name}
              onChange={(e) => {
                const fullName = e.target.value;
                setForm((current) => ({ ...current, full_name: fullName }));
                setFieldErrors((current) => ({ ...current, full_name: validateName(fullName) }));
              }}
            />
            {fieldErrors.full_name && <small className="form-error">{fieldErrors.full_name}</small>}
          </div>
          <div className="form-group">
            <label htmlFor="registration-email">Email</label>
            <input
              id="registration-email"
              name="placeza_registration_email"
              type="email"
              autoComplete="off"
              required
              value={form.email}
              onChange={(e) => setForm((current) => ({ ...current, email: e.target.value }))}
            />
          </div>
          <div className="form-group">
            <label htmlFor="registration-phone">Phone (kept private on backend)</label>
            <input
              id="registration-phone"
              name="placeza_registration_phone"
              type="tel"
              autoComplete="off"
              value={form.phone}
              onChange={(e) => {
                const phone = e.target.value;
                setForm((current) => ({ ...current, phone }));
                setFieldErrors((current) => ({ ...current, phone: validateIndianMobile(phone) }));
              }}
            />
            {fieldErrors.phone && <small className="form-error">{fieldErrors.phone}</small>}
          </div>
          <div className="form-group">
            <label htmlFor="registration-role">Role</label>
            <select
              id="registration-role"
              name="placeza_registration_role"
              autoComplete="off"
              required
              value={form.role}
              onChange={(e) => setForm((current) => ({ ...current, role: e.target.value }))}
            >
              <option value="">Select a role</option>
              <option value="buyer">Buyer</option>
              <option value="tenant">Tenant</option>
              <option value="seller">Seller</option>
              <option value="landlord">Landlord</option>
              <option value="broker">Broker</option>
            </select>
          </div>
          <div className="form-group">
            <label htmlFor="registration-city">City</label>
            <input
              id="registration-city"
              name="placeza_registration_city"
              type="text"
              autoComplete="off"
              required
              value={form.city}
              onChange={(e) => setForm((current) => ({ ...current, city: e.target.value }))}
            />
          </div>
          <div className="form-group">
            <label htmlFor="registration-password">Password (min 8 characters)</label>
            <input
              id="registration-password"
              name="placeza_registration_password"
              type="password"
              autoComplete="new-password"
              required
              minLength={8}
              value={form.password}
              onChange={(e) => setForm((current) => ({ ...current, password: e.target.value }))}
            />
          </div>
          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? 'Creating Account...' : 'Register'}
          </button>
        </form>

        <p className="muted" style={{ marginTop: '1rem' }}>
          Already registered? <Link to="/login">Log in here</Link>.
        </p>
      </div>
    </div>
  );
}

import { useEffect, useState } from 'react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function ProfilePage() {
  const { user, setUser, logout } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [phone, setPhone] = useState(user?.phone || '');
  const [city, setCity] = useState(user?.city || 'Bengaluru');
  const [statusMsg, setStatusMsg] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    if (user) {
      setFullName(user.full_name || '');
      setPhone(user.phone || '');
      setCity(user.city || 'Bengaluru');
    }
  }, [user]);

  if (!user) return null;

  const saveProfile = async (e) => {
    e.preventDefault();
    setError('');
    setStatusMsg('');
    try {
      const updated = await apiRequest('/users/me', {
        method: 'PUT',
        body: JSON.stringify({ full_name: fullName, phone, city }),
      });
      setUser(updated);
      setStatusMsg('Profile updated successfully.');
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="container" style={{ maxWidth: '600px' }}>
      <div className="card card-accent">
        <h1 style={{ marginTop: 0 }}>Profile &amp; Account Settings</h1>
        <p className="muted">
          Email: <strong>{user.email}</strong> · Role:{' '}
          <span className="badge">{user.role.toUpperCase()}</span>
        </p>

        {error && <div className="alert alert-error">{error}</div>}
        {statusMsg && <div className="alert alert-success">{statusMsg}</div>}

        <form onSubmit={saveProfile}>
          <div className="form-group">
            <label htmlFor="profile-full-name">Full Name</label>
            <input id="profile-full-name" required value={fullName} onChange={(e) => setFullName(e.target.value)} />
          </div>
          <div className="form-group">
            <label htmlFor="profile-phone">Phone (protected on backend)</label>
            <input id="profile-phone" value={phone} onChange={(e) => setPhone(e.target.value)} />
          </div>
          <div className="form-group">
            <label htmlFor="profile-city">City</label>
            <input id="profile-city" required value={city} onChange={(e) => setCity(e.target.value)} />
          </div>
          <div className="between">
            <button type="submit" className="btn btn-primary">
              Save Changes
            </button>
            <button type="button" className="btn btn-danger" onClick={logout}>
              Logout &amp; Invalidate Session
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

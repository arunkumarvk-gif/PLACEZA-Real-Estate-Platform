import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiRequest, formatINR } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function SellerDashboardPage() {
  const { user } = useAuth();
  const [inbox, setInbox] = useState([]);
  const [history, setHistory] = useState([]);
  const [listings, setListings] = useState([]);
  const [error, setError] = useState('');

  useEffect(() => {
    Promise.all([
      apiRequest('/matches/seller-inbox'),
      apiRequest('/seller-responses/history'),
      apiRequest('/properties/mine'),
    ])
      .then(([m, h, l]) => {
        setInbox(m);
        setHistory(h);
        setListings(l);
      })
      .catch((err) => setError(err.message));
  }, []);

  const pending = inbox.filter((m) => m.status === 'pending_seller').length;
  const roleName = user?.role === 'landlord' ? 'Landlord' : user?.role === 'broker' ? 'Broker' : 'Seller';
  const roleDescription = user?.role === 'landlord'
    ? 'Manage rental properties, respond to tenant requirements and control rental-detail disclosure.'
    : user?.role === 'broker'
      ? 'Oversee authorized listings, coordinate customer opportunities and manage seller-approved disclosures.'
      : 'Manage your property listings, review buyer opportunities and control property-detail disclosure.';

  return (
    <main className="dashboard-page">
      <div className="dashboard-heading">
        <div>
          <div className="dashboard-eyebrow">PLACEZA / {roleName} WORKSPACE</div>
          <h1>{roleName} dashboard</h1>
          <p>{roleDescription}</p>
        </div>
        <div className="row">
          <Link to="/notifications" className="btn btn-secondary">
            Notifications
          </Link>
          <Link to="/listings" className="btn btn-primary">
            Manage My Listings
          </Link>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <section className="dashboard-stats">
        <div className="card dashboard-stat"><div className="dashboard-stat-icon">⌂</div><div><div className="dashboard-stat-label">{user?.role === 'broker' ? 'Authorized listings' : 'My listings'}</div><div className="dashboard-stat-value">{listings.length}</div></div></div>
        <div className="card dashboard-stat"><div className="dashboard-stat-icon">◷</div><div><div className="dashboard-stat-label">Pending decisions</div><div className="dashboard-stat-value">{pending}</div></div></div>
        <div className="card dashboard-stat"><div className="dashboard-stat-icon">✓</div><div><div className="dashboard-stat-label">Recorded responses</div><div className="dashboard-stat-value">{history.length}</div></div></div>
        <div className="card dashboard-stat"><div className="dashboard-stat-icon">✉</div><div><div className="dashboard-stat-label">Matching opportunities</div><div className="dashboard-stat-value">{inbox.length}</div></div></div>
      </section>

      <div className="dashboard-section-title"><h2>Matching opportunities inbox</h2><span className="badge badge-warn">{pending} awaiting your decision</span></div>
      {inbox.length === 0 ? (
        <div className="card">No matching opportunities received yet.</div>
      ) : (
        inbox.map((m) => (
          <div key={m.id} className="card" style={{ marginBottom: '1rem' }}>
            <div className="between">
              <div className="row">
                <span className={`badge ${m.match_type === 'exact' ? 'badge-exact' : 'badge-close'}`}>
                  {m.match_type.toUpperCase()} · Score {m.score}
                </span>
                <span className="badge badge-warn">{m.status}</span>
              </div>
              <Link to={`/seller/matches/${m.id}`} className="btn btn-primary">
                Review &amp; Decide →
              </Link>
            </div>
            <h3 style={{ margin: '0.5rem 0 0.25rem' }}>{m.property.title}</h3>
            <p className="muted" style={{ margin: 0 }}>
              Customer: {m.customer_alias} · Price: {formatINR(m.property.price)}
            </p>
            <p style={{ marginTop: '0.4rem' }}>
              <strong>Requirement Summary:</strong> {m.requirement_summary}
            </p>
          </div>
        ))
      )}

      <div className="dashboard-section-title" style={{ marginTop: '1.75rem' }}><h2>Decision history</h2></div>
      <div className="card dashboard-table-wrap">
        {history.length === 0 ? (
          <p className="muted">No seller decisions recorded yet.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Match ID</th>
                <th>Decision</th>
                <th>Approved Fields</th>
                <th>Notes</th>
                <th>Responded At</th>
              </tr>
            </thead>
            <tbody>
              {history.map((r) => (
                <tr key={r.id}>
                  <td>#{r.match_id}</td>
                  <td>
                    <span className="badge">{r.decision}</span>
                  </td>
                  <td>{r.approved_fields.join(', ') || 'None'}</td>
                  <td>{r.clarification_prompt || r.notes || '—'}</td>
                  <td>{new Date(r.responded_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </main>
  );
}

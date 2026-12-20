import { useEffect, useState } from 'react';
import { apiRequest, formatINR } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function AdminDashboardPage() {
  const { user: currentUser } = useAuth();
  const [stats, setStats] = useState(null);
  const [users, setUsers] = useState([]);
  const [properties, setProperties] = useState([]);
  const [matches, setMatches] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [aiLogs, setAiLogs] = useState([]);
  const [error, setError] = useState('');
  const [statusMsg, setStatusMsg] = useState('');

  const loadAll = async () => {
    try {
      const [s, u, p, m, au, ai] = await Promise.all([
        apiRequest('/admin/stats'),
        apiRequest('/admin/users'),
        apiRequest('/admin/properties'),
        apiRequest('/admin/matches'),
        apiRequest('/admin/audit-logs'),
        apiRequest('/admin/ai-logs'),
      ]);
      setStats(s);
      setUsers(u);
      setProperties(p);
      setMatches(m);
      setAuditLogs(au);
      setAiLogs(ai);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const toggleUserActive = async (u) => {
    setError('');
    setStatusMsg('');
    try {
      await apiRequest(`/admin/users/${u.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_active: !u.is_active }),
      });
      setStatusMsg(`Updated user #${u.id} active status.`);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const updatePropertyStatus = async (propId, nextStatus) => {
    setError('');
    setStatusMsg('');
    try {
      await apiRequest(
        `/admin/properties/${propId}/status?listing_status=${encodeURIComponent(nextStatus)}`,
        { method: 'PATCH' }
      );
      setStatusMsg(`Property #${propId} status updated to '${nextStatus}'.`);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <main className="dashboard-page">
      <div className="dashboard-heading">
        <div>
          <div className="dashboard-eyebrow">PLACEZA / ADMINISTRATION</div>
          <h1>Platform overview</h1>
          <p>Monitor users, property listings, matching decisions, disclosures and AI activity.</p>
        </div>
        <span className="badge badge-exact">Governance workspace</span>
      </div>
      {error && <div className="alert alert-error">{error}</div>}
      {statusMsg && <div className="alert alert-success">{statusMsg}</div>}

      {stats && (
        <div className="dashboard-stats">
          <div className="card dashboard-stat"><div className="dashboard-stat-icon">♙</div><div><div className="dashboard-stat-label">Registered users</div><div className="dashboard-stat-value">{stats.total_users}</div></div></div>
          <div className="card dashboard-stat"><div className="dashboard-stat-icon">⌂</div><div><div className="dashboard-stat-label">Active properties</div><div className="dashboard-stat-value">{stats.active_properties}</div></div></div>
          <div className="card dashboard-stat"><div className="dashboard-stat-icon">✧</div><div><div className="dashboard-stat-label">Total matches</div><div className="dashboard-stat-value">{stats.total_matches}</div></div></div>
          <div className="card dashboard-stat"><div className="dashboard-stat-icon">✓</div><div><div className="dashboard-stat-label">Approved disclosures</div><div className="dashboard-stat-value">{stats.approved_disclosures}</div></div></div>
        </div>
      )}

      <h2>User Governance</h2>
      <div className="card" style={{ overflowX: 'auto', marginBottom: '1.5rem' }}>
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Name</th>
              <th>Email</th>
              <th>Role</th>
              <th>Status</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.id}>
                <td>#{u.id}</td>
                <td>{u.full_name}</td>
                <td>{u.email}</td>
                <td>
                  <span className="badge">{u.role}</span>
                </td>
                <td>{u.is_active ? 'Active' : 'Disabled'}</td>
                <td>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    disabled={currentUser?.id === u.id}
                    onClick={() => toggleUserActive(u)}
                  >
                    {currentUser?.id === u.id ? 'Current Admin' : u.is_active ? 'Deactivate' : 'Activate'}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2>Property Listing Review</h2>
      <div className="card" style={{ overflowX: 'auto', marginBottom: '1.5rem' }}>
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Title</th>
              <th>Locality</th>
              <th>Price</th>
              <th>Sample</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {properties.map((p) => (
              <tr key={p.id}>
                <td>#{p.id}</td>
                <td>{p.title}</td>
                <td>{p.locality}</td>
                <td>{formatINR(p.price)}</td>
                <td>{p.is_sample_data ? 'Sample' : 'User'}</td>
                <td>
                  <select
                    aria-label={`Listing status for ${p.title}`}
                    value={p.listing_status}
                    onChange={(e) => updatePropertyStatus(p.id, e.target.value)}
                  >
                    <option value="active">active</option>
                    <option value="under_review">under_review</option>
                    <option value="inactive">inactive</option>
                    <option value="archived">archived</option>
                  </select>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2>Matching &amp; Disclosure Monitoring</h2>
      <div className="card" style={{ overflowX: 'auto', marginBottom: '1.5rem' }}>
        {matches.length === 0 ? (
          <p className="muted">No matches recorded yet.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Match</th>
                <th>Property</th>
                <th>Customer</th>
                <th>Type / Score</th>
                <th>Seller Status</th>
                <th>Disclosed</th>
              </tr>
            </thead>
            <tbody>
              {matches.map((m) => (
                <tr key={m.id}>
                  <td>#{m.id}</td>
                  <td>{m.property.title}</td>
                  <td>{m.customer_alias || `User #${m.requirement_id}`}</td>
                  <td>
                    {m.match_type} ({m.score})
                  </td>
                  <td>
                    <span className="badge">{m.status}</span>
                  </td>
                  <td>{m.disclosure?.is_disclosed ? 'Yes' : 'No'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="grid grid-2">
        <div className="card" style={{ overflowX: 'auto' }}>
          <h2 style={{ marginTop: 0 }}>Recent Audit Logs</h2>
          <table>
            <thead>
              <tr>
                <th>Action</th>
                <th>Actor Role</th>
                <th>Resource</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {auditLogs.slice(0, 15).map((log) => (
                <tr key={log.id}>
                  <td>{log.action}</td>
                  <td>{log.actor_role || 'anon'}</td>
                  <td>
                    {log.resource_type} #{log.resource_id}
                  </td>
                  <td>{log.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="card" style={{ overflowX: 'auto' }}>
          <h2 style={{ marginTop: 0 }}>AI Agent Activity</h2>
          <table>
            <thead>
              <tr>
                <th>Agent</th>
                <th>Provider</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {aiLogs.slice(0, 15).map((a) => (
                <tr key={a.id}>
                  <td>{a.agent_name}</td>
                  <td>{a.provider}</td>
                  <td>{a.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </main>
  );
}

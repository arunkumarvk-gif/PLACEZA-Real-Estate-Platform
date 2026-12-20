import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';

const roleCopy = {
  buyer: { title: 'Your property search, made simpler.', subtitle: 'Track your requirements, discover suitable homes and review seller-approved matches.' },
  tenant: { title: 'Find a place that feels right.', subtitle: 'Manage rental requirements, compare options and follow seller-approved opportunities.' },
};

export default function UserDashboardPage() {
  const { user } = useAuth();
  const [requirements, setRequirements] = useState([]);
  const [matches, setMatches] = useState([]);
  const [enquiries, setEnquiries] = useState([]);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    Promise.allSettled([
      apiRequest('/requirements'),
      apiRequest('/matches'),
      apiRequest('/enquiries'),
    ]).then((results) => {
      if (!active) return;
      const [requirementsResult, matchesResult, enquiriesResult] = results;
      if (requirementsResult.status === 'fulfilled') {
        setRequirements(requirementsResult.value);
      }
      if (matchesResult.status === 'fulfilled') setMatches(matchesResult.value);
      if (enquiriesResult.status === 'fulfilled') setEnquiries(enquiriesResult.value);
      if (results.some((result) => result.status === 'rejected')) {
        setError('Some dashboard information could not be loaded. Please refresh and try again.');
      }
    });
    return () => { active = false; };
  }, []);

  if (!user) return null;
  const approvedCount = matches.filter((m) => m.status === 'accepted').length;
  const copy = roleCopy[user.role] || roleCopy.buyer;

  return (
    <main className="dashboard-page">
      <div className="dashboard-heading">
        <div>
          <div className="dashboard-eyebrow">PLACEZA / {user.role}</div>
          <h1>Good to see you, {user.full_name?.split(' ')[0]}.</h1>
          <p>{copy.title} {copy.subtitle}</p>
        </div>
        <Link to="/requirements/new" className="btn btn-primary">＋ Submit a requirement</Link>
      </div>

      <section className="dashboard-hero">
        <div className="dashboard-eyebrow">BENGALURU PROPERTY DISCOVERY</div>
        <h2>The right property starts with the right match.</h2>
        <p>Tell PLACEZA what matters to you. We rank exact matches first and keep restricted property details private until the authorized listing manager approves disclosure.</p>
        <div className="row" style={{ marginTop: '1.1rem' }}>
          <Link to="/search" className="btn btn-dashboard-light">Explore properties →</Link>
          <Link to="/assistant" className="btn btn-hero-ghost">Ask PLACEZA AI</Link>
        </div>
      </section>

      {error && <div className="alert alert-error">{error}</div>}

      <section className="dashboard-stats">
        <div className="card dashboard-stat"><div className="dashboard-stat-icon">⌂</div><div><div className="dashboard-stat-label">My requirements</div><div className="dashboard-stat-value">{requirements.length}</div></div></div>
        <div className="card dashboard-stat"><div className="dashboard-stat-icon">✧</div><div><div className="dashboard-stat-label">Property matches</div><div className="dashboard-stat-value">{matches.length}</div></div></div>
        <div className="card dashboard-stat"><div className="dashboard-stat-icon">✓</div><div><div className="dashboard-stat-label">Seller approved</div><div className="dashboard-stat-value">{approvedCount}</div></div></div>
        <div className="card dashboard-stat"><div className="dashboard-stat-icon">✉</div><div><div className="dashboard-stat-label">My enquiries</div><div className="dashboard-stat-value">{enquiries.length}</div></div></div>
      </section>

      <section className="dashboard-columns">
        <div className="card">
          <div className="dashboard-section-title"><h2>Recent requirements</h2><Link to="/matches">View matches →</Link></div>
          {requirements.length === 0 ? <div className="dashboard-callout"><strong>Your property journey starts here.</strong><p className="muted" style={{ marginBottom: 0 }}>Submit your first requirement in plain English and PLACEZA will structure your criteria.</p></div> : requirements.slice(0, 5).map((req) => (
            <div className="dashboard-list-item" key={req.id}>
              <div><strong>Requirement #{req.id}</strong><p className="muted" style={{ margin: '.2rem 0 0', fontSize: '.88rem' }}>{req.raw_text}</p></div>
              <span className="badge">{req.status}</span>
            </div>
          ))}
        </div>
        <div className="card">
          <div className="dashboard-section-title"><h2>Quick actions</h2></div>
          <div className="dashboard-actions">
            <Link className="dashboard-action" to="/search"><span className="dashboard-action-icon">⌕</span>Search properties</Link>
            <Link className="dashboard-action" to="/requirements/new"><span className="dashboard-action-icon">＋</span>Submit requirement</Link>
            <Link className="dashboard-action" to="/compare"><span className="dashboard-action-icon">⇄</span>Compare properties</Link>
            <Link className="dashboard-action" to="/enquiries"><span className="dashboard-action-icon">✉</span>Track enquiries</Link>
            <Link className="dashboard-action" to="/notifications"><span className="dashboard-action-icon">◉</span>Notifications</Link>
            <Link className="dashboard-action" to="/documents"><span className="dashboard-action-icon">▤</span>My documents</Link>
            <Link className="dashboard-action" to="/assistant"><span className="dashboard-action-icon">✧</span>AI assistant</Link>
          </div>
          <div className="dashboard-callout" style={{ marginTop: '1rem' }}><strong>Your privacy matters.</strong><p className="muted" style={{ margin: '.25rem 0 0', fontSize: '.88rem' }}>Private property details are shared only after the authorized listing manager approves the match.</p></div>
        </div>
      </section>
    </main>
  );
}

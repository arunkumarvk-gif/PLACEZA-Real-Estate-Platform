import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { apiRequest, formatINR } from '../api/client';

const DISCLOSURE_OPTIONS = [
  { key: 'full_address', label: 'Full Street Address' },
  { key: 'owner_contact_note', label: 'Owner / Broker Contact Note' },
  { key: 'viewing_instructions', label: 'Viewing Instructions' },
];

export default function SellerMatchDetailPage() {
  const { id } = useParams();
  const [match, setMatch] = useState(null);
  const [notes, setNotes] = useState('');
  const [clarificationPrompt, setClarificationPrompt] = useState('');
  const [approvedFields, setApprovedFields] = useState([
    'full_address',
    'owner_contact_note',
    'viewing_instructions',
  ]);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [busy, setBusy] = useState(false);

  const loadMatch = () =>
    apiRequest(`/matches/${id}`)
      .then(setMatch)
      .catch((err) => setError(err.message));

  useEffect(() => {
    loadMatch();
  }, [id]);

  const toggleField = (key) => {
    setApprovedFields((prev) =>
      prev.includes(key) ? prev.filter((x) => x !== key) : [...prev, key]
    );
  };

  const submitDecision = async (decision) => {
    setError('');
    setSuccess('');
    setBusy(true);
    try {
      const updated = await apiRequest(`/seller-responses/matches/${id}`, {
        method: 'POST',
        body: JSON.stringify({
          decision,
          notes,
          clarification_prompt: decision === 'clarification_requested' ? clarificationPrompt : null,
          approved_fields: decision === 'accepted' ? approvedFields : [],
        }),
      });
      setMatch(updated);
      setSuccess(`Decision '${decision}' recorded and enforced by backend disclosure policy.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const revokeDisclosure = async () => {
    setError('');
    setSuccess('');
    setBusy(true);
    try {
      await apiRequest(`/disclosures/match/${id}/revoke`, { method: 'POST' });
      await loadMatch();
      setSuccess('Disclosure revoked. Restricted property fields are now locked again.');
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  if (!match) {
    return (
      <div className="container">
        {error ? <div className="alert alert-error">{error}</div> : <p className="muted">Loading...</p>}
      </div>
    );
  }

  return (
    <div className="container" style={{ maxWidth: '860px' }}>
      <Link to="/seller/dashboard" className="btn btn-secondary" style={{ marginBottom: '1rem' }}>
        ← Back to Seller Dashboard
      </Link>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      <div className="card card-accent" style={{ marginBottom: '1.25rem' }}>
        <div className="between">
          <h1 style={{ margin: 0 }}>Match Request #{match.id}</h1>
          <span className="badge badge-warn">Current Status: {match.status}</span>
        </div>
        <p className="muted">
          Property: <strong>{match.property.title}</strong> ({formatINR(match.property.price)})
        </p>
        <p>
          <strong>Customer Alias (Private Contact Protected):</strong> {match.customer_alias}
        </p>
        <p>
          <strong>Customer Requirement:</strong> {match.requirement_summary}
        </p>
        <p>
          <strong>Match Analysis ({match.match_type.toUpperCase()} · {match.score}):</strong>{' '}
          {match.explanation}
        </p>
      </div>

      <div className="card" style={{ marginBottom: '1.25rem' }}>
        <h2 style={{ marginTop: 0 }}>Seller Decision &amp; Disclosure Controls</h2>
        <div className="form-group" role="group" aria-labelledby="disclosure-fields-label">
          <p id="disclosure-fields-label" className="form-group-label">Select Fields to Disclose if Accepted</p>
          <div className="row">
            {DISCLOSURE_OPTIONS.map((opt) => (
              <label key={opt.key} className="badge" style={{ cursor: 'pointer', gap: '0.4rem' }}>
                <input
                  type="checkbox"
                  style={{ width: 'auto' }}
                  checked={approvedFields.includes(opt.key)}
                  onChange={() => toggleField(opt.key)}
                />
                {opt.label}
              </label>
            ))}
          </div>
        </div>

        <div className="form-group">
          <label htmlFor="seller-decision-notes">Decision Notes (optional)</label>
          <textarea
            id="seller-decision-notes"
            rows={2}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Notes for audit record or viewing schedule..."
          />
        </div>

        <div className="form-group">
          <label htmlFor="seller-clarification-question">Clarification Question (required if requesting clarification; does NOT approve disclosure)</label>
          <input
            id="seller-clarification-question"
            value={clarificationPrompt}
            onChange={(e) => setClarificationPrompt(e.target.value)}
            placeholder="e.g., Preferred move-in date or family size?"
          />
        </div>

        <div className="row">
          <button
            type="button"
            className="btn btn-success"
            disabled={busy}
            onClick={() => submitDecision('accepted')}
          >
            Accept &amp; Approve Disclosure
          </button>
          <button
            type="button"
            className="btn btn-warning"
            disabled={busy}
            onClick={() => submitDecision('clarification_requested')}
          >
            Request Clarification
          </button>
          <button
            type="button"
            className="btn btn-danger"
            disabled={busy}
            onClick={() => submitDecision('rejected')}
          >
            Reject &amp; Block Disclosure
          </button>
          {match.disclosure?.is_disclosed && (
            <button
              type="button"
              className="btn btn-secondary"
              disabled={busy}
              onClick={revokeDisclosure}
            >
              Revoke Disclosure
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

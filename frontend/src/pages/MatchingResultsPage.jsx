import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { apiRequest, formatINR } from '../api/client';
import PropertyImage from '../components/PropertyImage';
import { getPropertyImage, getPropertyImageAlt } from '../components/propertyImages';

export default function MatchingResultsPage() {
  const [searchParams] = useSearchParams();
  const requirementId = searchParams.get('requirementId');
  const [matches, setMatches] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const endpoint = requirementId
      ? `/requirements/${encodeURIComponent(requirementId)}`
      : '/matches';
    apiRequest(endpoint)
      .then((data) => setMatches(requirementId ? (data.matches || []) : data))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [requirementId]);

  const uniqueMatchesByProperty = Array.from(
    matches.reduce((byProperty, match) => {
      const propertyId = match.property_id ?? match.property?.id;
      const current = byProperty.get(propertyId);
      if (
        !current ||
        (match.match_type === 'exact' && current.match_type !== 'exact') ||
        (match.match_type === current.match_type && match.score > current.score)
      ) {
        byProperty.set(propertyId, match);
      }
      return byProperty;
    }, new Map()).values()
  ).sort((a, b) =>
    (a.match_type === 'exact' ? 0 : 1) - (b.match_type === 'exact' ? 0 : 1) ||
    b.score - a.score ||
    (a.property_id ?? a.property?.id) - (b.property_id ?? b.property?.id)
  );
  const exactMatches = uniqueMatchesByProperty.filter((m) => m.match_type === 'exact');
  const closeMatches = uniqueMatchesByProperty.filter((m) => m.match_type === 'close');

  const renderMatch = (m) => (
    <div key={m.id} className="card" style={{ marginBottom: '1rem' }}>
      <PropertyImage
        src={getPropertyImage(m.property)}
        alt={getPropertyImageAlt(m.property)}
        className="prop-img"
      />
      <div className="between" style={{ marginBottom: '0.5rem' }}>
        <div className="row">
          <span className={`badge ${m.match_type === 'exact' ? 'badge-exact' : 'badge-close'}`}>
            {m.match_type === 'exact'
              ? `EXACT MATCH · Score ${m.score}`
              : `CLOSEST AVAILABLE · Score ${m.score}`}
          </span>
          <span
            className={`badge ${
              m.status === 'accepted'
                ? 'badge-exact'
                : m.status === 'rejected'
                ? 'badge-danger'
                : 'badge-warn'
            }`}
          >
            Seller Status: {m.status}
          </span>
        </div>
        <strong className="match-price">
          {formatINR(m.property.price)}
          {m.property.transaction_type === 'rent' ? '/mo' : ''}
        </strong>
      </div>

      <h3 style={{ margin: '0.25rem 0' }}>{m.property.title}</h3>
      <p className="muted" style={{ margin: '0 0 0.5rem' }}>
        {m.property.locality}, {m.property.city} · {m.property.area_sqft} sq.ft
      </p>
      {m.property.is_sample_data && (
        <div className="alert alert-warn">
          Demo listing — not represented as a live or verified real property.
        </div>
      )}
      <p className="muted" style={{ marginBottom: '0.5rem' }}>
        Source: {m.property.is_sample_data ? 'PLACEZA demo seed' : 'Property database'}
        {' · Verification: '}
        {m.property.verification_status || 'Not available'}
      </p>
      <p style={{ fontSize: '0.92rem' }}>{m.explanation}</p>

      {m.status === 'accepted' && m.disclosure?.is_disclosed ? (
        <div className="alert alert-success">
          <strong>Seller Approved Disclosure:</strong>
          <div>Full Address: {m.property.full_address || 'Not included'}</div>
          <div>Owner Contact Note: {m.property.owner_contact_note || 'Not included'}</div>
          <div>Viewing Instructions: {m.property.viewing_instructions || 'Not included'}</div>
        </div>
      ) : m.status === 'clarification_requested' && m.responses?.length > 0 ? (
        <div className="alert alert-warn">
          <strong>Seller Requested Clarification (Not Approved):</strong>{' '}
          {m.responses[0].clarification_prompt}
        </div>
      ) : (
        <div className="alert alert-info">
          Restricted property address and contact details remain locked until seller approval.
        </div>
      )}

      <div className="row">
        <Link to={`/properties/${m.property.id}`} className="btn btn-secondary">
          Open Property Page &amp; Enquire
        </Link>
        {m.status === 'clarification_requested' && (
          <Link to="/requirements/new" className="btn btn-primary">
            Update / Clarify Requirement
          </Link>
        )}
      </div>
    </div>
  );

  return (
    <div className="container">
      <div className="between" style={{ marginBottom: '1rem' }}>
        <div>
          <h1 style={{ margin: 0 }}>Property Matching Results</h1>
          <p className="muted" style={{ margin: '0.25rem 0 0' }}>
            Exact matches are always prioritized ahead of close matches.
          </p>
        </div>
        <Link to="/requirements/new" className="btn btn-primary">
          + New Requirement
        </Link>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {loading ? (
        <p className="muted">Loading matches...</p>
      ) : matches.length === 0 ? (
        <div className="card">No matches yet. Submit a property requirement first.</div>
      ) : (
        <>
          <h2>Exact Matches ({exactMatches.length})</h2>
          {exactMatches.length === 0 ? (
            <p className="muted">No exact matches found for your current requirements.</p>
          ) : (
            exactMatches.map(renderMatch)
          )}

          {exactMatches.length === 0 && closeMatches.length > 0 && (
            <div className="alert alert-warn">
              We couldn't find an exact match for your requirements. Here are the closest available properties in Bengaluru.
            </div>
          )}
          <h2 style={{ marginTop: '1.5rem' }}>Closest Available ({closeMatches.length})</h2>
          {closeMatches.length === 0 ? (
            <p className="muted">No closest alternatives found.</p>
          ) : (
            closeMatches.map(renderMatch)
          )}
        </>
      )}
    </div>
  );
}

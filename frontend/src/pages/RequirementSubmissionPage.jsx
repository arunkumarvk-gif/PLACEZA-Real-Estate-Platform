import { useState } from 'react';
import { Link } from 'react-router-dom';
import { apiRequest } from '../api/client';
import {
  PREFERRED_LOCALITY_OPTIONS,
  togglePreferredLocality,
} from '../utils/preferredLocalities';

function PreferredLocalitySelector({ idPrefix, selectedLocalities, onToggle }) {
  return (
    <div className="form-group" role="group" aria-label="Preferred Bengaluru localities">
      <p style={{ marginBottom: '0.5rem' }}>
        <strong>Preferred Localities</strong>
        <span className="muted"> (optional; select any that suit you)</span>
      </p>
      <div className="row">
        {PREFERRED_LOCALITY_OPTIONS.map((locality) => {
          const inputId = `${idPrefix}-${locality.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`;
          return (
            <label
              key={locality}
              htmlFor={inputId}
              className="badge"
              style={{ cursor: 'pointer', gap: '0.4rem' }}
            >
              <input
                id={inputId}
                type="checkbox"
                style={{ width: 'auto' }}
                checked={selectedLocalities.includes(locality)}
                onChange={() => onToggle(locality)}
              />
              {locality}
            </label>
          );
        })}
      </div>
    </div>
  );
}

export default function RequirementSubmissionPage() {
  const [rawText, setRawText] = useState('');
  const [mandatoryFields, setMandatoryFields] = useState([]);
  const [preferredLocalities, setPreferredLocalities] = useState([]);
  const [localitySelectionChanged, setLocalitySelectionChanged] = useState(false);
  const [clarifyInput, setClarifyInput] = useState('');
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const toggleMandatory = (field) => {
    setMandatoryFields((prev) =>
      prev.includes(field) ? prev.filter((x) => x !== field) : [...prev, field]
    );
  };

  const toggleLocality = (locality) => {
    setPreferredLocalities((current) => togglePreferredLocality(current, locality));
    setLocalitySelectionChanged(true);
  };

  const applyRequirementResult = (data) => {
    setResult(data);
    setPreferredLocalities(data.criteria?.preferred_localities || []);
    setLocalitySelectionChanged(false);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const body = {
        raw_text: rawText,
        mandatory_fields: mandatoryFields,
      };
      if (localitySelectionChanged) {
        body.preferred_localities = preferredLocalities;
      }
      const data = await apiRequest('/requirements', {
        method: 'POST',
        body: JSON.stringify(body),
      });
      applyRequirementResult(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleClarify = async (e) => {
    e.preventDefault();
    if (!result) return;
    setError('');
    setLoading(true);
    try {
      const body = { additional_details: clarifyInput };
      if (localitySelectionChanged) {
        body.preferred_localities = preferredLocalities;
      }
      const data = await apiRequest(`/requirements/${result.id}/clarify`, {
        method: 'POST',
        body: JSON.stringify(body),
      });
      applyRequirementResult(data);
      setClarifyInput('');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="container" style={{ maxWidth: '860px' }}>
      <div className="card card-accent" style={{ marginBottom: '1.5rem' }}>
        <h1 style={{ marginTop: 0 }}>Describe Your Property Requirement</h1>
        <p className="muted">
          Write in natural English. Our Property Requirement Matching Agent extracts structured
          criteria, checks mandatory rules, classifies Exact vs Close matches, and routes
          matching opportunities to sellers for approval.
        </p>

        {error && <div className="alert alert-error">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label htmlFor="requirement-raw-text">Natural-Language Requirement</label>
            <textarea
              id="requirement-raw-text"
              rows={4}
              required
              minLength={10}
              value={rawText}
              onChange={(e) => setRawText(e.target.value)}
            />
          </div>

          <PreferredLocalitySelector
            idPrefix="requirement-locality"
            selectedLocalities={preferredLocalities}
            onToggle={toggleLocality}
          />

          <div className="form-group" role="group" aria-labelledby="mandatory-fields-label">
            <p id="mandatory-fields-label" className="form-group-label">Strict Mandatory Constraints (in addition to Category &amp; Transaction Type)</p>
            <div className="row">
              {['locality', 'max_budget', 'bedrooms'].map((f) => (
                <label
                  key={f}
                  className="badge"
                  style={{ cursor: 'pointer', gap: '0.4rem' }}
                >
                  <input
                    type="checkbox"
                    style={{ width: 'auto' }}
                    checked={mandatoryFields.includes(f)}
                    onChange={() => toggleMandatory(f)}
                  />
                  {f}
                </label>
              ))}
            </div>
          </div>

          <div className="row">
            <button type="submit" className="btn btn-primary" disabled={loading}>
              {loading ? 'Analyzing & Matching...' : 'Analyze Requirement & Find Matches'}
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setRawText('')}
            >
              Clear Requirement
            </button>
          </div>
        </form>
      </div>

      {result && (
        <div className="card">
          <div className="between">
            <h2 style={{ marginTop: 0 }}>Extracted Criteria &amp; Status</h2>
            <span className="badge badge-close">{result.status}</span>
          </div>
          <p>
            <strong>AI Summary:</strong> {result.ai_summary}
          </p>

          {result.criteria && (
            <div className="row" style={{ marginBottom: '1rem' }}>
              <span className="badge">Category: {result.criteria.property_category || 'Missing'}</span>
              <span className="badge">Transaction: {result.criteria.transaction_type || 'Missing'}</span>
              <span className="badge">
                Localities: {result.criteria.preferred_localities?.join(', ') || 'Any'}
              </span>
              <span className="badge">
                Budget: ₹{result.criteria.min_budget || 0} – ₹{result.criteria.max_budget || 'Any'}
              </span>
              <span className="badge">BHK: {result.criteria.bedrooms ?? 'Any'}</span>
            </div>
          )}

          {result.clarification_questions?.length > 0 && (
            <div className="alert alert-warn">
              <strong>Clarification Needed:</strong>
              <ul style={{ marginBottom: 0 }}>
                {result.clarification_questions.map((q, i) => (
                  <li key={i}>{q}</li>
                ))}
              </ul>
            </div>
          )}

          {result.status === 'needs_clarification' && (
            <form onSubmit={handleClarify} style={{ marginTop: '1rem' }}>
              <div className="form-group">
                <label htmlFor="requirement-clarification">Provide Missing Details</label>
                <input
                  id="requirement-clarification"
                  required
                  value={clarifyInput}
                  onChange={(e) => setClarifyInput(e.target.value)}
                  placeholder="e.g., Residential 2 BHK apartment for rent in Whitefield under ₹30,000"
                />
              </div>
              <PreferredLocalitySelector
                idPrefix="clarification-locality"
                selectedLocalities={preferredLocalities}
                onToggle={toggleLocality}
              />
              <button type="submit" className="btn btn-primary" disabled={loading}>
                Submit Clarification &amp; Match
              </button>
            </form>
          )}

          {result.matches && (
            <div style={{ marginTop: '1rem' }}>
              <div className="between">
                <h3>Matches Generated: {result.matches.length}</h3>
                <Link to={`/matches?requirementId=${result.id}`} className="btn btn-primary">
                  View Ranked Matches →
                </Link>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

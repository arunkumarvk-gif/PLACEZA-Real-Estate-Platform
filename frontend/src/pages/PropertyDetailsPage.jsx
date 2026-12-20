import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { apiRequest, formatINR } from '../api/client';
import { useAuth } from '../context/AuthContext';
import PropertyImage from '../components/PropertyImage';
import {
  getPropertyGallery,
  getPropertyImage,
  getPropertyImageAlt,
} from '../components/propertyImages';

export default function PropertyDetailsPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const [property, setProperty] = useState(null);
  const [priceAnalysis, setPriceAnalysis] = useState(null);
  const [verification, setVerification] = useState(null);
  const [subject, setSubject] = useState('');
  const [message, setMessage] = useState('');
  const [statusMsg, setStatusMsg] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    apiRequest(`/properties/${id}`)
      .then(setProperty)
      .catch((err) => setError(err.message));
  }, [id]);

  const runAgent = async (taskType) => {
    setError('');
    try {
      const res = await apiRequest('/ai/coordinate', {
        method: 'POST',
        body: JSON.stringify({ task_type: taskType, property_id: Number(id) }),
      });
      if (taskType === 'analyze_price') setPriceAnalysis(res);
      else setVerification(res);
    } catch (err) {
      setError(err.message);
    }
  };

  const submitEnquiry = async (e) => {
    e.preventDefault();
    setError('');
    setStatusMsg('');
    try {
      await apiRequest('/enquiries', {
        method: 'POST',
        body: JSON.stringify({ property_id: Number(id), subject, message }),
      });
      setStatusMsg('Enquiry submitted safely without exposing your private contact details.');
      setSubject('');
      setMessage('');
    } catch (err) {
      setError(err.message);
    }
  };

  if (error && !property) {
    return (
      <div className="container">
        <div className="alert alert-error">{error}</div>
      </div>
    );
  }
  if (!property) {
    return (
      <div className="container">
        <p className="muted">Loading property details...</p>
      </div>
    );
  }

  const isUnlocked =
    property.disclosure_status === 'seller_approved' ||
    property.disclosure_status === 'owner_or_authorized_manager';
  const gallery = getPropertyGallery(property);

  return (
    <div className="container">
      {property.is_sample_data && (
        <div className="alert alert-warn">{property.sample_notice}</div>
      )}
      {error && <div className="alert alert-error">{error}</div>}
      {statusMsg && <div className="alert alert-success">{statusMsg}</div>}

      <div className="grid grid-2">
        <div className="card">
          <PropertyImage
            src={getPropertyImage(property)}
            alt={getPropertyImageAlt(property)}
            className="prop-img property-detail-image"
            style={{ height: '240px' }}
          />
          {gallery.length > 0 && (
            <div className="property-gallery" aria-label="Property image gallery">
              {gallery.map((imageUrl) => (
                <PropertyImage
                  key={imageUrl}
                  src={imageUrl}
                  alt={getPropertyImageAlt(property, 'property view')}
                  className="property-gallery-image"
                />
              ))}
            </div>
          )}
          {property.is_sample_data && (
            <p className="muted" style={{ fontSize: '0.82rem', marginBottom: '0.75rem' }}>
              Images are AI-generated illustrations, not photographs of this property. This listing
              and its price are fictional and unverified.
            </p>
          )}
          <div className="row" style={{ marginBottom: '0.5rem' }}>
            <span className="badge badge-close">
              {property.property_category} · {property.transaction_type}
            </span>
            <span className="badge">{property.furnishing}</span>
          </div>
          <h1 style={{ margin: '0.25rem 0' }}>{property.title}</h1>
          <p className="muted">
            {property.locality}, {property.city}
            {property.landmark ? ` • Landmark: ${property.landmark}` : ''}
          </p>
          <p className="property-detail-price">
            {formatINR(property.price)}
            {property.transaction_type === 'rent' ? ' / month' : ''}
          </p>
          <p>{property.description}</p>
          <div className="row" style={{ marginTop: '0.75rem' }}>
            <span className="badge">{property.area_sqft} sq.ft</span>
            {property.bedrooms !== null && <span className="badge">{property.bedrooms} BHK</span>}
            {property.bathrooms !== null && <span className="badge">{property.bathrooms} Baths</span>}
          </div>
          {property.amenities?.length > 0 && (
            <p className="muted" style={{ marginTop: '0.75rem' }}>
              Amenities: {property.amenities.join(', ')}
            </p>
          )}
        </div>

        <div className="grid" style={{ gap: '1.25rem' }}>
          <div className="card card-accent">
            <h2 style={{ marginTop: 0 }}>Seller-Approved Disclosure Status</h2>
            {isUnlocked ? (
              <div>
                <div className="alert alert-success">
                  Disclosure Status: <strong>{property.disclosure_status}</strong>
                </div>
                <p>
                  <strong>Full Address:</strong>{' '}
                  {property.full_address || 'Not included in seller approval fields'}
                </p>
                <p>
                  <strong>Owner Contact Note:</strong>{' '}
                  {property.owner_contact_note || 'Not disclosed by seller'}
                </p>
                <p>
                  <strong>Viewing Instructions:</strong>{' '}
                  {property.viewing_instructions || 'Not disclosed by seller'}
                </p>
                <p className="muted" style={{ fontSize: '0.82rem' }}>
                  Note: Seller approval grants viewing of selected fields only and is not proof of
                  legal ownership.
                </p>
              </div>
            ) : (
              <div className="alert alert-info">
                <strong>Restricted Until Seller Approval:</strong> Exact street address, private
                owner contact notes, and viewing instructions are withheld by backend policy until
                you match with this property and the authorized seller accepts your request.
              </div>
            )}

            {user && (
              <div className="row" style={{ marginTop: '0.75rem' }}>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => runAgent('analyze_price')}
                >
                  Run Price Analysis Agent
                </button>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => runAgent('verify_listing')}
                >
                  Run Listing Verification Agent
                </button>
              </div>
            )}
          </div>

          {priceAnalysis && (
            <div className="card">
              <div className="between">
                <h3 style={{ marginTop: 0 }}>{priceAnalysis.agent_name}</h3>
                <span className="badge">{priceAnalysis.provider}</span>
              </div>
              <p>{priceAnalysis.result.narrative}</p>
              <p className="muted" style={{ fontSize: '0.82rem' }}>
                {priceAnalysis.disclaimer}
              </p>
            </div>
          )}

          {verification && (
            <div className="card">
              <div className="between">
                <h3 style={{ marginTop: 0 }}>{verification.agent_name}</h3>
                <span className="badge">
                  Completeness: {verification.result.completeness_score}%
                </span>
              </div>
              {verification.result.warnings?.length > 0 ? (
                <ul>
                  {verification.result.warnings.map((w, idx) => (
                    <li key={idx}>{w}</li>
                  ))}
                </ul>
              ) : (
                <p className="muted">No completeness or duplicate warnings detected.</p>
              )}
              <p className="muted" style={{ fontSize: '0.82rem' }}>
                {verification.disclaimer}
              </p>
            </div>
          )}

          {user && (
            <form className="card" onSubmit={submitEnquiry}>
              <h3 style={{ marginTop: 0 }}>Send Enquiry</h3>
              <div className="form-group">
                <label htmlFor="enquiry-subject">Subject</label>
                <input
                  id="enquiry-subject"
                  required
                  minLength={3}
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  placeholder="Question about availability or parking"
                />
              </div>
              <div className="form-group">
                <label htmlFor="enquiry-message">Message</label>
                <textarea
                  id="enquiry-message"
                  rows={3}
                  required
                  minLength={5}
                  value={message}
                  onChange={(e) => setMessage(e.target.value)}
                />
              </div>
              <button type="submit" className="btn btn-primary">
                Send Enquiry
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}

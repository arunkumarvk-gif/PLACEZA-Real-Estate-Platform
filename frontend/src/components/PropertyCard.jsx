import { Link } from 'react-router-dom';
import { formatINR } from '../api/client';
import PropertyImage from './PropertyImage';
import { getPropertyImage, getPropertyImageAlt } from './propertyImages';

export default function PropertyCard({ property, selectedForCompare, onToggleCompare }) {
  const imageUrl = getPropertyImage(property);
  const isDisclosed = property.disclosure_status === 'seller_approved' || property.disclosure_status === 'owner_or_authorized_manager';

  return (
    <article className="card property-card">
      <div className="property-card-media"><PropertyImage src={imageUrl} alt={getPropertyImageAlt(property)} className="prop-img" />
        <span className="property-type-pill">{property.property_category} · {property.transaction_type}</span>
        {property.is_sample_data && <span className="sample-pill">Sample listing</span>}
      </div>
      <div className="property-card-content">
        <div className="property-card-price">{formatINR(property.price)}{property.transaction_type === 'rent' && <small>/ month</small>}</div>
        <h3>{property.title}</h3>
        <p className="property-location"><span aria-hidden="true">⌖</span> {property.locality}, {property.city}{property.landmark ? ` · ${property.landmark}` : ''}</p>
        <div className="property-facts"><span>{property.bedrooms ? `${property.bedrooms} BHK` : 'Property'}</span><i /><span>{property.area_sqft} sq.ft</span><i /><span>{property.property_type || property.property_category}</span></div>
        <div className="property-card-footer">
          <span className={`badge ${isDisclosed ? 'badge-exact' : 'privacy-pill'}`}>{isDisclosed ? 'Details approved' : 'Private details protected'}</span>
          <div className="property-card-actions"><Link to={`/properties/${property.id}`} className="btn btn-primary">View details <span>↗</span></Link>
            {onToggleCompare && <button type="button" className={`btn ${selectedForCompare ? 'btn-success' : 'btn-secondary'}`} onClick={() => onToggleCompare(property.id)}>{selectedForCompare ? 'Compared ✓' : '+ Compare'}</button>}
          </div>
        </div>
      </div>
    </article>
  );
}

import { useEffect, useState } from 'react';
import { apiRequest } from '../api/client';
import PropertyCard from '../components/PropertyCard';
import { useAuth } from '../context/AuthContext';

const INITIAL_FORM = {
  title: '',
  description: '',
  property_category: 'residential',
  property_type: 'residential_apartment',
  transaction_type: 'rent',
  locality: 'Whitefield',
  landmark: '',
  full_address: '',
  owner_contact_note: '',
  viewing_instructions: '',
  price: 28000,
  security_deposit: 100000,
  bedrooms: 2,
  bathrooms: 2,
  area_sqft: 1200,
  furnishing: 'semi_furnished',
  amenities: 'Covered Parking, Lift, Power Backup',
};

export default function ListingsPage() {
  const { user } = useAuth();
  const canManage = user && ['seller', 'landlord', 'broker', 'admin'].includes(user.role);

  const [listings, setListings] = useState([]);
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [form, setForm] = useState(INITIAL_FORM);

  const loadListings = async () => {
    try {
      const data = await apiRequest(canManage ? '/properties/mine' : '/properties');
      setListings(data);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadListings();
  }, [user]);

  const startCreate = () => {
    setEditingId(null);
    setForm(INITIAL_FORM);
    setShowForm((s) => !s);
  };

  const startEdit = (prop) => {
    setEditingId(prop.id);
    setForm({
      title: prop.title,
      description: prop.description,
      property_category: prop.property_category,
      property_type: prop.property_type,
      transaction_type: prop.transaction_type,
      locality: prop.locality,
      landmark: prop.landmark || '',
      full_address: prop.full_address || '',
      owner_contact_note: prop.owner_contact_note || '',
      viewing_instructions: prop.viewing_instructions || '',
      price: prop.price,
      security_deposit: prop.security_deposit ?? '',
      bedrooms: prop.bedrooms ?? 0,
      bathrooms: prop.bathrooms ?? 0,
      area_sqft: prop.area_sqft,
      furnishing: prop.furnishing,
      amenities: (prop.amenities || []).join(', '),
    });
    setShowForm(true);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    try {
      const payload = {
        ...form,
        price: Number(form.price),
        security_deposit: form.security_deposit !== '' ? Number(form.security_deposit) : null,
        bedrooms: form.bedrooms !== '' ? Number(form.bedrooms) : null,
        bathrooms: form.bathrooms !== '' ? Number(form.bathrooms) : null,
        area_sqft: Number(form.area_sqft),
        amenities: form.amenities
          .split(',')
          .map((x) => x.trim())
          .filter(Boolean),
      };

      if (editingId) {
        await apiRequest(`/properties/${editingId}`, {
          method: 'PUT',
          body: JSON.stringify(payload),
        });
        setSuccess(`Listing #${editingId} updated successfully.`);
      } else {
        await apiRequest('/properties', {
          method: 'POST',
          body: JSON.stringify(payload),
        });
        setSuccess('Property listing created successfully.');
      }

      setShowForm(false);
      setEditingId(null);
      setForm(INITIAL_FORM);
      await loadListings();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleArchive = async (propId) => {
    setError('');
    setSuccess('');
    try {
      await apiRequest(`/properties/${propId}`, { method: 'DELETE' });
      setSuccess(`Listing #${propId} archived.`);
      await loadListings();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="container">
      <div className="between" style={{ marginBottom: '1rem' }}>
        <div>
          <h1 style={{ margin: 0 }}>
            {canManage ? 'My Managed Property Listings' : 'Bengaluru Property Listings'}
          </h1>
          <p className="muted" style={{ margin: '0.25rem 0 0' }}>
            Restricted fields (exact address &amp; contact notes) are protected by backend disclosure rules.
          </p>
        </div>
        {canManage && (
          <button type="button" className="btn btn-primary" onClick={startCreate}>
            {showForm ? 'Cancel' : '+ Add New Listing'}
          </button>
        )}
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      {showForm && canManage && (
        <form className="card card-accent" style={{ marginBottom: '1.5rem' }} onSubmit={handleSubmit}>
          <h2 style={{ marginTop: 0 }}>
            {editingId ? `Edit Listing #${editingId}` : 'Publish New Bengaluru Listing'}
          </h2>
          <div className="grid grid-2">
            <div className="form-group">
              <label htmlFor="listing-title">Title</label>
              <input
                id="listing-title"
                required
                minLength={5}
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                placeholder="e.g., 2 BHK Bright Apartment near Whitefield Metro"
              />
            </div>
            <div className="form-group">
              <label htmlFor="listing-locality">Locality (Bengaluru)</label>
              <input
                id="listing-locality"
                required
                value={form.locality}
                onChange={(e) => setForm({ ...form, locality: e.target.value })}
              />
            </div>
            <div className="form-group">
              <label htmlFor="listing-category">Category</label>
              <select
                id="listing-category"
                value={form.property_category}
                onChange={(e) => setForm({ ...form, property_category: e.target.value })}
              >
                <option value="residential">Residential</option>
                <option value="commercial">Commercial</option>
              </select>
            </div>
            <div className="form-group">
              <label htmlFor="listing-type">Property Type</label>
              <select
                id="listing-type"
                value={form.property_type}
                onChange={(e) => setForm({ ...form, property_type: e.target.value })}
              >
                <option value="residential_apartment">Residential Apartment</option>
                <option value="independent_house">Independent House</option>
                <option value="villa">Villa</option>
                <option value="commercial_office">Commercial Office</option>
                <option value="commercial_retail">Commercial Retail</option>
              </select>
            </div>
            <div className="form-group">
              <label htmlFor="listing-transaction">Transaction Type</label>
              <select
                id="listing-transaction"
                value={form.transaction_type}
                onChange={(e) => setForm({ ...form, transaction_type: e.target.value })}
              >
                <option value="rent">Rent</option>
                <option value="sale">Sale</option>
              </select>
            </div>
            <div className="form-group">
              <label htmlFor="listing-price">Price (INR — Monthly Rent or Sale Total)</label>
              <input
                id="listing-price"
                type="number"
                required
                value={form.price}
                onChange={(e) => setForm({ ...form, price: e.target.value })}
              />
            </div>
            <div className="form-group">
              <label htmlFor="listing-area">Area (sq.ft)</label>
              <input
                id="listing-area"
                type="number"
                required
                value={form.area_sqft}
                onChange={(e) => setForm({ ...form, area_sqft: e.target.value })}
              />
            </div>
            <div className="form-group">
              <label htmlFor="listing-bedrooms">Bedrooms (0 for commercial)</label>
              <input
                id="listing-bedrooms"
                type="number"
                min={0}
                value={form.bedrooms}
                onChange={(e) => setForm({ ...form, bedrooms: e.target.value })}
              />
            </div>
            <div className="form-group">
              <label htmlFor="listing-landmark">Public Landmark (visible before approval)</label>
              <input
                id="listing-landmark"
                value={form.landmark}
                onChange={(e) => setForm({ ...form, landmark: e.target.value })}
                placeholder="Near ITPL Main Gate"
              />
            </div>
            <div className="form-group">
              <label htmlFor="listing-address">Full Address (RESTRICTED until seller approval)</label>
              <input
                id="listing-address"
                required
                value={form.full_address}
                onChange={(e) => setForm({ ...form, full_address: e.target.value })}
                placeholder="Flat 402, Tower B, Exact Street..."
              />
            </div>
            <div className="form-group">
              <label htmlFor="listing-contact-note">Owner Contact Note (RESTRICTED until approval)</label>
              <input
                id="listing-contact-note"
                value={form.owner_contact_note}
                onChange={(e) => setForm({ ...form, owner_contact_note: e.target.value })}
              />
            </div>
            <div className="form-group">
              <label htmlFor="listing-viewing-instructions">Viewing Instructions (RESTRICTED until approval)</label>
              <input
                id="listing-viewing-instructions"
                value={form.viewing_instructions}
                onChange={(e) => setForm({ ...form, viewing_instructions: e.target.value })}
              />
            </div>
          </div>
          <div className="form-group">
            <label htmlFor="listing-description">Description</label>
            <textarea
              id="listing-description"
              rows={3}
              required
              minLength={10}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
            />
          </div>
          <div className="form-group">
            <label htmlFor="listing-amenities">Amenities (comma-separated)</label>
            <input
              id="listing-amenities"
              value={form.amenities}
              onChange={(e) => setForm({ ...form, amenities: e.target.value })}
            />
          </div>
          <button type="submit" className="btn btn-primary">
            {editingId ? 'Save Listing Changes' : 'Publish Listing'}
          </button>
        </form>
      )}

      <div className="grid grid-3">
        {listings.map((prop) => (
          <div key={prop.id}>
            <PropertyCard property={prop} />
            {canManage && (
              <div className="row" style={{ marginTop: '0.5rem' }}>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => startEdit(prop)}
                >
                  Edit
                </button>
                {prop.listing_status !== 'archived' && (
                  <button
                    type="button"
                    className="btn btn-danger"
                    onClick={() => handleArchive(prop.id)}
                  >
                    Archive
                  </button>
                )}
                <span className="badge">{prop.listing_status}</span>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

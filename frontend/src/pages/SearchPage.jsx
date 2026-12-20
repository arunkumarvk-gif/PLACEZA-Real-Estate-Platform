import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiRequest } from '../api/client';
import PropertyCard from '../components/PropertyCard';
import { createLatestSearchRequest, getSearchViewState } from '../utils/searchRequest';

export default function SearchPage() {
  const navigate = useNavigate();
  const [filters, setFilters] = useState({
    q: '',
    property_category: '',
    transaction_type: '',
    locality: '',
    min_price: '',
    max_price: '',
    bedrooms: '',
  });
  const [results, setResults] = useState([]);
  const [compareIds, setCompareIds] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const searchRequest = useRef(null);
  if (searchRequest.current === null) {
    searchRequest.current = createLatestSearchRequest();
  }

  const runSearch = async (e) => {
    if (e) e.preventDefault();
    setLoading(true);
    setError('');
    setResults([]);
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, val]) => {
      if (val !== '') params.append(key, val);
    });

    const outcome = await searchRequest.current.run((signal) =>
      apiRequest(`/search?${params.toString()}`, { signal })
    );
    if (outcome.status === 'stale') return;

    if (outcome.status === 'error') {
      setError(
        outcome.error instanceof Error && outcome.error.message
          ? outcome.error.message
          : 'Unable to search properties. Please try again.'
      );
    } else if (!Array.isArray(outcome.data)) {
      setError('Search returned an unexpected response. Please try again.');
    } else {
      setResults(outcome.data);
    }
    setLoading(false);
  };

  useEffect(() => {
    void runSearch();
    return () => searchRequest.current?.cancel();
  }, []);

  const viewState = getSearchViewState({ loading, error, results });

  const toggleCompare = (id) => {
    setCompareIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 4 ? [...prev, id] : prev
    );
  };

  return (
    <div className="container">
      <div className="between" style={{ marginBottom: '1rem' }}>
        <h1 style={{ margin: 0 }}>Search Bengaluru Properties</h1>
        {compareIds.length >= 2 && (
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => navigate(`/compare?ids=${compareIds.join(',')}`)}
          >
            Compare {compareIds.length} Selected →
          </button>
        )}
      </div>

      <form className="card" style={{ marginBottom: '1.5rem' }} onSubmit={runSearch}>
        <div className="grid grid-4">
          <div className="form-group">
            <label htmlFor="search-keyword">Keyword</label>
            <input
              id="search-keyword"
              value={filters.q}
              onChange={(e) => setFilters({ ...filters, q: e.target.value })}
              placeholder="Whitefield, metro, office..."
            />
          </div>
          <div className="form-group">
            <label htmlFor="search-category">Category</label>
            <select
              id="search-category"
              value={filters.property_category}
              onChange={(e) => setFilters({ ...filters, property_category: e.target.value })}
            >
              <option value="">All Categories</option>
              <option value="residential">Residential</option>
              <option value="commercial">Commercial</option>
            </select>
          </div>
          <div className="form-group">
            <label htmlFor="search-transaction">Transaction</label>
            <select
              id="search-transaction"
              value={filters.transaction_type}
              onChange={(e) => setFilters({ ...filters, transaction_type: e.target.value })}
            >
              <option value="">Sale &amp; Rent</option>
              <option value="rent">Rent</option>
              <option value="sale">Sale</option>
            </select>
          </div>
          <div className="form-group">
            <label htmlFor="search-locality">Locality</label>
            <input
              id="search-locality"
              value={filters.locality}
              onChange={(e) => setFilters({ ...filters, locality: e.target.value })}
              placeholder="Whitefield, HSR Layout..."
            />
          </div>
          <div className="form-group">
            <label htmlFor="search-min-price">Min Price (₹)</label>
            <input
              id="search-min-price"
              type="number"
              value={filters.min_price}
              onChange={(e) => setFilters({ ...filters, min_price: e.target.value })}
            />
          </div>
          <div className="form-group">
            <label htmlFor="search-max-price">Max Price (₹)</label>
            <input
              id="search-max-price"
              type="number"
              value={filters.max_price}
              onChange={(e) => setFilters({ ...filters, max_price: e.target.value })}
            />
          </div>
          <div className="form-group">
            <label htmlFor="search-bedrooms">Bedrooms (BHK)</label>
            <input
              id="search-bedrooms"
              type="number"
              min={0}
              value={filters.bedrooms}
              onChange={(e) => setFilters({ ...filters, bedrooms: e.target.value })}
            />
          </div>
          <div className="form-group" style={{ justifyContent: 'flex-end' }}>
            <button type="submit" className="btn btn-primary">
              Apply Filters
            </button>
          </div>
        </div>
      </form>

      {viewState === 'error' && <div className="alert alert-error" role="alert">{error}</div>}
      {viewState === 'loading' ? (
        <p className="muted" role="status">Searching properties...</p>
      ) : viewState === 'empty' ? (
        <div className="card" role="status">No properties matched those filters.</div>
      ) : viewState === 'results' ? (
        <div className="grid grid-3">
          {results.map((prop) => (
            <PropertyCard
              key={prop.id}
              property={prop}
              selectedForCompare={compareIds.includes(prop.id)}
              onToggleCompare={toggleCompare}
            />
          ))}
        </div>
      ) : null}
    </div>
  );
}

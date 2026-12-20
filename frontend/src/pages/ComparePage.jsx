import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { apiRequest, formatINR } from '../api/client';
import PropertyImage from '../components/PropertyImage';
import { getPropertyImage, getPropertyImageAlt } from '../components/propertyImages';

export default function ComparePage() {
  const [searchParams] = useSearchParams();
  const [allProperties, setAllProperties] = useState([]);
  const [selectedIds, setSelectedIds] = useState(() => {
    const raw = searchParams.get('ids');
    return raw ? raw.split(',').map(Number).filter(Boolean) : [];
  });
  const [comparison, setComparison] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    apiRequest('/properties')
      .then((list) => {
        setAllProperties(list);
        if (selectedIds.length < 2 && list.length >= 2) {
          setSelectedIds([list[0].id, list[1].id]);
        }
      })
      .catch((err) => setError(err.message));
  }, []);

  const runCompare = async () => {
    setError('');
    try {
      const res = await apiRequest('/compare', {
        method: 'POST',
        body: JSON.stringify({ property_ids: selectedIds }),
      });
      setComparison(res);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    if (selectedIds.length >= 2) {
      runCompare();
    } else {
      setComparison(null);
    }
  }, [selectedIds.join(',')]);

  const toggleId = (id) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 4 ? [...prev, id] : prev
    );
  };

  return (
    <div className="container">
      <h1 style={{ marginTop: 0 }}>Compare Bengaluru Properties</h1>
      <p className="muted">
        Select 2 to 4 properties below. Restricted addresses remain masked unless approved by the seller.
      </p>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="card" style={{ marginBottom: '1.5rem' }}>
        <div className="row">
          {allProperties.map((p) => (
            <button
              key={p.id}
              type="button"
              className={`btn ${selectedIds.includes(p.id) ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => toggleId(p.id)}
            >
              #{p.id} {p.locality} ({formatINR(p.price)})
            </button>
          ))}
        </div>
      </div>

      {comparison && (
        <div className="card" style={{ overflowX: 'auto' }}>
          <table>
            <thead>
              <tr>
                <th>Attribute</th>
                {comparison.properties.map((p) => (
                  <th key={p.id}>
                    <PropertyImage
                      src={getPropertyImage(p)}
                      alt={getPropertyImageAlt(p)}
                      style={{
                        width: '100%',
                        height: '120px',
                        objectFit: 'cover',
                        borderRadius: '8px',
                      }}
                    />
                    <div>{p.title}</div>
                    {p.is_sample_data && (
                      <small className="muted">AI-generated illustrative image</small>
                    )}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>Category / Transaction</td>
                {comparison.properties.map((p) => (
                  <td key={p.id}>
                    {p.property_category} / {p.transaction_type}
                  </td>
                ))}
              </tr>
              <tr>
                <td>Locality</td>
                {comparison.properties.map((p) => (
                  <td key={p.id}>{p.locality}</td>
                ))}
              </tr>
              <tr>
                <td>Price</td>
                {comparison.properties.map((p) => (
                  <td key={p.id}>{formatINR(p.price)}</td>
                ))}
              </tr>
              <tr>
                <td>Area</td>
                {comparison.properties.map((p) => (
                  <td key={p.id}>{p.area_sqft} sq.ft</td>
                ))}
              </tr>
              <tr>
                <td>Indicative Rate / sq.ft</td>
                {comparison.properties.map((p) => (
                  <td key={p.id}>{formatINR(comparison.price_per_sqft[p.id])}</td>
                ))}
              </tr>
              <tr>
                <td>Bedrooms</td>
                {comparison.properties.map((p) => (
                  <td key={p.id}>{p.bedrooms ?? 'N/A'}</td>
                ))}
              </tr>
              <tr>
                <td>Furnishing</td>
                {comparison.properties.map((p) => (
                  <td key={p.id}>{p.furnishing}</td>
                ))}
              </tr>
              <tr>
                <td>Disclosure Status</td>
                {comparison.properties.map((p) => (
                  <td key={p.id}>{p.disclosure_status}</td>
                ))}
              </tr>
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

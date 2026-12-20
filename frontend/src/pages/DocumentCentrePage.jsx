import { useEffect, useState } from 'react';
import { apiRequest } from '../api/client';

export default function DocumentCentrePage() {
  const [docs, setDocs] = useState([]);
  const [file, setFile] = useState(null);
  const [propertyId, setPropertyId] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [uploading, setUploading] = useState(false);

  const loadDocs = () =>
    apiRequest('/documents')
      .then(setDocs)
      .catch((err) => setError(err.message));

  useEffect(() => {
    loadDocs();
  }, []);

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file) return;
    setError('');
    setSuccess('');
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      if (propertyId) fd.append('property_id', propertyId);
      await apiRequest('/documents/upload', { method: 'POST', body: fd });
      setSuccess('Document uploaded outside public directories and processed by Agent 4.');
      setFile(null);
      await loadDocs();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="container">
      <h1 style={{ marginTop: 0 }}>Document Centre (Document Processing Agent)</h1>
      <div className="alert alert-warn">
        Uploaded files are stored in a private backend directory outside public frontend paths.
        AI summaries are assistive only and never constitute legal verification or authenticity proof.
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      <form className="card card-accent" style={{ marginBottom: '1.5rem' }} onSubmit={handleUpload}>
        <h2 style={{ marginTop: 0 }}>Upload Property Document (.txt, .md, .csv, .json, .pdf)</h2>
        <div className="grid grid-2">
          <div className="form-group">
            <label htmlFor="document-file">Select Document (Max 5 MB)</label>
            <input
              id="document-file"
              type="file"
              accept=".txt,.md,.csv,.json,.pdf"
              required
              onChange={(e) => setFile(e.target.files?.[0] || null)}
            />
          </div>
          <div className="form-group">
            <label htmlFor="document-property-id">Optional Property ID</label>
            <input
              id="document-property-id"
              type="number"
              value={propertyId}
              onChange={(e) => setPropertyId(e.target.value)}
              placeholder="e.g., 1"
            />
          </div>
        </div>
        <button type="submit" className="btn btn-primary" disabled={uploading}>
          {uploading ? 'Uploading & Processing...' : 'Upload & Summarize'}
        </button>
      </form>

      <div className="grid">
        {docs.map((d) => (
          <div key={d.id} className="card">
            <div className="between">
              <strong>{d.original_filename}</strong>
              <span className="badge">{Math.round(d.file_size_bytes / 1024)} KB</span>
            </div>
            <p style={{ marginTop: '0.5rem' }}>
              <strong>Summary:</strong> {d.ai_summary}
            </p>
            {d.flags?.length > 0 && (
              <div className="alert alert-warn">
                <strong>Flags:</strong> {d.flags.join(' | ')}
              </div>
            )}
            <p className="muted" style={{ fontSize: '0.82rem' }}>
              {d.disclaimer}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}

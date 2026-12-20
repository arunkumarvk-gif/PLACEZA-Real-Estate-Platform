import { useEffect, useState } from 'react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function EnquiriesPage() {
  const { user } = useAuth();
  const [enquiries, setEnquiries] = useState([]);
  const [aiSummary, setAiSummary] = useState(null);
  const [replyMap, setReplyMap] = useState({});
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const load = () =>
    apiRequest('/enquiries')
      .then(setEnquiries)
      .catch((err) => setError(err.message));

  useEffect(() => {
    load();
  }, []);

  const canReply = user && ['seller', 'landlord', 'broker', 'admin'].includes(user.role);
  const isSellerView = user && ['seller', 'landlord', 'broker'].includes(user.role);

  const sendReply = async (enquiryId) => {
    setError('');
    setSuccess('');
    try {
      await apiRequest(`/enquiries/${enquiryId}/reply`, {
        method: 'POST',
        body: JSON.stringify({
          status: 'resolved',
          reply_text: replyMap[enquiryId] || 'Thank you for your enquiry.',
        }),
      });
      setSuccess(`Replied to Enquiry #${enquiryId}.`);
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const runCustomerAgent = async () => {
    setError('');
    try {
      const res = await apiRequest('/ai/coordinate', {
        method: 'POST',
        body: JSON.stringify({ task_type: 'summarize_enquiries' }),
      });
      setAiSummary(res);
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="container">
      <div className="between" style={{ marginBottom: '1rem' }}>
        <h1 style={{ margin: 0 }}>Enquiry Management</h1>
        <button type="button" className="btn btn-secondary" onClick={runCustomerAgent}>
          Run Customer Management Agent Summary
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      {aiSummary && (
        <div className="card card-accent" style={{ marginBottom: '1.25rem' }}>
          <div className="between">
            <h3 style={{ marginTop: 0 }}>{aiSummary.agent_name}</h3>
            <span className="badge">{aiSummary.provider}</span>
          </div>
          <p>{aiSummary.result.summary}</p>
        </div>
      )}

      {enquiries.length === 0 ? (
        <div className="card">No enquiries found. Open any property page to submit an enquiry.</div>
      ) : (
        enquiries.map((e) => (
          <div key={e.id} className="card" style={{ marginBottom: '1rem' }}>
            <div className="between">
              <strong>
                #{e.id} · {e.subject}
              </strong>
              <span className="badge">{e.status}</span>
            </div>
            <p className="muted" style={{ margin: '0.25rem 0' }}>
              Property: {e.property_title || `#${e.property_id}`}
              {isSellerView
                ? ' · Customer identity withheld'
                : e.customer_name
                  ? ` · From: ${e.customer_name}`
                  : ''}
            </p>
            <p>{e.message}</p>
            {e.reply_text && (
              <div className="alert alert-success">
                <strong>Reply:</strong> {e.reply_text}
              </div>
            )}
            {canReply && (
              <div className="row" style={{ marginTop: '0.5rem' }}>
                <input
                  aria-label={`Reply to enquiry #${e.id}`}
                  style={{ flex: 1 }}
                  placeholder="Write a reply..."
                  value={replyMap[e.id] || ''}
                  onChange={(ev) => setReplyMap({ ...replyMap, [e.id]: ev.target.value })}
                />
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => sendReply(e.id)}
                >
                  Send Reply
                </button>
              </div>
            )}
          </div>
        ))
      )}
    </div>
  );
}

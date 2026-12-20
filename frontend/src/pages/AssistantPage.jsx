import { useEffect, useState } from 'react';
import { apiRequest } from '../api/client';

export default function AssistantPage() {
  const [statusInfo, setStatusInfo] = useState(null);
  const [question, setQuestion] = useState('');
  const [messages, setMessages] = useState([
    {
      sender: 'assistant',
      text: 'Hello! Ask me about Bengaluru property search, exact vs close matches, or PLACEZA’s seller-approval disclosure controls.',
    },
  ]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    apiRequest('/ai/status').then(setStatusInfo).catch(() => {});
  }, []);

  const ask = async (e) => {
    e.preventDefault();
    if (!question.trim()) return;
    const q = question.trim();
    setMessages((prev) => [...prev, { sender: 'user', text: q }]);
    setQuestion('');
    setError('');
    setLoading(true);
    try {
      const res = await apiRequest('/ai/coordinate', {
        method: 'POST',
        body: JSON.stringify({ task_type: 'assistant_chat', message: q }),
      });
      setMessages((prev) => [
        ...prev,
        {
          sender: 'assistant',
          text: res.result.answer,
          meta: `${res.agent_name} · ${res.provider}`,
        },
      ]);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="container" style={{ maxWidth: '860px' }}>
      <div className="between" style={{ marginBottom: '1rem' }}>
        <h1 style={{ margin: 0 }}>PLACEZA Real Estate Assistant</h1>
        {statusInfo && (
          <span className={`badge ${statusInfo.gemini_configured ? 'badge-exact' : 'badge-warn'}`}>
            {statusInfo.gemini_configured
              ? `Gemini Active (${statusInfo.gemini_model})`
              : 'Deterministic Fallback Mode (No Gemini Key)'}
          </span>
        )}
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="card" style={{ marginBottom: '1rem', minHeight: '320px' }}>
        {messages.map((m, idx) => (
          <div
            key={idx}
            className={`alert ${m.sender === 'user' ? 'alert-info' : 'alert-success'}`}
          >
            <strong>{m.sender === 'user' ? 'You' : 'PLACEZA Assistant'}:</strong> {m.text}
            {m.meta && (
              <div className="muted" style={{ fontSize: '0.75rem', marginTop: '0.25rem' }}>
                {m.meta}
              </div>
            )}
          </div>
        ))}
      </div>

      <form className="row" onSubmit={ask}>
        <input
          aria-label="Ask the PLACEZA assistant"
          style={{ flex: 1 }}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about Whitefield rents, seller approval, or PLACEZA features..."
        />
        <button type="submit" className="btn btn-primary" disabled={loading}>
          {loading ? 'Thinking...' : 'Ask Assistant'}
        </button>
      </form>
    </div>
  );
}

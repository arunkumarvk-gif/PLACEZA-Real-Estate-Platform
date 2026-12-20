import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiRequest } from '../api/client';

export default function NotificationsPage() {
  const navigate = useNavigate();
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    apiRequest('/notifications?limit=100')
      .then((items) => {
        if (active) setNotifications(items);
      })
      .catch((requestError) => {
        if (active) setError(requestError.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const markRead = async (notification) => {
    if (notification.read_at) return true;
    try {
      const updated = await apiRequest(
        `/notifications/${notification.id}/read`,
        { method: 'PATCH' },
      );
      setNotifications((current) =>
        current.map((item) => item.id === updated.id ? updated : item),
      );
      window.dispatchEvent(new Event('placeza-notifications-changed'));
      return true;
    } catch (requestError) {
      setError(requestError.message);
      return false;
    }
  };

  const openRelated = async (notification) => {
    if (!notification.target_url) return;
    if (await markRead(notification)) navigate(notification.target_url);
  };

  return (
    <main className="container notifications-page">
      <div className="notifications-heading">
        <div>
          <div className="dashboard-eyebrow">PLACEZA / YOUR ACCOUNT</div>
          <h1>Notifications</h1>
          <p className="muted">Updates about your matching opportunities and seller decisions.</p>
        </div>
      </div>

      {error && <div className="alert alert-error" role="alert">{error}</div>}
      {loading ? (
        <div className="card muted">Loading notifications...</div>
      ) : notifications.length === 0 ? (
        <div className="card notifications-empty">
          <h2>You're all caught up</h2>
          <p className="muted">New matching and seller response updates will appear here.</p>
        </div>
      ) : (
        <section className="notifications-list" aria-label="Your notifications">
          {notifications.map((notification) => (
            <article
              key={notification.id}
              className={`card notification-item${notification.read_at ? '' : ' notification-unread'}`}
            >
              <div className="notification-copy">
                <div className="notification-title-row">
                  <h2>{notification.title}</h2>
                  {!notification.read_at && <span className="badge badge-close">Unread</span>}
                </div>
                <p>{notification.message}</p>
                <time dateTime={notification.created_at}>
                  {new Date(notification.created_at).toLocaleString()}
                </time>
              </div>
              <div className="notification-actions">
                {notification.target_url ? (
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={() => openRelated(notification)}
                  >
                    Open related item
                  </button>
                ) : (
                  <span className="muted notification-unavailable">
                    Related item is no longer available.
                  </span>
                )}
                {!notification.read_at && (
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={() => markRead(notification)}
                  >
                    Mark as read
                  </button>
                )}
              </div>
            </article>
          ))}
        </section>
      )}
    </main>
  );
}
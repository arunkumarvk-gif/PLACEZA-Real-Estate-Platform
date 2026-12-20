import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function NotificationBell() {
  const { user } = useAuth();
  const [unreadCount, setUnreadCount] = useState(null);
  const [loadFailed, setLoadFailed] = useState(false);

  useEffect(() => {
    if (!user) {
      setUnreadCount(null);
      setLoadFailed(false);
      return undefined;
    }

    let active = true;
    const refresh = async () => {
      try {
        const result = await apiRequest('/notifications/unread-count');
        if (active) {
          setUnreadCount(result.unread_count);
          setLoadFailed(false);
        }
      } catch {
        if (active) {
          setUnreadCount(null);
          setLoadFailed(true);
        }
      }
    };

    refresh();
    const intervalId = window.setInterval(refresh, 30000);
    window.addEventListener('placeza-notifications-changed', refresh);
    return () => {
      active = false;
      window.clearInterval(intervalId);
      window.removeEventListener('placeza-notifications-changed', refresh);
    };
  }, [user?.id]);

  if (!user) return null;

  const label = loadFailed
    ? 'Notifications (count unavailable)'
    : `Notifications${unreadCount === null ? '' : `, ${unreadCount} unread`}`;

  return (
    <Link
      to="/notifications"
      className="notification-bell"
      aria-label={label}
      title={loadFailed ? 'Notification count unavailable' : 'Notifications'}
    >
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M18 9a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4" />
      </svg>
      {unreadCount > 0 && (
        <span className="notification-count">
          {unreadCount > 99 ? '99+' : unreadCount}
        </span>
      )}
      {loadFailed && <span className="notification-error" aria-hidden="true">!</span>}
    </Link>
  );
}
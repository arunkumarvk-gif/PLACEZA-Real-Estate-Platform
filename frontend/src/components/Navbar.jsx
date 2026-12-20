import { Link, NavLink, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import NotificationBell from './NotificationBell';

export default function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const handleLogout = async () => { await logout(); navigate('/login'); };
  const isCustomer = user && ['buyer', 'tenant'].includes(user.role);
  const isSellerSide = user && ['seller', 'landlord', 'broker'].includes(user.role);

  return (
    <header className="navbar">
      <div className="navbar-inner">
        <Link to="/" className="brand" aria-label="PLACEZA home">
          <span className="brand-mark">P<span>.</span></span>
          <span className="brand-word">PLACEZA<small>REAL ESTATE INTELLIGENCE</small></span>
        </Link>
        <nav className="nav-links" aria-label="Main navigation">
          <NavLink to="/search" className="nav-link">Discover</NavLink>
          <NavLink to="/listings" className="nav-link">Properties</NavLink>
          <NavLink to="/compare" className="nav-link">Compare</NavLink>
          {isCustomer && <NavLink to="/dashboard" className="nav-link">Dashboard</NavLink>}
          {isCustomer && <><NavLink to="/requirements/new" className="nav-link">Requirements</NavLink><NavLink to="/matches" className="nav-link">Matches</NavLink></>}
          {isSellerSide && <NavLink to="/seller/dashboard" className="nav-link">Workspace</NavLink>}
          {user && <><NavLink to="/enquiries" className="nav-link">Enquiries</NavLink><NavLink to="/documents" className="nav-link">Documents</NavLink><NavLink to="/assistant" className="nav-link">AI Assistant</NavLink><NavLink to="/profile" className="nav-link">Profile</NavLink></>}
          {user?.role === 'admin' && <NavLink to="/admin" className="nav-link">Administration</NavLink>}
        </nav>
        <div className="nav-user">
          {user ? <><NotificationBell /><span className="badge nav-role">{user.role}</span><button type="button" className="btn btn-secondary btn-nav" onClick={handleLogout}>Sign out</button></> : <><Link to="/login" className="nav-signin">Sign in</Link><Link to="/register" className="btn btn-primary btn-nav">Create account</Link></>}
        </div>
      </div>
    </header>
  );
}

import { BrowserRouter, Link, Navigate, Route, Routes } from 'react-router-dom';
import Navbar from './components/Navbar';
import { AuthProvider, useAuth } from './context/AuthContext';
import AdminDashboardPage from './pages/AdminDashboardPage';
import AssistantPage from './pages/AssistantPage';
import ComparePage from './pages/ComparePage';
import DocumentCentrePage from './pages/DocumentCentrePage';
import EnquiriesPage from './pages/EnquiriesPage';
import LandingPage from './pages/LandingPage';
import ListingsPage from './pages/ListingsPage';
import LoginPage from './pages/LoginPage';
import MatchingResultsPage from './pages/MatchingResultsPage';
import NotificationsPage from './pages/NotificationsPage';
import ProfilePage from './pages/ProfilePage';
import PropertyDetailsPage from './pages/PropertyDetailsPage';
import RegisterPage from './pages/RegisterPage';
import RequirementSubmissionPage from './pages/RequirementSubmissionPage';
import SearchPage from './pages/SearchPage';
import SellerDashboardPage from './pages/SellerDashboardPage';
import SellerMatchDetailPage from './pages/SellerMatchDetailPage';
import UserDashboardPage from './pages/UserDashboardPage';

function ProtectedRoute({ children, allowedRoles }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="container muted">Loading session...</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return (
      <div className="container">
        <div className="alert alert-error">
          Access denied for role '{user.role}'.
        </div>
      </div>
    );
  }
  return children;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Navbar />
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/search" element={<SearchPage />} />
          <Route path="/listings" element={<ListingsPage />} />
          <Route path="/properties/:id" element={<PropertyDetailsPage />} />
          <Route path="/compare" element={<ComparePage />} />

          <Route
            path="/dashboard"
            element={
              <ProtectedRoute allowedRoles={['buyer', 'tenant']}>
                <UserDashboardPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/requirements/new"
            element={
              <ProtectedRoute allowedRoles={['buyer', 'tenant', 'admin']}>
                <RequirementSubmissionPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/matches"
            element={
              <ProtectedRoute>
                <MatchingResultsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/notifications"
            element={
              <ProtectedRoute>
                <NotificationsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/seller/dashboard"
            element={
              <ProtectedRoute allowedRoles={['seller', 'landlord', 'broker', 'admin']}>
                <SellerDashboardPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/seller/matches/:id"
            element={
              <ProtectedRoute allowedRoles={['seller', 'landlord', 'broker', 'admin']}>
                <SellerMatchDetailPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/enquiries"
            element={
              <ProtectedRoute>
                <EnquiriesPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/documents"
            element={
              <ProtectedRoute>
                <DocumentCentrePage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/assistant"
            element={
              <ProtectedRoute>
                <AssistantPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin"
            element={
              <ProtectedRoute allowedRoles={['admin']}>
                <AdminDashboardPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/profile"
            element={
              <ProtectedRoute>
                <ProfilePage />
              </ProtectedRoute>
            }
          />
          <Route
            path="*"
            element={
              <div className="container" style={{ maxWidth: '560px' }}>
                <div className="card">
                  <h1 style={{ marginTop: 0 }}>Page Not Found</h1>
                  <p className="muted">The requested PLACEZA route does not exist.</p>
                  <Link to="/" className="btn btn-primary">
                    Return Home
                  </Link>
                </div>
              </div>
            }
          />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

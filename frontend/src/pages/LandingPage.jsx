import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiRequest } from '../api/client';
import HeroScene3D from '../components/HeroScene3D';
import PropertyCard from '../components/PropertyCard';
import { useAuth } from '../context/AuthContext';
import { getWorkspacePath } from '../utils/roleNavigation';

export default function LandingPage() {
  const { user } = useAuth();
  const canSubmitRequirement = !user || ['buyer', 'tenant', 'admin'].includes(user.role);
  const [health, setHealth] = useState(null);
  const [featured, setFeatured] = useState([]);
  const [error, setError] = useState('');

  useEffect(() => {
    apiRequest('/health')
      .then(setHealth)
      .catch((err) => setError(err.message));
    apiRequest('/properties')
      .then((list) => setFeatured(Array.isArray(list) ? list.slice(0, 3) : []))
      .catch(() => {});
  }, []);

  return (
    <main className="landing-page">
      <section className="landing-hero">
        <div className="landing-hero-copy">
          <div className="eyebrow"><span className="eyebrow-dot" /> Bengaluru property discovery, reimagined</div>
          <h1>Find a place that feels <em>like yours.</em></h1>
          <p className="landing-lede">
            A smarter way to discover residential and commercial properties. Tell PLACEZA what matters,
            and let its multi-agent AI help you find the right match.
          </p>
          <div className="landing-actions">
            <Link to="/search" className="btn btn-primary btn-large">Explore properties <span aria-hidden="true">↗</span></Link>
            {canSubmitRequirement && <Link to={user ? '/requirements/new' : '/login'} className="btn btn-hero-ghost">{user ? 'Describe your requirement' : 'Sign in to submit a requirement'}</Link>}
            <Link to={user ? getWorkspacePath(user.role) : '/register'} className="btn btn-hero-ghost">{user ? 'Open your workspace' : 'Get started'}</Link>
          </div>
          <div className="hero-proof">
            <div className="proof-mark">✦</div>
            <div><strong>Thoughtful matches. Trusted decisions.</strong><span>Exact matches are ranked first. Private details stay protected.</span></div>
          </div>
          {error && <div className="alert alert-error">Backend check failed: {error}</div>}
        </div>
        <HeroScene3D
          className="hero-visual"
          role="group"
          aria-label="Interactive architectural property visual"
        >
          <div className="hero-visual-glow" />
          <div className="hero-image-frame">
            <img src="/images/properties/luxury-villa.jpg" alt="Contemporary luxury home" />
            <div className="hero-image-shade" />
            <div className="hero-image-caption"><span>DESIGNED FOR LIVING</span><strong>Discover your next address.</strong></div>
          </div>
          <div className="floating-card floating-card-top"><span className="floating-icon">⌂</span><div><strong>Smarter discovery</strong><small>AI-assisted property matching</small></div></div>
          <div className="floating-card floating-card-bottom"><span className="secure-icon">✓</span><div><strong>Privacy comes first</strong><small>Seller-approved disclosure</small></div></div>
          <div className="visual-orbit orbit-one" /><div className="visual-orbit orbit-two" />
        </HeroScene3D>
      </section>

      <section className="trust-strip" aria-label="PLACEZA platform capabilities">
        <div><strong>01</strong><span>Natural-language<br />requirements</span></div>
        <div><strong>02</strong><span>Exact-first<br />matching</span></div>
        <div><strong>03</strong><span>Seller-controlled<br />disclosure</span></div>
        <div><strong>04</strong><span>Six specialized<br />AI agents</span></div>
      </section>

      <section className="landing-section how-section">
        <div className="section-intro">
          <div className="section-kicker">A better property journey</div>
          <h2>Less searching.<br /><em>More certainty.</em></h2>
          <p>PLACEZA brings property discovery, intelligent matching and responsible information sharing into one connected experience.</p>
        </div>
        <div className="feature-grid">
          <article className="feature-card"><span className="feature-number">01 / DISCOVER</span><div className="feature-symbol">⌕</div><h3>Describe what you need</h3><p>Express your property requirements naturally. PLACEZA structures the important criteria for the search.</p></article>
          <article className="feature-card feature-card-raised"><span className="feature-number">02 / MATCH</span><div className="feature-symbol">✧</div><h3>See relevant matches</h3><p>Properties are ranked with exact matches first, while mandatory requirements remain protected.</p></article>
          <article className="feature-card"><span className="feature-number">03 / CONNECT</span><div className="feature-symbol">◈</div><h3>Connect with confidence</h3><p>Restricted property information is disclosed only after the authorized listing manager approves it.</p></article>
        </div>
      </section>

      <section className="landing-section featured-section">
        <div className="section-heading-row"><div><div className="section-kicker">Explore Bengaluru</div><h2>Featured properties</h2><p>Explore a selection from the PLACEZA property catalogue.</p></div><Link to="/listings" className="text-link">View all properties <span>↗</span></Link></div>
        <div className="alert alert-warn">Demonstration notice: Seeded listings are fictional Bengaluru sample data for academic evaluation and are not verified real-world properties.</div>
        <div className="grid grid-3 featured-property-grid">{featured.map((property) => <PropertyCard key={property.id} property={property} />)}</div>
        {featured.length === 0 && <div className="empty-featured">Property listings will appear here when the backend is available.</div>}
      </section>

      <section className="closing-cta"><div><div className="section-kicker">Your next move starts here</div><h2>Make your property search<br />a little more <em>intelligent.</em></h2></div><Link to="/search" className="btn btn-primary btn-large">Start exploring <span>↗</span></Link></section>
      {health && <div className="system-status"><span className={health.status === 'ok' ? 'status-indicator' : 'status-indicator status-offline'} /> PLACEZA services {String(health.status || 'available').toUpperCase()} <span>·</span> Database {health.database_connected ? 'Connected' : 'Unavailable'} <span>·</span> AI {health.gemini_configured ? 'Connected' : 'Fallback mode'}</div>}
    </main>
  );
}

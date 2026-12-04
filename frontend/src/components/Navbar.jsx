import React, { useState } from 'react';
import { Layers, LogOut, Menu, X, User } from 'lucide-react';

const NAV_ITEMS = [
  { id: 'overview', label: 'Overview' },
  { id: 'modules', label: 'Intelligence Modules' },
  { id: 'architecture', label: 'Architecture' },
];

export default function Navbar({ user, onLogout, activePage = 'overview', onNavigate }) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  function handleNavClick(e, pageId) {
    e.preventDefault();
    setMobileMenuOpen(false);
    if (onNavigate) {
      onNavigate(pageId);
    }
  }

  return (
    <header className="navbar-container">
      <div className="navbar-content">
        <a
          href="#/overview"
          className="navbar-brand"
          onClick={(e) => handleNavClick(e, 'overview')}
        >
          <div className="brand-logo-badge">
            <Layers className="brand-icon" size={20} />
          </div>
          <div className="brand-titles">
            <span className="brand-name">CurricuLens</span>
          </div>
        </a>

        <nav className="navbar-links" aria-label="Primary Navigation">
          {NAV_ITEMS.map((item) => (
            <a
              key={item.id}
              href={`#/${item.id}`}
              className={`nav-link ${activePage === item.id ? 'active' : ''}`}
              aria-current={activePage === item.id ? 'page' : undefined}
              onClick={(e) => handleNavClick(e, item.id)}
            >
              {item.label}
            </a>
          ))}
        </nav>

        <div className="navbar-actions">
          {user && (
            <div className="navbar-user-chip" title={user.email}>
              <User size={14} />
              <span className="navbar-user-name">{user.name}</span>
            </div>
          )}
          <button
            type="button"
            className="btn-logout"
            onClick={onLogout}
            aria-label="Logout"
          >
            <LogOut size={14} />
            <span>Logout</span>
          </button>

          <button
            type="button"
            className="navbar-mobile-toggle"
            aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={mobileMenuOpen}
            onClick={() => setMobileMenuOpen((prev) => !prev)}
          >
            {mobileMenuOpen ? <X size={18} /> : <Menu size={18} />}
          </button>
        </div>
      </div>

      {mobileMenuOpen && (
        <div className="navbar-mobile-drawer">
          {NAV_ITEMS.map((item) => (
            <a
              key={item.id}
              href={`#/${item.id}`}
              className={`nav-link-mobile ${activePage === item.id ? 'active' : ''}`}
              aria-current={activePage === item.id ? 'page' : undefined}
              onClick={(e) => handleNavClick(e, item.id)}
            >
              {item.label}
            </a>
          ))}
          {user && (
            <div className="navbar-mobile-user">
              <span>Signed in as <strong>{user.name}</strong> ({user.email})</span>
            </div>
          )}
        </div>
      )}
    </header>
  );
}

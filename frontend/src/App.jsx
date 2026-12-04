import React, { useState, useEffect, useCallback } from 'react';
import Navbar from './components/Navbar.jsx';
import Home from './pages/Home.jsx';
import IntelligenceModulesPage from './pages/IntelligenceModulesPage.jsx';
import ArchitecturePage from './pages/ArchitecturePage.jsx';
import Footer from './components/Footer.jsx';
import AuthPage from './components/AuthPage.jsx';
import {
  fetchHealthStatus,
  fetchCurrentUser,
  logoutUser,
  getStoredAuthToken,
  clearStoredAuthToken,
  UNAUTHORIZED_EVENT,
} from './services/api.js';
import './App.css';

const VALID_PAGES = new Set(['overview', 'modules', 'architecture']);

function getPageFromLocation() {
  const rawHash = window.location.hash.replace(/^#\/?/, '').trim().toLowerCase();
  if (VALID_PAGES.has(rawHash)) {
    return rawHash;
  }
  const rawPath = window.location.pathname.replace(/^\/+/, '').trim().toLowerCase();
  if (VALID_PAGES.has(rawPath)) {
    return rawPath;
  }
  return 'overview';
}

export default function App() {
  const [health, setHealth] = useState({
    loading: true,
    connected: false,
    status: 'checking...',
  });
  const [user, setUser] = useState(null);
  const [authChecking, setAuthChecking] = useState(() => Boolean(getStoredAuthToken()));
  const [sessionNotice, setSessionNotice] = useState('');
  const [activePage, setActivePage] = useState(() => getPageFromLocation());
  const [workspaceAction, setWorkspaceAction] = useState(null);

  const navigateTo = useCallback((page, options = {}) => {
    const targetPage = VALID_PAGES.has(page) ? page : 'overview';
    setActivePage(targetPage);

    const targetHash = `#/${targetPage}`;
    if (window.location.hash !== targetHash) {
      window.location.hash = targetHash;
    }

    if (options.workspaceTab || options.scrollToWorkspace) {
      setWorkspaceAction({
        tab: options.workspaceTab || null,
        scrollToWorkspace: Boolean(options.scrollToWorkspace),
        nonce: Date.now(),
      });
    } else {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  }, []);

  useEffect(() => {
    const handleHashChange = () => {
      setActivePage(getPageFromLocation());
    };
    const handleUnauthorized = (event) => {
      clearStoredAuthToken();
      setUser(null);
      setSessionNotice(
        event?.detail?.message || 'Your session expired. Please sign in again to continue.'
      );
    };

    window.addEventListener('hashchange', handleHashChange);
    window.addEventListener('popstate', handleHashChange);
    window.addEventListener(UNAUTHORIZED_EVENT, handleUnauthorized);
    return () => {
      window.removeEventListener('hashchange', handleHashChange);
      window.removeEventListener('popstate', handleHashChange);
      window.removeEventListener(UNAUTHORIZED_EVENT, handleUnauthorized);
    };
  }, []);

  useEffect(() => {
    let isMounted = true;

    async function checkHealth() {
      const data = await fetchHealthStatus();
      if (isMounted) {
        setHealth({
          loading: false,
          connected: data.connected,
          status: data.status,
          application: data.application,
          url: data.url,
          error: data.error,
        });
      }
    }

    checkHealth();
    const interval = setInterval(checkHealth, 10000);

    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, []);

  useEffect(() => {
    let isMounted = true;
    const token = getStoredAuthToken();
    if (!token) {
      setAuthChecking(false);
      return () => {
        isMounted = false;
      };
    }

    fetchCurrentUser()
      .then((res) => {
        if (isMounted && res?.user) {
          setUser(res.user);
        }
      })
      .catch(() => {
        if (isMounted) {
          clearStoredAuthToken();
          setUser(null);
        }
      })
      .finally(() => {
        if (isMounted) {
          setAuthChecking(false);
        }
      });

    return () => {
      isMounted = false;
    };
  }, []);

  const handleAuthSuccess = useCallback((authenticatedUser) => {
    setSessionNotice('');
    setUser(authenticatedUser);
  }, []);

  const handleLogout = useCallback(async () => {
    await logoutUser();
    setSessionNotice('');
    setUser(null);
  }, []);

  if (authChecking) {
    return (
      <div className="auth-page-wrapper">
        <div className="auth-card auth-loading-card">
          <div className="auth-spinner" />
          <p className="auth-system-subtitle">Verifying active CurricuLens session...</p>
        </div>
      </div>
    );
  }

  if (!user) {
    return <AuthPage onAuthSuccess={handleAuthSuccess} sessionNotice={sessionNotice} />;
  }

  return (
    <div className="app-shell">
      <Navbar
        user={user}
        onLogout={handleLogout}
        activePage={activePage}
        onNavigate={navigateTo}
      />
      <main className="main-content">
        <div key={activePage} className="page-transition-view">
          {activePage === 'modules' ? (
            <IntelligenceModulesPage
              onNavigateOverview={() => navigateTo('overview')}
              onOpenModuleWorkspace={(tabName) =>
                navigateTo('overview', {
                  workspaceTab: tabName,
                  scrollToWorkspace: true,
                })
              }
            />
          ) : activePage === 'architecture' ? (
            <ArchitecturePage onNavigateOverview={() => navigateTo('overview')} />
          ) : (
            <Home user={user} workspaceAction={workspaceAction} />
          )}
        </div>
      </main>
      <Footer health={health} activePage={activePage} onNavigate={navigateTo} />
    </div>
  );
}

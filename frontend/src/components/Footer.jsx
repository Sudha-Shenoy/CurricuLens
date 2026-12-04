import React from 'react';
import { Layers, CheckCircle, AlertCircle, RefreshCw } from 'lucide-react';

export default function Footer({ health, activePage = 'overview', onNavigate }) {
  let statusText = 'Checking...';
  let StatusIcon = RefreshCw;

  if (!health.loading) {
    if (health.connected) {
      statusText = 'Operational';
      StatusIcon = CheckCircle;
    } else {
      statusText = 'Disconnected';
      StatusIcon = AlertCircle;
    }
  }

  function handleNav(e, pageId) {
    e.preventDefault();
    if (onNavigate) {
      onNavigate(pageId);
    }
  }

  return (
    <footer className="footer-container">
      <div className="footer-content">
        <div className="footer-col brand-col">
          <div className="footer-brand">
            <Layers size={18} className="brand-icon" />
            <span className="brand-name">CurricuLens</span>
          </div>
          <p className="footer-tagline">
            AI-Powered Curriculum Intelligence &amp; Syllabus Evaluation System.
          </p>
          <div className="footer-meta">
            MCA Major Academic Project • Decision-Support Platform
          </div>
        </div>

        <div className="footer-col">
          <h4 className="footer-heading">Platform Architecture</h4>
          <ul className="footer-list">
            <li>React 18 &amp; Vite Interactive Workspace</li>
            <li>FastAPI Asynchronous Python Backend</li>
            <li>PyMuPDF Extraction &amp; Sentence-Transformers</li>
            <li>ReportLab Multi-Section Audit PDF Engine</li>
          </ul>
        </div>

        <div className="footer-col">
          <h4 className="footer-heading">Quick Navigation</h4>
          <ul className="footer-list">
            <li>
              <a
                href="#/overview"
                className={`footer-link ${activePage === 'overview' ? 'footer-link-active' : ''}`}
                onClick={(e) => handleNav(e, 'overview')}
              >
                <span>Overview</span>
              </a>
            </li>
            <li>
              <a
                href="#/modules"
                className={`footer-link ${activePage === 'modules' ? 'footer-link-active' : ''}`}
                onClick={(e) => handleNav(e, 'modules')}
              >
                <span>Intelligence Modules</span>
              </a>
            </li>
            <li>
              <a
                href="#/architecture"
                className={`footer-link ${activePage === 'architecture' ? 'footer-link-active' : ''}`}
                onClick={(e) => handleNav(e, 'architecture')}
              >
                <span>Architecture</span>
              </a>
            </li>
            <li>
              <span className="footer-link">
                <StatusIcon size={12} />
                <span>Analysis Engine: {statusText}</span>
              </span>
            </li>
          </ul>
        </div>
      </div>

      <div className="footer-bottom">
        <p>© 2026 CurricuLens Project. All rights reserved. Built for Academic Quality Assurance.</p>
      </div>
    </footer>
  );
}

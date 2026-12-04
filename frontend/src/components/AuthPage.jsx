import React, { useState } from 'react';
import {
  Layers,
  Lock,
  Mail,
  User,
  Eye,
  EyeOff,
  AlertCircle,
  ArrowRight,
  ShieldCheck,
} from 'lucide-react';
import { loginUser, registerUser } from '../services/api.js';

export default function AuthPage({ onAuthSuccess, initialMode = 'login', sessionNotice = '' }) {
  const [mode, setMode] = useState(initialMode); // 'login' | 'register'
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const isRegister = mode === 'register';

  function switchMode(nextMode) {
    setMode(nextMode);
    setError('');
    setPassword('');
    setConfirmPassword('');
  }

  function validateForm() {
    const trimmedEmail = email.trim();
    const emailPattern = /^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/;

    if (isRegister && name.trim().length < 2) {
      return 'Please enter your full name (at least 2 characters).';
    }
    if (!emailPattern.test(trimmedEmail)) {
      return 'Please enter a valid email address.';
    }
    if (!password || (isRegister && password.length < 8)) {
      return isRegister
        ? 'Password must be at least 8 characters long.'
        : 'Please enter your password.';
    }
    if (isRegister && password !== confirmPassword) {
      return 'Password and Confirm Password do not match.';
    }
    return '';
  }

  async function handleSubmit(e) {
    e.preventDefault();
    const validationErr = validateForm();
    if (validationErr) {
      setError(validationErr);
      return;
    }

    setLoading(true);
    setError('');
    try {
      const data = isRegister
        ? await registerUser({
            name: name.trim(),
            email: email.trim(),
            password,
            confirmPassword,
          })
        : await loginUser({
            email: email.trim(),
            password,
          });

      if (data?.user && onAuthSuccess) {
        onAuthSuccess(data.user);
      }
    } catch (err) {
      setError(err.message || 'Authentication failed. Please try again.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-page-wrapper">
      <div className="auth-card">
        <div className="auth-header">
          <div className="auth-logo-row">
            <div className="brand-logo-badge">
              <Layers className="brand-icon" size={20} />
            </div>
            <span className="brand-name">CurricuLens</span>
          </div>
          <p className="auth-system-subtitle">
            AI-Powered Curriculum Intelligence &amp; Syllabus Evaluation System
          </p>
        </div>

        <div className="auth-mode-tabs" role="tablist" aria-label="Authentication Mode">
          <button
            type="button"
            role="tab"
            aria-selected={!isRegister}
            className={`auth-mode-tab ${!isRegister ? 'active' : ''}`}
            onClick={() => switchMode('login')}
          >
            Sign In
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={isRegister}
            className={`auth-mode-tab ${isRegister ? 'active' : ''}`}
            onClick={() => switchMode('register')}
          >
            Create Account
          </button>
        </div>

        <form className="auth-form" onSubmit={handleSubmit} noValidate>
          {(error || sessionNotice) && (
            <div className="auth-error-alert" role="alert">
              <AlertCircle size={16} />
              <span>{error || sessionNotice}</span>
            </div>
          )}

          {isRegister && (
            <div className="auth-field">
              <label htmlFor="auth-name">Full Name</label>
              <div className="auth-input-wrap">
                <User size={16} className="auth-input-icon" />
                <input
                  id="auth-name"
                  type="text"
                  autoComplete="name"
                  placeholder="Dr. Ananya Rao"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  disabled={loading}
                  required
                />
              </div>
            </div>
          )}

          <div className="auth-field">
            <label htmlFor="auth-email">Institutional or Personal Email</label>
            <div className="auth-input-wrap">
              <Mail size={16} className="auth-input-icon" />
              <input
                id="auth-email"
                type="email"
                autoComplete="email"
                placeholder="faculty@university.edu"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                disabled={loading}
                required
              />
            </div>
          </div>

          <div className="auth-field">
            <label htmlFor="auth-password">Password</label>
            <div className="auth-input-wrap">
              <Lock size={16} className="auth-input-icon" />
              <input
                id="auth-password"
                type={showPassword ? 'text' : 'password'}
                autoComplete={isRegister ? 'new-password' : 'current-password'}
                placeholder={isRegister ? 'Minimum 8 characters' : 'Enter your password'}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                disabled={loading}
                required
              />
              <button
                type="button"
                className="auth-toggle-vis"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
              >
                {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
              </button>
            </div>
          </div>

          {isRegister && (
            <div className="auth-field">
              <label htmlFor="auth-confirm-password">Confirm Password</label>
              <div className="auth-input-wrap">
                <Lock size={16} className="auth-input-icon" />
                <input
                  id="auth-confirm-password"
                  type={showConfirm ? 'text' : 'password'}
                  autoComplete="new-password"
                  placeholder="Re-enter your password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  disabled={loading}
                  required
                />
                <button
                  type="button"
                  className="auth-toggle-vis"
                  onClick={() => setShowConfirm((prev) => !prev)}
                  aria-label={showConfirm ? 'Hide confirm password' : 'Show confirm password'}
                >
                  {showConfirm ? <EyeOff size={15} /> : <Eye size={15} />}
                </button>
              </div>
            </div>
          )}

          <button type="submit" className="btn btn-primary auth-submit-btn" disabled={loading}>
            <span>{loading ? (isRegister ? 'Creating Account...' : 'Signing In...') : isRegister ? 'Register Account' : 'Sign In to Workspace'}</span>
            <ArrowRight size={16} />
          </button>
        </form>

        <div className="auth-footer-note">
          <ShieldCheck size={14} />
          <span>
            Passwords are salted and hashed with PBKDF2-SHA256 before local storage persistence.
          </span>
        </div>
      </div>
    </div>
  );
}

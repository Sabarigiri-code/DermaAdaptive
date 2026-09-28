import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import Navbar from './components/Navbar';
import Footer from './components/Footer';
import LandingPage from './pages/LandingPage';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
import DashboardPage from './pages/DashboardPage';

// Protected Route Component
function ProtectedRoute({ children }) {
  const { isAuthenticated, isLoading } = useAuth();

  if (isLoading) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '60vh' }}>
        <p style={{ color: 'var(--text-secondary)' }}>Loading session...</p>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  return children;
}

// Module Placeholder Page for Upcoming Phases
function ModulePlaceholder({ title, description, nextPhase }) {
  return (
    <div style={{ maxWidth: '600px', margin: '4rem auto', textAlign: 'center' }}>
      <div className="glass-card">
        <h2 style={{ fontSize: '1.75rem', marginBottom: '0.75rem' }}>{title}</h2>
        <p style={{ color: 'var(--text-secondary)', marginBottom: '1.5rem' }}>{description}</p>
        <div className="badge badge-blue">
          Scheduled for: {nextPhase}
        </div>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <div className="app-container">
          <Navbar />
          <main className="main-content">
            <Routes>
              {/* Public Routes */}
              <Route path="/" element={<LandingPage />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />

              {/* Protected User Routes */}
              <Route
                path="/dashboard"
                element={
                  <ProtectedRoute>
                    <DashboardPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/analyze"
                element={
                  <ProtectedRoute>
                    <ModulePlaceholder
                      title="AI Facial Skin Assessment"
                      description="Upload facial photos for quality validation and automated skin feature vector extraction."
                      nextPhase="Phase 4: AI Skin Analysis Module"
                    />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/recommendations"
                element={
                  <ProtectedRoute>
                    <ModulePlaceholder
                      title="Adaptive Skincare Recommendations"
                      description="Context-aware 9-stage ranking pipeline matching skin type, allergies, and local UV/weather."
                      nextPhase="Phase 5: Multi-Stage Recommendation Engine"
                    />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/progress"
                element={
                  <ProtectedRoute>
                    <ModulePlaceholder
                      title="Longitudinal Skin Progress"
                      description="Chronological comparison of skin metric deltas to adapt future routine formulas."
                      nextPhase="Phase 7: Closed-Loop Progress Tracking"
                    />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin"
                element={
                  <ProtectedRoute>
                    <ModulePlaceholder
                      title="Administration Portal"
                      description="Product catalog management, ingredient comedogenic ratings, and system audit logs."
                      nextPhase="Phase 2: Product Knowledge Base & Admin Module"
                    />
                  </ProtectedRoute>
                }
              />

              {/* Fallback */}
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </main>
          <Footer />
        </div>
      </AuthProvider>
    </BrowserRouter>
  );
}

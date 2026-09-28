import React, { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import { Link } from 'react-router-dom';
import api from '../api/client';
import { Camera, Sparkles, CheckCircle2, ShieldCheck, Activity, ArrowRight, Sun } from 'lucide-react';

export default function DashboardPage() {
  const { user } = useAuth();
  const [backendHealth, setBackendHealth] = useState(null);
  const [isLoadingHealth, setIsLoadingHealth] = useState(true);

  useEffect(() => {
    async function checkSystemHealth() {
      try {
        const res = await api.get('/health');
        if (res.data && res.data.success) {
          setBackendHealth(res.data.data);
        }
      } catch (err) {
        console.error("Health check error:", err);
      } finally {
        setIsLoadingHealth(false);
      }
    }

    checkSystemHealth();
  }, []);

  return (
    <div>
      {/* Top Banner */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '2rem' }}>
        <div>
          <h1 style={{ fontSize: '2rem', fontWeight: 800 }}>
            Welcome, <span style={{ color: 'var(--color-primary)' }}>{user?.fullName || 'User'}</span>
          </h1>
          <p style={{ color: 'var(--text-secondary)' }}>
            Context-Aware Adaptive Personalized Skincare Workspace
          </p>
        </div>

        {/* System Health Status Indicator */}
        <div style={{
          display: 'flex',
          alignItems: 'center',
          gap: '0.6rem',
          background: 'var(--bg-surface)',
          padding: '0.5rem 1rem',
          borderRadius: 'var(--radius-full)',
          border: '1px solid var(--border-subtle)',
          fontSize: '0.85rem'
        }}>
          <span style={{
            width: '10px',
            height: '10px',
            borderRadius: '50%',
            background: backendHealth?.status === 'UP' ? '#10B981' : '#F59E0B'
          }} />
          <span style={{ color: 'var(--text-secondary)' }}>
            System Core: <strong style={{ color: '#F8FAFC' }}>{backendHealth?.status || 'Connecting...'}</strong>
          </span>
        </div>
      </div>

      {/* Quick Action Cards */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))',
        gap: '1.5rem',
        marginBottom: '2.5rem'
      }}>
        {/* Skin Assessment Card */}
        <div className="glass-card" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div>
            <div style={{
              display: 'inline-flex',
              padding: '0.5rem',
              borderRadius: 'var(--radius-md)',
              background: 'rgba(56, 189, 248, 0.15)',
              color: '#38BDF8',
              marginBottom: '1rem'
            }}>
              <Camera size={24} />
            </div>
            <h3 style={{ fontSize: '1.25rem', marginBottom: '0.5rem' }}>Facial Skin Assessment</h3>
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', marginBottom: '1.5rem' }}>
              Upload a clear photo to detect hydration levels, oiliness, redness, and pore texture using our independent computer vision service.
            </p>
          </div>
          <Link to="/analyze" className="btn btn-secondary" style={{ width: 'fit-content' }}>
            Start Assessment <ArrowRight size={16} />
          </Link>
        </div>

        {/* Adaptive Recommendation Card */}
        <div className="glass-card" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div>
            <div style={{
              display: 'inline-flex',
              padding: '0.5rem',
              borderRadius: 'var(--radius-md)',
              background: 'rgba(16, 185, 129, 0.15)',
              color: '#34D399',
              marginBottom: '1rem'
            }}>
              <Sparkles size={24} />
            </div>
            <h3 style={{ fontSize: '1.25rem', marginBottom: '0.5rem' }}>Adaptive Routine Engine</h3>
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', marginBottom: '1.5rem' }}>
              Multi-stage scoring pipeline combining your skin profile, allergen restrictions, UV index, and weather context.
            </p>
          </div>
          <Link to="/recommendations" className="btn btn-secondary" style={{ width: 'fit-content' }}>
            View Recommendations <ArrowRight size={16} />
          </Link>
        </div>

        {/* Progress & Adaptation Card */}
        <div className="glass-card" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div>
            <div style={{
              display: 'inline-flex',
              padding: '0.5rem',
              borderRadius: 'var(--radius-md)',
              background: 'rgba(245, 158, 11, 0.15)',
              color: '#FBBF24',
              marginBottom: '1rem'
            }}>
              <Activity size={24} />
            </div>
            <h3 style={{ fontSize: '1.25rem', marginBottom: '0.5rem' }}>Longitudinal Skin Progress</h3>
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', marginBottom: '1.5rem' }}>
              Chronological tracking of quantitative skin metric deltas to close the feedback loop and refine future rankings.
            </p>
          </div>
          <Link to="/progress" className="btn btn-secondary" style={{ width: 'fit-content' }}>
            View Progress History <ArrowRight size={16} />
          </Link>
        </div>
      </div>

      {/* Architecture Status Widget */}
      <div className="glass-card" style={{ padding: '1.5rem' }}>
        <h4 style={{ fontSize: '1.05rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <ShieldCheck size={20} color="var(--color-primary)" /> Foundation Architecture Status
        </h4>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '1rem' }}>
          <div style={{ background: 'var(--bg-surface-elevated)', padding: '1rem', borderRadius: 'var(--radius-md)' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>Backend Core</span>
            <div style={{ fontWeight: 600, marginTop: '0.25rem', color: '#10B981' }}>Spring Boot 3 (Java 17)</div>
          </div>
          <div style={{ background: 'var(--bg-surface-elevated)', padding: '1rem', borderRadius: 'var(--radius-md)' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>AI Computer Vision</span>
            <div style={{ fontWeight: 600, marginTop: '0.25rem', color: '#38BDF8' }}>FastAPI + OpenCV (Python 3.12)</div>
          </div>
          <div style={{ background: 'var(--bg-surface-elevated)', padding: '1rem', borderRadius: 'var(--radius-md)' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>Relational Schema</span>
            <div style={{ fontWeight: 600, marginTop: '0.25rem', color: '#F59E0B' }}>MySQL 8.4 + Flyway V1</div>
          </div>
          <div style={{ background: 'var(--bg-surface-elevated)', padding: '1rem', borderRadius: 'var(--radius-md)' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>Security Layer</span>
            <div style={{ fontWeight: 600, marginTop: '0.25rem', color: '#A855F7' }}>Spring Security 6 + JWT</div>
          </div>
        </div>
      </div>
    </div>
  );
}

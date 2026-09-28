import React from 'react';
import { Link } from 'react-router-dom';
import { Camera, Sun, ShieldAlert, RefreshCw, Sparkles, CheckCircle2 } from 'lucide-react';

export default function LandingPage() {
  return (
    <div>
      {/* Hero Section */}
      <section style={{ textAlign: 'center', padding: '4rem 1rem 3rem' }}>
        <div style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: '0.5rem',
          padding: '0.4rem 1rem',
          borderRadius: 'var(--radius-full)',
          background: 'var(--color-primary-light)',
          border: '1px solid var(--color-primary)',
          color: 'var(--color-primary)',
          fontSize: '0.85rem',
          fontWeight: 600,
          marginBottom: '1.5rem'
        }}>
          <Sparkles size={16} /> Context-Aware & Adaptive Skincare Intelligence
        </div>

        <h1 style={{ fontSize: '3rem', fontWeight: 800, lineHeight: 1.2, marginBottom: '1.25rem' }}>
          Personalized Skincare That Adapts to <br />
          <span className="gradient-text">Your Skin and Environment</span>
        </h1>

        <p style={{ maxWidth: '680px', margin: '0 auto 2.5rem', color: 'var(--text-secondary)', fontSize: '1.15rem' }}>
          DermaAdaptive combines computer vision facial assessment with local weather, UV index, and your longitudinal skin progress to dynamically adjust product recommendations.
        </p>

        <div style={{ display: 'flex', justifyContent: 'center', gap: '1rem' }}>
          <Link to="/register" className="btn btn-primary" style={{ padding: '0.9rem 2rem', fontSize: '1.05rem' }}>
            Get Your Free Assessment
          </Link>
          <Link to="/login" className="btn btn-secondary" style={{ padding: '0.9rem 1.8rem', fontSize: '1.05rem' }}>
            Sign In
          </Link>
        </div>
      </section>

      {/* 4 Pillars Grid */}
      <section style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))',
        gap: '1.5rem',
        marginTop: '2rem'
      }}>
        <div className="glass-card">
          <div style={{
            background: 'rgba(56, 189, 248, 0.15)',
            color: '#38BDF8',
            width: '45px',
            height: '45px',
            borderRadius: 'var(--radius-md)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            marginBottom: '1.25rem'
          }}>
            <Camera size={24} />
          </div>
          <h3 style={{ fontSize: '1.15rem', marginBottom: '0.5rem' }}>Computer Vision Analysis</h3>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>
            Lightweight facial image processing detects oiliness, hydration, redness, and texture without uploading to third-party proprietary APIs.
          </p>
        </div>

        <div className="glass-card">
          <div style={{
            background: 'rgba(245, 158, 11, 0.15)',
            color: '#FBBF24',
            width: '45px',
            height: '45px',
            borderRadius: 'var(--radius-md)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            marginBottom: '1.25rem'
          }}>
            <Sun size={24} />
          </div>
          <h3 style={{ fontSize: '1.15rem', marginBottom: '0.5rem' }}>Environmental Context</h3>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>
            Dynamic adaptation based on your local UV index, humidity, temperature, and seasonal shifts directly modifying routine formulations.
          </p>
        </div>

        <div className="glass-card">
          <div style={{
            background: 'rgba(239, 68, 68, 0.15)',
            color: '#F87171',
            width: '45px',
            height: '45px',
            borderRadius: 'var(--radius-md)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            marginBottom: '1.25rem'
          }}>
            <ShieldAlert size={24} />
          </div>
          <h3 style={{ fontSize: '1.15rem', marginBottom: '0.5rem' }}>Safety & Allergy Filtering</h3>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>
            Hard ingredient constraints eliminate comedogenic risks, known allergen triggers, and harmful ingredient interactions before ranking.
          </p>
        </div>

        <div className="glass-card">
          <div style={{
            background: 'rgba(16, 185, 129, 0.15)',
            color: '#34D399',
            width: '45px',
            height: '45px',
            borderRadius: 'var(--radius-md)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            marginBottom: '1.25rem'
          }}>
            <RefreshCw size={24} />
          </div>
          <h3 style={{ fontSize: '1.15rem', marginBottom: '0.5rem' }}>Closed-Loop Adaptation</h3>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>
            Follow-up assessments measure quantitative changes, learning from user feedback and adjusting future recommendations over time.
          </p>
        </div>
      </section>
    </div>
  );
}

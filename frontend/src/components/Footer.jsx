import React from 'react';
import { AlertCircle } from 'lucide-react';

export default function Footer() {
  return (
    <footer style={{
      borderTop: '1px solid var(--border-subtle)',
      background: 'var(--bg-surface)',
      padding: '2rem 1.5rem',
      marginTop: 'auto'
    }}>
      <div style={{ maxWidth: '1200px', margin: '0 auto', textAlign: 'center' }}>
        <div style={{
          maxWidth: '750px',
          margin: '0 auto 1.5rem',
          padding: '0.8rem 1.2rem',
          background: 'rgba(245, 158, 11, 0.08)',
          border: '1px solid rgba(245, 158, 11, 0.25)',
          borderRadius: 'var(--radius-md)',
          display: 'flex',
          alignItems: 'center',
          gap: '0.75rem',
          fontSize: '0.82rem',
          color: '#FBBF24',
          textAlign: 'left'
        }}>
          <AlertCircle size={22} style={{ flexShrink: 0 }} />
          <span>
            <strong>Dermatologist Boundary Notice:</strong> DermaAdaptive is an academic cosmetic and wellness decision-support system. It is not intended to diagnose, treat, or cure medical skin disorders. Please consult a board-certified dermatologist for clinical skin conditions.
          </span>
        </div>

        <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
          © 2026 DermaAdaptive • Final Year Engineering Project • Context-Aware Adaptive Personalized Skincare Recommendation System
        </p>
      </div>
    </footer>
  );
}

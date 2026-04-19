import type { Config } from 'tailwindcss'

export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', '-apple-system', 'BlinkMacSystemFont', "'Segoe UI'", 'Roboto', 'sans-serif'],
      },
      colors: {
        // ── Core light surfaces ───────────────────────────────────────────────
        app: {
          bg:      '#F8FAFC',   // page background
          surface: '#FFFFFF',   // card / panel surface
          overlay: '#F1F5F9',   // sidebar / elevated overlay
          border:  '#E2E8F0',   // default border
          hover:   '#F8FAFC',   // row / item hover
          active:  '#EFF6FF',   // selected / active bg
        },
        // ── Electric blue accent ─────────────────────────────────────────────
        brand: {
          50:  '#eff6ff',
          100: '#dbeafe',
          200: '#bfdbfe',
          300: '#93c5fd',
          400: '#60a5fa',
          500: '#3b82f6',
          600: '#2563eb',
          700: '#1d4ed8',
          800: '#1e40af',
          900: '#1e3a8a',
          950: '#172554',
        },
        // ── Text scale ───────────────────────────────────────────────────────
        tx: {
          primary:  '#0F172A',
          body:     '#475569',
          muted:    '#94A3B8',
          disabled: '#CBD5E1',
        },
        // ── Status badge colors (light mode) ──────────────────────────────────
        status: {
          'review-bg':     '#F5F3FF',
          'review-border': '#8B5CF6',
          'review-dot':    '#7C3AED',
          'review-text':   '#6D28D9',

          'active-bg':     '#F0FDF4',
          'active-border': '#86EFAC',
          'active-dot':    '#16A34A',
          'active-text':   '#15803D',

          'complete-bg':     '#EFF6FF',
          'complete-border': '#93C5FD',
          'complete-dot':    '#2563EB',
          'complete-text':   '#1D4ED8',

          'pending-bg':     '#FFFBEB',
          'pending-border': '#FCD34D',
          'pending-dot':    '#D97706',
          'pending-text':   '#B45309',

          'blocked-bg':     '#FEF2F2',
          'blocked-border': '#FCA5A5',
          'blocked-dot':    '#DC2626',
          'blocked-text':   '#B91C1C',
        },
      },
      animation: {
        'fade-in':     'fadeIn 0.3s ease-out',
        'slide-up':    'slideUp 0.3s ease-out',
        'slide-down':  'slideDown 0.2s ease-out',
        'shimmer':     'shimmer 2s ease-in-out infinite',
        'pulse-ring':  'pulseRing 2s ease-in-out infinite',
        'count-up':    'countUp 0.5s ease-out',
        'glow-pulse':  'glowPulse 3s ease-in-out infinite',
        'float':       'float 4s ease-in-out infinite',
        'spin-slow':   'spin 3s linear infinite',
      },
      keyframes: {
        fadeIn: {
          from: { opacity: '0' },
          to:   { opacity: '1' },
        },
        slideUp: {
          from: { opacity: '0', transform: 'translateY(12px)' },
          to:   { opacity: '1', transform: 'translateY(0)' },
        },
        slideDown: {
          from: { opacity: '0', transform: 'translateY(-8px)' },
          to:   { opacity: '1', transform: 'translateY(0)' },
        },
        shimmer: {
          '0%':   { backgroundPosition: '-400px 0' },
          '100%': { backgroundPosition: '400px 0' },
        },
        pulseRing: {
          '0%, 100%': { transform: 'scale(1)', opacity: '1' },
          '50%':      { transform: 'scale(1.35)', opacity: '0' },
        },
        countUp: {
          from: { opacity: '0', transform: 'translateY(6px)' },
          to:   { opacity: '1', transform: 'translateY(0)' },
        },
        glowPulse: {
          '0%, 100%': { opacity: '0.6' },
          '50%':      { opacity: '1' },
        },
        float: {
          '0%, 100%': { transform: 'translateY(0px)' },
          '50%':      { transform: 'translateY(-8px)' },
        },
      },
      boxShadow: {
        'card':     '0 1px 3px rgba(0,0,0,0.08), 0 1px 2px rgba(0,0,0,0.06)',
        'card-lg':  '0 8px 32px rgba(0,0,0,0.1), 0 2px 8px rgba(0,0,0,0.06)',
        'modal':    '0 24px 80px rgba(0,0,0,0.2)',
        'glow-sm':  '0 0 16px rgba(37,99,235,0.25)',
        'glow-md':  '0 0 32px rgba(37,99,235,0.2)',
        'glow-lg':  '0 0 64px rgba(37,99,235,0.15)',
        'inner-top':'inset 0 1px 0 rgba(255,255,255,0.8)',
      },
      backgroundImage: {
        'hero-radial':  'radial-gradient(ellipse 80% 50% at 50% 0%, rgba(37,99,235,0.08) 0%, transparent 70%)',
        'cta-gradient': 'linear-gradient(135deg, #F8FAFC 0%, #EFF6FF 100%)',
        'shimmer-light':'linear-gradient(90deg, transparent 0%, rgba(255,255,255,0.8) 50%, transparent 100%)',
        'border-gradient': 'linear-gradient(135deg, #2563EB, #7C3AED)',
      },
    },
  },
  plugins: [],
} satisfies Config

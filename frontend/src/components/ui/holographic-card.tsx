import { useRef, ReactNode } from 'react'

interface HolographicCardProps {
  children: ReactNode
  className?: string
}

export function HolographicCard({ children, className = '' }: HolographicCardProps) {
  const cardRef = useRef<HTMLDivElement>(null)

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const card = cardRef.current
    if (!card) return

    // Remove snap-back transition during active movement for snappy feel
    card.style.transition = 'box-shadow 0.15s ease'

    const rect = card.getBoundingClientRect()
    const x = e.clientX - rect.left
    const y = e.clientY - rect.top
    const cx = rect.width / 2
    const cy = rect.height / 2

    const rotX = (y - cy) / 14
    const rotY = (cx - x) / 14

    card.style.setProperty('--x', `${x}px`)
    card.style.setProperty('--y', `${y}px`)
    card.style.transform = `perspective(1000px) rotateX(${rotX}deg) rotateY(${rotY}deg) translateZ(6px)`
    card.style.boxShadow = '0 24px 56px rgba(6,182,212,0.12), 0 8px 20px rgba(14,116,144,0.08), 0 0 0 1px rgba(6,182,212,0.18)'
  }

  const handleMouseLeave = () => {
    const card = cardRef.current
    if (!card) return

    card.style.transition = 'transform 0.55s cubic-bezier(0.23, 1, 0.32, 1), box-shadow 0.55s ease'
    card.style.transform = 'perspective(1000px) rotateX(0deg) rotateY(0deg) translateZ(0px)'
    card.style.boxShadow = ''
    card.style.setProperty('--x', '50%')
    card.style.setProperty('--y', '50%')
  }

  return (
    <div
      ref={cardRef}
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
      className={`group relative overflow-hidden rounded-2xl border border-slate-200/80 bg-white/70 backdrop-blur-sm ${className}`}
      style={{ willChange: 'transform', transformStyle: 'preserve-3d' }}
    >
      {/* Radial glow that follows the cursor */}
      <div
        className="pointer-events-none absolute inset-0 opacity-0 transition-opacity duration-300 group-hover:opacity-100"
        style={{
          background:
            'radial-gradient(circle 220px at var(--x, 50%) var(--y, 50%), rgba(6,182,212,0.13) 0%, rgba(56,189,248,0.08) 35%, rgba(14,165,233,0.04) 60%, transparent 80%)',
        }}
      />

      {/* Shimmer highlight on the border — radial gradient masked to just the 1px perimeter */}
      <div
        className="pointer-events-none absolute inset-0 opacity-0 transition-opacity duration-300 group-hover:opacity-100 rounded-2xl"
        style={{
          padding: '1px',
          background:
            'radial-gradient(circle 140px at var(--x, 50%) var(--y, 50%), rgba(6,182,212,0.55) 0%, rgba(56,189,248,0.25) 40%, transparent 70%)',
          WebkitMask: 'linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0)',
          WebkitMaskComposite: 'xor',
          maskComposite: 'exclude',
        }}
      />

      {/* Content sits above both glow layers */}
      <div className="relative z-10">{children}</div>
    </div>
  )
}

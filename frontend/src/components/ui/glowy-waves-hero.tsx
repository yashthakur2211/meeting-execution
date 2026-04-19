import { motion, type Variants } from 'framer-motion'
import { ArrowRight, Play, Zap } from 'lucide-react'
import { useEffect, useRef } from 'react'

type Point = { x: number; y: number }

interface WaveConfig {
  offset:    number
  amplitude: number
  frequency: number
  color:     string
  opacity:   number
}

const containerVariants: Variants = {
  hidden:  { opacity: 0, y: 24 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.8, staggerChildren: 0.12 } },
}

const itemVariants: Variants = {
  hidden:  { opacity: 0, y: 24 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.6, ease: 'easeOut' } },
}

const HIGHLIGHT_PILLS = ['AI Transcription', 'Task Extraction', 'Auto Follow-up'] as const

const HERO_STATS = [
  { label: 'Action items captured', value: '2.4M+' },
  { label: 'Task completion rate',   value: '94%'  },
  { label: 'Enterprise teams',       value: '340+' },
]

interface GlowyWavesHeroProps {
  onPrimary?:   () => void
  onSecondary?: () => void
  isAuthenticated?: boolean
}

export function GlowyWavesHero({ onPrimary, onSecondary, isAuthenticated }: GlowyWavesHeroProps) {
  const canvasRef      = useRef<HTMLCanvasElement | null>(null)
  const mouseRef       = useRef<Point>({ x: 0, y: 0 })
  const targetMouseRef = useRef<Point>({ x: 0, y: 0 })

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return

    const ctx = canvas.getContext('2d')
    if (!ctx) return

    let animationId: number
    let time = 0

    const computeThemeColors = () => {
      const rootStyles = getComputedStyle(document.documentElement)

      const resolveColor = (variables: string[], alpha = 1) => {
        const tempEl = document.createElement('div')
        tempEl.style.position   = 'absolute'
        tempEl.style.visibility = 'hidden'
        tempEl.style.width      = '1px'
        tempEl.style.height     = '1px'
        document.body.appendChild(tempEl)

        let color = `rgba(255,255,255,${alpha})`

        for (const variable of variables) {
          const value = rootStyles.getPropertyValue(variable).trim()
          if (value) {
            tempEl.style.backgroundColor = `var(${variable})`
            const computed = getComputedStyle(tempEl).backgroundColor
            if (computed && computed !== 'rgba(0, 0, 0, 0)') {
              if (alpha < 1) {
                const m = computed.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/)
                if (m) color = `rgba(${m[1]},${m[2]},${m[3]},${alpha})`
                else color = computed
              } else {
                color = computed
              }
              break
            }
          }
        }

        document.body.removeChild(tempEl)
        return color
      }

      return {
        backgroundTop:    resolveColor(['--background'], 1),
        backgroundBottom: resolveColor(['--muted', '--background'], 0.95),
        wavePalette: [
          { offset: 0,              amplitude: 70, frequency: 0.003,  color: resolveColor(['--primary'],               0.5), opacity: 0.40 },
          { offset: Math.PI / 2,    amplitude: 90, frequency: 0.0026, color: resolveColor(['--accent', '--primary'],   0.4), opacity: 0.30 },
          { offset: Math.PI,        amplitude: 60, frequency: 0.0034, color: resolveColor(['--secondary'],             0.4), opacity: 0.25 },
          { offset: Math.PI * 1.5,  amplitude: 80, frequency: 0.0022, color: resolveColor(['--primary'],               0.2), opacity: 0.18 },
          { offset: Math.PI * 2,    amplitude: 55, frequency: 0.004,  color: resolveColor(['--accent'],                0.15),opacity: 0.15 },
        ] satisfies WaveConfig[],
      }
    }

    let themeColors = computeThemeColors()

    const observer = new MutationObserver(() => { themeColors = computeThemeColors() })
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class', 'data-theme'] })

    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const mouseInfluence  = prefersReducedMotion ? 10  : 80
    const influenceRadius = prefersReducedMotion ? 160 : 340
    const smoothing       = prefersReducedMotion ? 0.04 : 0.1

    const resizeCanvas = () => {
      canvas.width  = window.innerWidth
      canvas.height = window.innerHeight
    }

    const recenterMouse = () => {
      const c = { x: canvas.width / 2, y: canvas.height / 2 }
      mouseRef.current       = c
      targetMouseRef.current = c
    }

    resizeCanvas()
    recenterMouse()

    const handleResize     = () => { resizeCanvas(); recenterMouse() }
    const handleMouseMove  = (e: MouseEvent) => { targetMouseRef.current = { x: e.clientX, y: e.clientY } }
    const handleMouseLeave = () => recenterMouse()

    window.addEventListener('resize',      handleResize)
    window.addEventListener('mousemove',   handleMouseMove)
    window.addEventListener('mouseleave',  handleMouseLeave)

    const drawWave = (wave: WaveConfig) => {
      ctx.save()
      ctx.beginPath()

      for (let x = 0; x <= canvas.width; x += 4) {
        const dx  = x - mouseRef.current.x
        const dy  = canvas.height / 2 - mouseRef.current.y
        const dist = Math.sqrt(dx * dx + dy * dy)
        const influence = Math.max(0, 1 - dist / influenceRadius)
        const mouseEffect = influence * mouseInfluence * Math.sin(time * 0.001 + x * 0.01 + wave.offset)

        const y =
          canvas.height / 2 +
          Math.sin(x * wave.frequency + time * 0.002 + wave.offset) * wave.amplitude +
          Math.sin(x * wave.frequency * 0.4 + time * 0.003) * (wave.amplitude * 0.45) +
          mouseEffect

        x === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)
      }

      ctx.lineWidth    = 2.5
      ctx.strokeStyle  = wave.color
      ctx.globalAlpha  = wave.opacity
      ctx.shadowBlur   = 40
      ctx.shadowColor  = wave.color
      ctx.stroke()
      ctx.restore()
    }

    const animate = () => {
      time++
      mouseRef.current.x += (targetMouseRef.current.x - mouseRef.current.x) * smoothing
      mouseRef.current.y += (targetMouseRef.current.y - mouseRef.current.y) * smoothing

      const gradient = ctx.createLinearGradient(0, 0, 0, canvas.height)
      gradient.addColorStop(0, themeColors.backgroundTop)
      gradient.addColorStop(1, themeColors.backgroundBottom)
      ctx.fillStyle = gradient
      ctx.fillRect(0, 0, canvas.width, canvas.height)

      ctx.globalAlpha = 1
      ctx.shadowBlur  = 0
      themeColors.wavePalette.forEach(drawWave)

      animationId = window.requestAnimationFrame(animate)
    }

    animationId = window.requestAnimationFrame(animate)

    return () => {
      window.removeEventListener('resize',     handleResize)
      window.removeEventListener('mousemove',  handleMouseMove)
      window.removeEventListener('mouseleave', handleMouseLeave)
      cancelAnimationFrame(animationId)
      observer.disconnect()
    }
  }, [])

  return (
    <section
      className="relative isolate flex min-h-screen w-full items-center justify-center overflow-hidden bg-app-bg"
      aria-label="Hero"
    >
      {/* Canvas waves */}
      <canvas ref={canvasRef} className="absolute inset-0 h-full w-full" aria-hidden="true" />

      {/* Glow blobs */}
      <div className="pointer-events-none absolute inset-0 -z-10">
        <div className="absolute left-1/2 top-0 h-[520px] w-[520px] -translate-x-1/2 rounded-full bg-cyan-500/8 blur-[140px]" />
        <div className="absolute bottom-0 right-0 h-[360px] w-[360px] rounded-full bg-purple-600/6 blur-[120px]" />
        <div className="absolute top-1/2 left-1/4 h-[400px] w-[400px] rounded-full bg-brand-600/5 blur-[150px]" />
      </div>

      {/* Content */}
      <div className="relative z-10 mx-auto flex w-full max-w-5xl flex-col items-center px-6 py-24 text-center pt-32">
        <motion.div variants={containerVariants} initial="hidden" animate="visible" className="w-full">

          {/* Badge */}
          <motion.div
            variants={itemVariants}
            className="mb-7 inline-flex items-center gap-2 rounded-full border border-brand-200 bg-brand-50 px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-brand-600 backdrop-blur"
          >
            <Zap className="h-3.5 w-3.5" aria-hidden="true" />
            AI-Powered Meeting Execution Platform
          </motion.div>

          {/* Headline */}
          <motion.h1
            variants={itemVariants}
            className="mb-6 text-5xl font-extrabold tracking-tight text-slate-900 md:text-6xl lg:text-7xl leading-[1.08]"
          >
            Meetings that{' '}
            <span className="bg-gradient-to-r from-brand-600 via-cyan-500 to-purple-600 bg-clip-text text-transparent">
              actually
            </span>
            <br />drive results.
          </motion.h1>

          {/* Sub */}
          <motion.p
            variants={itemVariants}
            className="mx-auto mb-10 max-w-2xl text-lg text-slate-500 md:text-xl leading-relaxed"
          >
            MeetExec transcribes, extracts action items, assigns owners, and sends
            personalized follow-ups — automatically. Stop chasing and start executing.
          </motion.p>

          {/* CTA buttons */}
          <motion.div
            variants={itemVariants}
            className="mb-10 flex flex-col items-center justify-center gap-4 sm:flex-row"
          >
            <button
              onClick={onPrimary}
              className="group flex items-center gap-2 rounded-full bg-brand-600 px-8 py-3.5 text-sm font-bold uppercase tracking-[0.15em] text-white transition-all hover:bg-brand-700 hover:shadow-[0_0_32px_rgba(37,99,235,0.35)] active:scale-[0.98]"
            >
              {isAuthenticated ? 'Go to Dashboard' : 'Start for free'}
              <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" aria-hidden="true" />
            </button>
            <button
              onClick={onSecondary}
              className="flex items-center gap-2.5 rounded-full border border-slate-200 bg-white/70 px-8 py-3.5 text-sm font-medium text-slate-600 backdrop-blur transition-all hover:border-slate-300 hover:bg-white hover:text-slate-900"
            >
              <Play className="h-3.5 w-3.5 fill-current" aria-hidden="true" />
              Watch demo
            </button>
          </motion.div>

          {/* Highlight pills */}
          <motion.ul
            variants={itemVariants}
            className="mb-12 flex flex-wrap items-center justify-center gap-3 text-xs uppercase tracking-[0.18em] text-slate-500"
          >
            {HIGHLIGHT_PILLS.map((pill) => (
              <li
                key={pill}
                className="rounded-full border border-slate-200 bg-white/60 px-4 py-2 backdrop-blur"
              >
                {pill}
              </li>
            ))}
          </motion.ul>

          {/* Stats grid */}
          <motion.div
            variants={itemVariants}
            className="grid gap-4 rounded-2xl border border-slate-200 bg-white/60 p-6 backdrop-blur-sm sm:grid-cols-3"
          >
            {HERO_STATS.map((stat) => (
              <div key={stat.label} className="space-y-1">
                <div className="text-xs uppercase tracking-[0.25em] text-slate-400">{stat.label}</div>
                <div className="text-3xl font-extrabold text-slate-900">{stat.value}</div>
              </div>
            ))}
          </motion.div>

        </motion.div>
      </div>
    </section>
  )
}

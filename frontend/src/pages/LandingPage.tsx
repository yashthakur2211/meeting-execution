import { useNavigate, Link } from 'react-router-dom'
import { motion, useInView, AnimatePresence } from 'framer-motion'
import { useRef, useState, useEffect } from 'react'
import {
  Zap, ArrowRight, Check, ChevronDown, Menu, X,
  Brain, FileText, Users, Bell, BarChart3, Shield,
  Star, Lock, Award, Globe, Server,
} from 'lucide-react'
import { useAuthStore } from '@/store/authStore'
import { GlowyWavesHero } from '@/components/ui/glowy-waves-hero'
import { HolographicCard } from '@/components/ui/holographic-card'
import { TrustedByScroll } from '@/components/ui/trusted-by-scroll'

// ── Social SVGs ──────────────────────────────────────────────────────────────
function GithubIcon({ size = 16 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor">
      <path d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.531 1.032 1.531 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z" />
    </svg>
  )
}
function TwitterIcon({ size = 16 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor">
      <path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z" />
    </svg>
  )
}
function LinkedinIcon({ size = 16 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor">
      <path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 01-2.063-2.065 2.064 2.064 0 112.063 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z" />
    </svg>
  )
}

// ── Animated counter ─────────────────────────────────────────────────────────
function AnimatedNumber({ target, suffix = '' }: { target: number; suffix?: string }) {
  const ref    = useRef<HTMLSpanElement>(null)
  const inView = useInView(ref, { once: true, margin: '-80px' })
  const [current, setCurrent] = useState(0)

  useEffect(() => {
    if (!inView) return
    const steps = 60
    const inc   = target / steps
    let count   = 0
    const timer = setInterval(() => {
      count += inc
      if (count >= target) { setCurrent(target); clearInterval(timer) }
      else setCurrent(Math.floor(count))
    }, 1400 / steps)
    return () => clearInterval(timer)
  }, [inView, target])

  return <span ref={ref}>{inView ? current.toLocaleString() : 0}{suffix}</span>
}

// ── Section header — matches the hero badge exactly ──────────────────────────
function SectionHeader({ eyebrow, title }: { eyebrow: string; title: string }) {
  return (
    <div className="mb-16 flex flex-col items-center text-center gap-4">
      <motion.div
        initial={{ opacity: 0, y: 12 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }}
        className="inline-flex items-center gap-2 rounded-full border border-brand-200 bg-brand-50 px-4 py-1.5 text-xs font-semibold uppercase tracking-[0.2em] text-brand-600"
      >
        <Zap size={11} />
        {eyebrow}
      </motion.div>
      <motion.h2
        initial={{ opacity: 0, y: 16 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }}
        transition={{ delay: 0.1 }}
        className="text-4xl font-extrabold tracking-tight text-slate-900"
      >
        {title}
      </motion.h2>
    </div>
  )
}

// ── Data ─────────────────────────────────────────────────────────────────────
const FEATURES = [
  { icon: Brain,     title: 'AI Transcript Analysis',  desc: 'Whisper-powered STT with speaker diarization. Every word captured, every speaker identified.'  },
  { icon: FileText,  title: 'Smart Task Extraction',   desc: 'GPT-4 scans your transcript and surfaces action items, owners, and deadlines automatically.'   },
  { icon: Users,     title: 'Team Assignment',         desc: 'Drag-and-drop task assignment with real-time sync. Everyone knows what they own.'               },
  { icon: Bell,      title: 'Automated Notifications', desc: 'Personalized email summaries sent to every assignee the moment tasks are approved.'            },
  { icon: BarChart3, title: 'Execution Analytics',     desc: 'Track completion rates, identify bottlenecks, and prove meeting ROI with rich dashboards.'      },
  { icon: Shield,    title: 'Enterprise Security',     desc: 'SOC 2 compliant. Encrypted at rest and in transit. GDPR ready. SSO supported.'                 },
]

const TESTIMONIALS = [
  { quote: 'MeetExec cut our post-meeting admin time by 80%. Tasks show up before people even leave the room.', name: 'Sarah Chen',  role: 'CTO, Meridian Labs',       avatar: 'SC', gradient: 'from-brand-500 to-cyan-500'    },
  { quote: "Went from 'who was supposed to do that?' to zero dropped balls in two weeks. Scary accurate AI.",   name: 'Marcus Reid', role: 'Founder & CEO, Buildforge', avatar: 'MR', gradient: 'from-cyan-500 to-brand-600'   },
  { quote: 'Finally a tool built for people who actually run things. Clean, fast, no fluff.',                   name: 'Priya Nair',  role: 'VP Engineering, Synapse AI', avatar: 'PN', gradient: 'from-brand-600 to-sky-400'   },
]

const PLANS = [
  { name: 'Starter',      monthly: 0,   annual: 0,   desc: 'Perfect for small teams.',         cta: 'Start for free',   highlighted: false, features: ['5 meetings / month', 'AI transcript (30 min)', 'Task extraction', 'Email notifications', '2 team members'] },
  { name: 'Professional', monthly: 49,  annual: 39,  desc: 'For teams that run on execution.',  cta: 'Start free trial', highlighted: true,  features: ['Unlimited meetings', 'AI transcript (4 hr limit)', 'Smart task extraction', 'Priority support', '25 members', 'Analytics dashboard', 'Custom integrations'] },
  { name: 'Enterprise',   monthly: 149, annual: 119, desc: 'Max control for large orgs.',       cta: 'Contact sales',    highlighted: false, features: ['Unlimited everything', 'SAML SSO', 'Audit logs', 'Dedicated CSM', 'Custom SLA', 'On-prem option', 'API access'] },
]

const TRUST_BADGES = [
  { icon: Shield, label: 'SOC 2 Type II',        sub: 'Certified'         },
  { icon: Lock,   label: 'End-to-End Encrypted', sub: 'AES-256'           },
  { icon: Globe,  label: 'GDPR Compliant',        sub: 'EU Data Residency' },
  { icon: Server, label: '99.9% Uptime SLA',      sub: 'Enterprise Grade'  },
  { icon: Award,  label: 'ISO 27001',             sub: 'In Progress'       },
]

const NAV_LINKS = [
  { label: 'Features',     href: '#features'     },
  { label: 'How it works', href: '#how-it-works' },
  { label: 'Pricing',      href: '#pricing'      },
  { label: 'Testimonials', href: '#testimonials' },
]

// ── Main component ───────────────────────────────────────────────────────────
export function LandingPage() {
  const navigate        = useNavigate()
  const { isAuthenticated: authCheck, logout } = useAuthStore()
  const isAuthenticated = authCheck()
  const [mobileOpen, setMobileOpen] = useState(false)
  const [annual,     setAnnual]     = useState(true)
  const [scrolled,   setScrolled]   = useState(false)

  useEffect(() => {
    const handler = () => setScrolled(window.scrollY > 24)
    window.addEventListener('scroll', handler)
    return () => window.removeEventListener('scroll', handler)
  }, [])

  const toPrimary   = () => navigate(isAuthenticated ? '/dashboard' : '/register')
  const toSecondary = () => navigate(isAuthenticated ? '/dashboard' : '/login')

  return (
    <div className="min-h-screen bg-app-bg text-slate-900 overflow-x-hidden">

      {/* ── Navbar ─────────────────────────────────────────────────────────── */}
      <motion.header
        initial={{ y: -20, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        transition={{ duration: 0.4 }}
        className={`fixed inset-x-0 top-0 z-50 transition-all duration-300 ${
          scrolled ? 'border-b border-slate-200/80 bg-app-bg/90 backdrop-blur-xl shadow-sm' : ''
        }`}
      >
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-6">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 shadow-glow-sm">
              <Zap size={16} className="text-white" />
            </div>
            <span className="text-sm font-bold tracking-tight text-slate-900">MeetExec</span>
          </Link>

          <nav className="hidden items-center gap-6 md:flex">
            {NAV_LINKS.map((l) => (
              <a key={l.label} href={l.href} className="text-sm text-slate-500 transition-colors hover:text-slate-900">
                {l.label}
              </a>
            ))}
          </nav>

          <div className="hidden items-center gap-3 md:flex">
            {isAuthenticated ? (
              <>
                <button
                  onClick={() => { logout(); navigate('/login') }}
                  className="text-sm text-slate-500 transition-colors hover:text-slate-900"
                >
                  Sign out
                </button>
                <button
                  onClick={() => navigate('/dashboard')}
                  className="flex items-center gap-1.5 rounded-full bg-brand-600 px-5 py-2 text-sm font-bold text-white transition-all hover:bg-brand-700 hover:shadow-glow-sm"
                >
                  Go to Dashboard
                  <ArrowRight size={14} />
                </button>
              </>
            ) : (
              <>
                <button onClick={() => navigate('/login')} className="text-sm text-slate-500 transition-colors hover:text-slate-900">
                  Sign in
                </button>
                <button
                  onClick={() => navigate('/register')}
                  className="flex items-center gap-1.5 rounded-full bg-brand-600 px-5 py-2 text-sm font-bold text-white transition-all hover:bg-brand-700 hover:shadow-glow-sm"
                >
                  Get started
                  <ArrowRight size={14} />
                </button>
              </>
            )}
          </div>

          <button className="text-slate-500 md:hidden" onClick={() => setMobileOpen(!mobileOpen)}>
            {mobileOpen ? <X size={20} /> : <Menu size={20} />}
          </button>
        </div>

        <AnimatePresence>
          {mobileOpen && (
            <motion.div
              initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }}
              className="overflow-hidden border-b border-slate-200 bg-app-bg/95 backdrop-blur-xl md:hidden"
            >
              <div className="flex flex-col gap-4 px-6 py-5">
                {NAV_LINKS.map((l) => (
                  <a key={l.label} href={l.href} onClick={() => setMobileOpen(false)} className="text-sm text-slate-500 hover:text-slate-900">
                    {l.label}
                  </a>
                ))}
                <div className="flex flex-col gap-2 border-t border-slate-200 pt-4">
                  {isAuthenticated ? (
                    <>
                      <button onClick={() => { logout(); navigate('/login') }} className="rounded-full border border-slate-200 px-4 py-2 text-sm text-slate-600">Sign out</button>
                      <button onClick={() => navigate('/dashboard')} className="rounded-full bg-brand-600 px-4 py-2 text-sm font-bold text-white">Go to Dashboard</button>
                    </>
                  ) : (
                    <>
                      <button onClick={() => navigate('/login')} className="rounded-full border border-slate-200 px-4 py-2 text-sm text-slate-600">Sign in</button>
                      <button onClick={() => navigate('/register')} className="rounded-full bg-brand-600 px-4 py-2 text-sm font-bold text-white">Get started free</button>
                    </>
                  )}
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </motion.header>

      {/* ── Hero ───────────────────────────────────────────────────────────── */}
      <GlowyWavesHero onPrimary={toPrimary} onSecondary={() => {}} isAuthenticated={isAuthenticated} />

      {/* Scroll hint */}
      <div className="flex justify-center py-6">
        <ChevronDown size={20} className="animate-bounce text-slate-300" />
      </div>

      {/* ── Trusted by ─────────────────────────────────────────────────────── */}
      <TrustedByScroll heading="Trusted by teams at" />

      {/* ── How It Works ───────────────────────────────────────────────────── */}
      <section id="how-it-works" className="py-24">
        <div className="mx-auto max-w-6xl px-6">
          <SectionHeader eyebrow="How it works" title="From recording to results in minutes" />

          <div className="grid gap-5 md:grid-cols-3">
            {[
              { step: '01', title: 'Upload your recording',    desc: 'Drop an MP3, MP4, or WAV. We handle multi-speaker audio with no length limit.' },
              { step: '02', title: 'AI does the heavy lifting', desc: 'Whisper transcribes. GPT-4 extracts tasks, decisions, and risks with confidence scores.' },
              { step: '03', title: 'Review, assign, send',     desc: 'Approve tasks, assign owners, and send personalized email summaries in one click.' },
            ].map((item, i) => (
              <motion.div
                key={item.step}
                initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }}
                transition={{ delay: i * 0.12 }}
                className="relative"
              >
                <HolographicCard className="p-8 h-full">
                  {/* Step number with subtle cyan ring */}
                  <div className="mb-5 inline-flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-500 to-brand-600 shadow-[0_4px_14px_rgba(6,182,212,0.35)]">
                    <span className="text-sm font-extrabold text-white">{item.step}</span>
                  </div>
                  <h3 className="mb-2 text-lg font-bold text-slate-900">{item.title}</h3>
                  <p className="text-sm leading-relaxed text-slate-500">{item.desc}</p>
                </HolographicCard>
                {/* Connector dot */}
                {i < 2 && (
                  <div className="pointer-events-none absolute -right-3 top-10 z-20 hidden h-1.5 w-1.5 rounded-full bg-cyan-300 md:block" />
                )}
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* ── Features ───────────────────────────────────────────────────────── */}
      <section id="features" className="py-24">
        <div className="mx-auto max-w-6xl px-6">
          {/* Subtle radial glow behind this section */}
          <div className="pointer-events-none absolute left-1/2 -translate-x-1/2 h-96 w-96 rounded-full bg-brand-600/4 blur-[100px]" />

          <SectionHeader eyebrow="Features" title="Everything you need to execute" />

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((f, i) => {
              const Icon = f.icon
              return (
                <motion.div
                  key={f.title}
                  initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }}
                  transition={{ delay: i * 0.07 }}
                >
                  <HolographicCard className="p-6 h-full">
                    {/* Icon container with cyan-tinted background */}
                    <div className="mb-4 inline-flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-sky-50 to-cyan-50 border border-cyan-100/80 shadow-[0_2px_8px_rgba(6,182,212,0.1)]">
                      <Icon size={20} className="text-cyan-600" />
                    </div>
                    <h3 className="mb-2 text-base font-bold text-slate-900">{f.title}</h3>
                    <p className="text-sm leading-relaxed text-slate-500">{f.desc}</p>
                  </HolographicCard>
                </motion.div>
              )
            })}
          </div>
        </div>
      </section>

      {/* ── Stats ──────────────────────────────────────────────────────────── */}
      <section className="py-16">
        <div className="mx-auto max-w-4xl px-6">
          <motion.div
            initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }}
            className="grid grid-cols-2 gap-6 rounded-2xl border border-slate-200/80 bg-white/60 backdrop-blur-sm p-8 md:grid-cols-4"
          >
            {[
              { label: 'Action items captured', value: 2400000, suffix: '+' },
              { label: 'Hours saved / month',   value: 18000,   suffix: '+' },
              { label: 'Enterprise customers',  value: 340,     suffix: ''  },
              { label: 'Task completion rate',  value: 94,      suffix: '%' },
            ].map((stat) => (
              <div key={stat.label} className="text-center">
                <p className="text-3xl font-extrabold text-slate-900">
                  <AnimatedNumber target={stat.value} suffix={stat.suffix} />
                </p>
                <p className="mt-1 text-xs uppercase tracking-[0.15em] text-slate-400">{stat.label}</p>
              </div>
            ))}
          </motion.div>
        </div>
      </section>

      {/* ── Testimonials ───────────────────────────────────────────────────── */}
      <section id="testimonials" className="py-24">
        <div className="mx-auto max-w-6xl px-6">
          <SectionHeader eyebrow="Testimonials" title="Loved by leaders who execute" />

          <div className="grid gap-5 md:grid-cols-3">
            {TESTIMONIALS.map((t, i) => (
              <motion.div
                key={t.name}
                initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }}
                transition={{ delay: i * 0.1 }}
                className="rounded-2xl border border-slate-200/80 bg-white/60 backdrop-blur-sm p-6 transition-all hover:border-brand-200 hover:bg-white"
              >
                <div className="mb-3 flex gap-0.5">
                  {Array.from({ length: 5 }).map((_, j) => (
                    <Star key={j} size={13} className="fill-amber-400 text-amber-400" />
                  ))}
                </div>
                <p className="mb-6 text-sm leading-relaxed text-slate-600">"{t.quote}"</p>
                <div className="flex items-center gap-3">
                  <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br ${t.gradient} text-xs font-bold text-white`}>
                    {t.avatar}
                  </div>
                  <div>
                    <p className="text-sm font-semibold text-slate-900">{t.name}</p>
                    <p className="text-xs text-slate-400">{t.role}</p>
                  </div>
                </div>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* ── Pricing ────────────────────────────────────────────────────────── */}
      <section id="pricing" className="py-24">
        <div className="mx-auto max-w-6xl px-6">
          <SectionHeader eyebrow="Pricing" title="Simple, transparent pricing" />

          <div className="mb-10 flex justify-center">
            <div className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-white/80 backdrop-blur-sm p-1">
              <button
                onClick={() => setAnnual(false)}
                className={`rounded-full px-5 py-1.5 text-sm font-medium transition-all ${!annual ? 'bg-brand-600 text-white' : 'text-slate-500 hover:text-slate-900'}`}
              >
                Monthly
              </button>
              <button
                onClick={() => setAnnual(true)}
                className={`flex items-center gap-2 rounded-full px-5 py-1.5 text-sm font-medium transition-all ${annual ? 'bg-brand-600 text-white' : 'text-slate-500 hover:text-slate-900'}`}
              >
                Annual
                <span className={`rounded-full px-1.5 py-0.5 text-xs font-semibold ${annual ? 'bg-white/20 text-white' : 'bg-brand-50 text-brand-600'}`}>
                  -20%
                </span>
              </button>
            </div>
          </div>

          <div className="grid gap-5 md:grid-cols-3">
            {PLANS.map((plan, i) => (
              <motion.div
                key={plan.name}
                initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }}
                transition={{ delay: i * 0.1 }}
                className={`relative rounded-2xl border p-8 transition-all ${
                  plan.highlighted
                    ? 'border-brand-200 bg-white shadow-glow-sm ring-1 ring-brand-100'
                    : 'border-slate-200/80 bg-white/60 backdrop-blur-sm hover:border-slate-300 hover:bg-white'
                }`}
              >
                {plan.highlighted && (
                  <div className="absolute -top-3.5 left-1/2 -translate-x-1/2 rounded-full bg-brand-600 px-4 py-1 text-xs font-bold text-white">
                    Most popular
                  </div>
                )}
                <p className="mb-1 text-xs font-semibold uppercase tracking-[0.15em] text-slate-400">{plan.name}</p>
                <div className="mb-2 flex items-end gap-1">
                  <span className="text-4xl font-extrabold text-slate-900">${annual ? plan.annual : plan.monthly}</span>
                  <span className="mb-1.5 text-sm text-slate-400">/mo</span>
                </div>
                <p className="mb-6 text-sm text-slate-400">{plan.desc}</p>
                <button
                  onClick={toPrimary}
                  className={`mb-7 w-full rounded-full py-2.5 text-sm font-bold transition-all ${
                    plan.highlighted
                      ? 'bg-brand-600 text-white hover:bg-brand-700 hover:shadow-glow-sm'
                      : 'border border-slate-200 bg-slate-50 text-slate-600 hover:border-brand-200 hover:text-brand-600'
                  }`}
                >
                  {plan.cta}
                </button>
                <ul className="space-y-2.5">
                  {plan.features.map((feat) => (
                    <li key={feat} className="flex items-center gap-2.5 text-sm text-slate-500">
                      <Check size={13} className="shrink-0 text-brand-500" />
                      {feat}
                    </li>
                  ))}
                </ul>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* ── Trust signals ──────────────────────────────────────────────────── */}
      <section className="py-16">
        <div className="mx-auto max-w-5xl px-6">
          <p className="mb-8 text-center text-xs font-semibold uppercase tracking-[0.2em] text-slate-400">
            Enterprise-grade security you can count on
          </p>
          <div className="flex flex-wrap items-center justify-center gap-4">
            {TRUST_BADGES.map((badge, i) => {
              const Icon = badge.icon
              return (
                <motion.div
                  key={badge.label}
                  initial={{ opacity: 0, y: 12 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }}
                  transition={{ delay: i * 0.07 }}
                  className="flex items-center gap-3 rounded-2xl border border-slate-200/80 bg-white/60 backdrop-blur-sm px-5 py-3.5 transition-all hover:border-brand-200 hover:bg-white"
                >
                  <Icon size={16} className="shrink-0 text-brand-500" />
                  <div>
                    <p className="text-sm font-semibold text-slate-900">{badge.label}</p>
                    <p className="text-xs text-slate-400">{badge.sub}</p>
                  </div>
                </motion.div>
              )
            })}
          </div>
        </div>
      </section>

      {/* ── Final CTA ──────────────────────────────────────────────────────── */}
      <section className="py-24">
        <div className="mx-auto max-w-4xl px-6">
          <motion.div
            initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }}
            className="relative overflow-hidden rounded-3xl border border-brand-200/60 bg-white/60 backdrop-blur-sm p-14 text-center"
          >
            {/* Radial glow — no waves */}
            <div className="pointer-events-none absolute inset-0 rounded-3xl"
              style={{ background: 'radial-gradient(ellipse 80% 60% at 50% 0%, rgba(37,99,235,0.07) 0%, transparent 70%)' }} />
            <div className="pointer-events-none absolute inset-0 rounded-3xl"
              style={{ background: 'radial-gradient(ellipse 50% 60% at 80% 100%, rgba(6,182,212,0.05) 0%, transparent 70%)' }} />

            <motion.div
              initial={{ opacity: 0, y: 12 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }}
              className="relative mb-4 inline-flex items-center gap-2 rounded-full border border-brand-200 bg-brand-50 px-4 py-1.5 text-xs font-semibold uppercase tracking-[0.2em] text-brand-600"
            >
              <Zap size={11} /> Ready to execute?
            </motion.div>

            <h2 className="relative mb-4 text-4xl font-extrabold tracking-tight text-slate-900 lg:text-5xl">
              Stop letting meetings<br />
              <span className="bg-gradient-to-r from-brand-600 via-cyan-500 to-purple-600 bg-clip-text text-transparent">
                die in notes.
              </span>
            </h2>
            <p className="relative mb-8 text-lg text-slate-500">
              Join 340+ teams that turned meetings into measurable results.
            </p>
            <button
              onClick={toPrimary}
              className="relative inline-flex items-center gap-2 rounded-full bg-brand-600 px-10 py-4 text-sm font-bold uppercase tracking-[0.15em] text-white transition-all hover:bg-brand-700 hover:shadow-[0_0_40px_rgba(37,99,235,0.3)] active:scale-[0.98]"
            >
              {isAuthenticated ? 'Go to Dashboard' : 'Get started free'}
              <ArrowRight size={16} className="transition-transform group-hover:translate-x-1" />
            </button>
            <p className="relative mt-4 text-xs text-slate-400">No credit card · 14-day trial · Cancel anytime</p>
          </motion.div>
        </div>
      </section>

      {/* ── Footer ─────────────────────────────────────────────────────────── */}
      <footer className="border-t border-slate-200/80 bg-white/40 backdrop-blur-sm py-12">
        <div className="mx-auto max-w-7xl px-6">
          <div className="mb-8 flex flex-col items-start justify-between gap-8 md:flex-row">
            <div className="max-w-xs">
              <div className="mb-3 flex items-center gap-2.5">
                <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-brand-600">
                  <Zap size={14} className="text-white" />
                </div>
                <span className="text-sm font-bold text-slate-900">MeetExec</span>
              </div>
              <p className="text-sm leading-relaxed text-slate-400">
                AI-powered meeting execution for teams that ship. Recording to results — automatically.
              </p>
            </div>

            <div className="grid grid-cols-3 gap-x-12 gap-y-2 text-sm text-slate-400">
              {['Product', 'Features', 'Pricing', 'Changelog',
                'Company', 'About', 'Blog', 'Careers',
                'Legal', 'Privacy', 'Terms', 'Security'].map((l) => (
                <a key={l} href="#" className="transition-colors hover:text-slate-900">{l}</a>
              ))}
            </div>
          </div>

          <div className="flex flex-col items-center justify-between gap-4 border-t border-slate-100 pt-6 sm:flex-row">
            <p className="text-xs text-slate-400">© 2025 MeetExec. All rights reserved.</p>
            <div className="flex items-center gap-4 text-slate-400">
              {[GithubIcon, TwitterIcon, LinkedinIcon].map((Icon, i) => (
                <a key={i} href="#" className="transition-colors hover:text-slate-900"><Icon size={16} /></a>
              ))}
            </div>
          </div>
        </div>
      </footer>
    </div>
  )
}

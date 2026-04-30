import { createContext, useContext, useState, type ReactNode } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { subscriptionApi } from '@/lib/api'
import type { CurrentSubscription, Plan } from '@/types'

// ── Subscription data context ─────────────────────────────────────────────────

interface SubscriptionContextValue {
  data: CurrentSubscription | null
  plans: Plan[]
  isLoading: boolean
  refetch: () => void
  upgrade: (planId: string, billingCycle?: string) => Promise<void>
  downgrade: (planId: string) => Promise<void>
  isUpgrading: boolean
}

const SubscriptionContext = createContext<SubscriptionContextValue | null>(null)

// ── Upgrade modal context ─────────────────────────────────────────────────────

interface UpgradeModalContextValue {
  isOpen: boolean
  open: (featureHint?: string) => void
  close: () => void
  featureHint: string | null
}

export const UpgradeModalContext = createContext<UpgradeModalContextValue>({
  isOpen: false,
  open: () => {},
  close: () => {},
  featureHint: null,
})

// ── Provider ──────────────────────────────────────────────────────────────────

export function SubscriptionProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient()
  const [modalOpen, setModalOpen] = useState(false)
  const [featureHint, setFeatureHint] = useState<string | null>(null)

  const { data, isLoading, refetch } = useQuery<CurrentSubscription>({
    queryKey: ['subscription', 'current'],
    queryFn: async () => {
      const res = await subscriptionApi.current()
      return res.data
    },
    staleTime: 60_000,
    retry: 1,
  })

  const { data: plansData } = useQuery<Plan[]>({
    queryKey: ['subscription', 'plans'],
    queryFn: async () => {
      const res = await subscriptionApi.plans()
      return res.data
    },
    staleTime: 5 * 60_000,
  })

  const upgradeMutation = useMutation({
    mutationFn: ({ planId, billingCycle }: { planId: string; billingCycle: string }) =>
      subscriptionApi.mockUpgrade(planId, billingCycle),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['subscription'] })
    },
  })

  const downgradeMutation = useMutation({
    mutationFn: ({ planId }: { planId: string }) =>
      subscriptionApi.mockDowngrade(planId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['subscription'] })
    },
  })

  const upgrade = async (planId: string, billingCycle = 'mock') => {
    await upgradeMutation.mutateAsync({ planId, billingCycle })
  }

  const downgrade = async (planId: string) => {
    await downgradeMutation.mutateAsync({ planId })
  }

  const modalCtx: UpgradeModalContextValue = {
    isOpen: modalOpen,
    open: (hint) => { setFeatureHint(hint ?? null); setModalOpen(true) },
    close: () => setModalOpen(false),
    featureHint,
  }

  return (
    <UpgradeModalContext.Provider value={modalCtx}>
      <SubscriptionContext.Provider
        value={{
          data: data ?? null,
          plans: plansData ?? [],
          isLoading,
          refetch,
          upgrade,
          downgrade,
          isUpgrading: upgradeMutation.isPending || downgradeMutation.isPending,
        }}
      >
        {children}
      </SubscriptionContext.Provider>
    </UpgradeModalContext.Provider>
  )
}

// ── Consumer hooks ────────────────────────────────────────────────────────────

export function useSubscriptionContext() {
  const ctx = useContext(SubscriptionContext)
  if (!ctx) throw new Error('useSubscriptionContext must be inside SubscriptionProvider')
  return ctx
}

export function useUpgradeModal() {
  return useContext(UpgradeModalContext)
}

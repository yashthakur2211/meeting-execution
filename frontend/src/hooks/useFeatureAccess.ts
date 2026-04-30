import { useSubscription } from './useSubscription'
import { useUpgradeModal } from '@/context/SubscriptionContext'

/**
 * Returns { allowed, requireFeature }.
 * Call requireFeature() to gate an action — it opens the upgrade modal if not allowed.
 */
export function useFeatureAccess(feature: string) {
  const { hasFeature } = useSubscription()
  const { open } = useUpgradeModal()
  const allowed = hasFeature(feature)

  const requireFeature = (): boolean => {
    if (allowed) return true
    open(feature)
    return false
  }

  return { allowed, requireFeature }
}

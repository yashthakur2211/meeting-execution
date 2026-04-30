import { useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { useSubscription } from '@/hooks/useSubscription'
import { useUpgradeModal } from '@/context/SubscriptionContext'
import { UpgradeBanner } from '@/components/ui/upgrade-banner'

export function QuotaWarningBanner() {
  const [dismissed, setDismissed] = useState(false)
  const { atMeetingLimit, nearMeetingLimit, meetingsUsed, meetingsLimit, meetingsPct } = useSubscription()
  const { open } = useUpgradeModal()

  const show = !dismissed && (atMeetingLimit || nearMeetingLimit)

  const description = atMeetingLimit
    ? `You've used all ${meetingsLimit} meetings this month.`
    : `${meetingsUsed} / ${meetingsLimit} meetings used this month (${meetingsPct}%).`

  return (
    <AnimatePresence>
      {show && (
        <motion.div
          initial={{ opacity: 0, y: -8 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -8 }}
          transition={{ duration: 0.25 }}
          style={{ padding: '6px 20px', display: 'flex', justifyContent: 'center' }}
        >
          <UpgradeBanner
            variant={atMeetingLimit ? 'red' : 'blue'}
            buttonText="Upgrade plan"
            description={description}
            onClick={() => open('meetings')}
            onClose={() => setDismissed(true)}
          />
        </motion.div>
      )}
    </AnimatePresence>
  )
}

import { useSubscriptionContext } from '@/context/SubscriptionContext'

/** Computed subscription helpers. Returns safe defaults while loading. */
export function useSubscription() {
  const { data, isLoading, plans, upgrade, downgrade, isUpgrading, refetch } =
    useSubscriptionContext()

  const plan = data?.plan
  const sub = data?.subscription
  const usage = data?.usage

  const planId = plan?.id ?? 'free'
  const isFree = planId === 'free'
  const isPro = planId === 'pro'
  const isMax = planId === 'max'
  const isTeams = planId === 'teams'
  const isOrg = planId === 'org'
  const isPaid = !isFree

  const meetingsLimit = plan?.meetings_per_month ?? 5
  const meetingsUsed = usage?.meetings_used ?? 0
  const meetingsRemaining = meetingsLimit === -1 ? Infinity : Math.max(0, meetingsLimit - meetingsUsed)
  const meetingsPct = meetingsLimit === -1 ? 0 : Math.min(100, Math.round((meetingsUsed / meetingsLimit) * 100))

  const audioLimit = plan?.max_audio_minutes ?? 30
  const audioUsed = usage?.audio_minutes_used ?? 0
  const audioPct = audioLimit === -1 ? 0 : Math.min(100, Math.round((audioUsed / audioLimit) * 100))

  const tasksLimit = plan?.max_tasks_per_meeting ?? 10
  const tasksUsed = usage?.tasks_created ?? 0
  const tasksPct = tasksLimit === -1 ? 0 : Math.min(100, Math.round((tasksUsed / tasksLimit) * 100))

  const atMeetingLimit = meetingsLimit !== -1 && meetingsUsed >= meetingsLimit
  const nearMeetingLimit = meetingsLimit !== -1 && meetingsPct >= 80
  const atTaskLimit = tasksLimit !== -1 && tasksUsed >= tasksLimit

  const hasFeature = (feature: string): boolean => {
    if (!plan) return false
    return Boolean((plan as unknown as Record<string, unknown>)[`feature_${feature}`])
  }

  return {
    // raw
    data,
    plan,
    sub,
    usage,
    plans,
    isLoading,
    isUpgrading,
    refetch,
    upgrade,
    downgrade,
    // plan flags
    planId,
    isFree,
    isPro,
    isMax,
    isTeams,
    isOrg,
    isPaid,
    // usage
    meetingsUsed,
    meetingsLimit,
    meetingsRemaining,
    meetingsPct,
    audioUsed,
    audioLimit,
    audioPct,
    tasksUsed,
    tasksLimit,
    tasksPct,
    atMeetingLimit,
    nearMeetingLimit,
    atTaskLimit,
    // feature access
    hasFeature,
  }
}

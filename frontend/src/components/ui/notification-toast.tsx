"use client";

import { useEffect, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X, CheckCircle2, Mail, AlertTriangle, Info } from "lucide-react";

export type NotificationType = "success" | "info" | "warning" | "email";

export interface Notification {
  id: string;
  type: NotificationType;
  title: string;
  message?: string;
}

interface NotificationToastProps {
  notifications: Notification[];
  onDismiss: (id: string) => void;
}

const TYPE_CONFIG: Record<NotificationType, {
  icon: React.ElementType;
  iconBg: string;
  iconColor: string;
  border: string;
  bg: string;
  titleColor: string;
  msgColor: string;
}> = {
  success: {
    icon: CheckCircle2,
    iconBg: "rgba(6,182,212,0.12)",
    iconColor: "#0891b2",
    border: "rgba(6,182,212,0.3)",
    bg: "rgba(255,255,255,0.97)",
    titleColor: "#0c4a6e",
    msgColor: "#0369a1",
  },
  email: {
    icon: Mail,
    iconBg: "rgba(6,182,212,0.12)",
    iconColor: "#0891b2",
    border: "rgba(6,182,212,0.3)",
    bg: "rgba(255,255,255,0.97)",
    titleColor: "#0c4a6e",
    msgColor: "#0369a1",
  },
  info: {
    icon: Info,
    iconBg: "rgba(99,179,237,0.15)",
    iconColor: "#0284c7",
    border: "rgba(99,179,237,0.35)",
    bg: "rgba(255,255,255,0.97)",
    titleColor: "#0c4a6e",
    msgColor: "#0369a1",
  },
  warning: {
    icon: AlertTriangle,
    iconBg: "rgba(251,191,36,0.15)",
    iconColor: "#d97706",
    border: "rgba(251,191,36,0.35)",
    bg: "rgba(255,255,255,0.97)",
    titleColor: "#78350f",
    msgColor: "#92400e",
  },
};

function ToastItem({
  notification,
  index,
  total,
  onDismiss,
}: {
  notification: Notification;
  index: number;
  total: number;
  onDismiss: (id: string) => void;
}) {
  const cfg = TYPE_CONFIG[notification.type];
  const Icon = cfg.icon;
  // Stack effect: cards behind are scaled down and shifted up slightly
  const stackOffset = (total - 1 - index) * 6;
  const stackScale = 1 - (total - 1 - index) * 0.04;

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: -24, scale: 0.92 }}
      animate={{
        opacity: index === total - 1 ? 1 : 0.85,
        y: -stackOffset,
        scale: stackScale,
        zIndex: index,
      }}
      exit={{ opacity: 0, y: -32, scale: 0.9, transition: { duration: 0.22 } }}
      transition={{ type: "spring", stiffness: 380, damping: 32 }}
      style={{
        position: index === 0 ? "relative" : "absolute",
        top: 0,
        left: 0,
        right: 0,
        transformOrigin: "top center",
        zIndex: index,
      }}
    >
      <div
        style={{
          background: cfg.bg,
          border: `1.5px solid ${cfg.border}`,
          borderRadius: 16,
          padding: "13px 14px",
          display: "flex",
          alignItems: "flex-start",
          gap: 11,
          boxShadow: "0 4px 24px rgba(6,182,212,0.10), 0 1px 4px rgba(0,0,0,0.06)",
          backdropFilter: "blur(12px)",
          minWidth: 460,
          maxWidth: 560,
        }}
      >
        {/* Icon */}
        <div style={{
          width: 32, height: 32, borderRadius: 9, flexShrink: 0,
          background: cfg.iconBg,
          display: "flex", alignItems: "center", justifyContent: "center",
        }}>
          <Icon size={15} color={cfg.iconColor} />
        </div>

        {/* Text */}
        <div style={{ flex: 1, minWidth: 0 }}>
          <p style={{ fontSize: 13, fontWeight: 700, color: cfg.titleColor, margin: 0 }}>
            {notification.title}
          </p>
          {notification.message && (
            <p style={{ fontSize: 12, color: cfg.msgColor, marginTop: 2, lineHeight: 1.4 }}>
              {notification.message}
            </p>
          )}
        </div>

        {/* Dismiss */}
        <button
          onClick={() => onDismiss(notification.id)}
          style={{
            flexShrink: 0, background: "none", border: "none",
            cursor: "pointer", padding: 3, borderRadius: 6,
            color: "#94a3b8", display: "flex", alignItems: "center",
          }}
          onMouseEnter={e => { (e.currentTarget as HTMLButtonElement).style.color = "#0891b2"; (e.currentTarget as HTMLButtonElement).style.background = "rgba(6,182,212,0.08)"; }}
          onMouseLeave={e => { (e.currentTarget as HTMLButtonElement).style.color = "#94a3b8"; (e.currentTarget as HTMLButtonElement).style.background = "none"; }}
        >
          <X size={13} />
        </button>
      </div>
    </motion.div>
  );
}

export function NotificationToast({ notifications, onDismiss }: NotificationToastProps) {
  return (
    <div style={{
      position: "fixed",
      top: 20,
      left: "50%",
      transform: "translateX(-50%)",
      zIndex: 99999,
      display: "flex",
      flexDirection: "column",
      alignItems: "center",
      gap: 8,
      pointerEvents: notifications.length === 0 ? "none" : "auto",
    }}>
      <AnimatePresence mode="sync">
        {notifications.map((n, i) => (
          <ToastItem
            key={n.id}
            notification={n}
            index={i}
            total={notifications.length}
            onDismiss={onDismiss}
          />
        ))}
      </AnimatePresence>
    </div>
  );
}

// ── Auto-dismiss wrapper ──────────────────────────────────────────────────────

export function AutoNotificationToast({
  notifications,
  onDismiss,
  duration = 5000,
}: NotificationToastProps & { duration?: number }) {
  const timers = useRef<Map<string, ReturnType<typeof setTimeout>>>(new Map());

  useEffect(() => {
    notifications.forEach((n) => {
      if (!timers.current.has(n.id)) {
        const t = setTimeout(() => {
          onDismiss(n.id);
          timers.current.delete(n.id);
        }, duration);
        timers.current.set(n.id, t);
      }
    });

    // Clean up timers for dismissed notifications
    timers.current.forEach((t, id) => {
      if (!notifications.find((n) => n.id === id)) {
        clearTimeout(t);
        timers.current.delete(id);
      }
    });
  }, [notifications, onDismiss, duration]);

  useEffect(() => {
    return () => { timers.current.forEach(clearTimeout); };
  }, []);

  return <NotificationToast notifications={notifications} onDismiss={onDismiss} />;
}

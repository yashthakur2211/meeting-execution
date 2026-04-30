import { useState, useCallback } from "react";
import type { Notification, NotificationType } from "@/components/ui/notification-toast";

let counter = 0;

export function useNotifications() {
  const [notifications, setNotifications] = useState<Notification[]>([]);

  const push = useCallback((
    type: NotificationType,
    title: string,
    message?: string,
  ) => {
    const id = `notif-${++counter}-${Date.now()}`;
    setNotifications((prev) => [...prev, { id, type, title, message }]);
    return id;
  }, []);

  const dismiss = useCallback((id: string) => {
    setNotifications((prev) => prev.filter((n) => n.id !== id));
  }, []);

  const clear = useCallback(() => setNotifications([]), []);

  return { notifications, push, dismiss, clear };
}

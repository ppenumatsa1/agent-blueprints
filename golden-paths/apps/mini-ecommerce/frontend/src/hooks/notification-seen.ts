import { useSyncExternalStore } from "react";

import type { Notification } from "../api/contract";

// The contract has no mark-read operation, so "seen" is a per-browser, per-account marker only.
const listeners = new Set<() => void>();
const storageKey = (accountId: string) => `mini-ecommerce.notifications-seen.${accountId}`;

function readSeen(accountId: string): number {
  try {
    return Number(window.localStorage.getItem(storageKey(accountId)) ?? 0) || 0;
  } catch {
    return 0;
  }
}

export function useSeenAt(accountId: string): number {
  return useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    () => readSeen(accountId),
  );
}

export function markNotificationsSeen(accountId: string, notifications: Notification[]): void {
  const newest = Math.max(0, ...notifications.map((item) => Date.parse(item.created_at) || 0));
  if (newest <= readSeen(accountId)) return;
  try {
    window.localStorage.setItem(storageKey(accountId), String(newest));
  } catch {
    return;
  }
  listeners.forEach((listener) => listener());
}

export const isUnseen = (item: Notification, seenAt: number): boolean =>
  !item.read_at && (Date.parse(item.created_at) || 0) > seenAt;

import { createContext, useContext, type ReactNode } from "react";

import type { ApiClient } from "./api/client";

interface Services {
  api: ApiClient;
  pollIntervalMs: number;
}

const ServicesContext = createContext<Services | null>(null);

export function ServicesProvider({
  api,
  pollIntervalMs,
  children,
}: Services & { children: ReactNode }) {
  return (
    <ServicesContext.Provider value={{ api, pollIntervalMs }}>{children}</ServicesContext.Provider>
  );
}

function useServices(): Services {
  const value = useContext(ServicesContext);
  if (!value) throw new Error("ServicesProvider is missing.");
  return value;
}

export const useApi = (): ApiClient => useServices().api;
export const usePollInterval = (): number => useServices().pollIntervalMs;

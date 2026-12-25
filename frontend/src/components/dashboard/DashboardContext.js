"use client";

import { createContext, useContext } from "react";

export const DashboardContext = createContext({
  user: null,
  setUser: () => {},
  refreshUser: async () => {},
});

export function useDashboardUser() {
  return useContext(DashboardContext);
}

"use client";

import { createContext, useContext } from "react";
import type { Me, Role } from "./types";

const SessionContext = createContext<Me | null>(null);

export const SessionProvider = SessionContext.Provider;

export function useMe() {
  const me = useContext(SessionContext);
  if (!me) throw new Error("useMe must be used inside the signed-in area.");
  return me;
}

/** Which screens each role sees. The backend still enforces every rule on its own. */
export const NAV_ROLES = {
  vouching: ["servant", "priest"],
  register: ["priest", "office"],
  families: ["priest", "office"],
  changeRequests: ["priest", "office"],
  registrations: ["priest", "office"],
  joinRequests: ["office"],
  assisted: ["office"],
  invitations: ["office"],
} as const satisfies Record<string, readonly Role[]>;

export type StaffScreen = keyof typeof NAV_ROLES;

export function canSee(me: Me, screen: StaffScreen) {
  return (NAV_ROLES[screen] as readonly Role[]).includes(me.role);
}

import type { AuthAccount, AuthClient } from "../auth/auth-client";
import { InMemoryApiClient } from "./in-memory-client";

const FLAG = "mini-ecommerce.dev-mock-signed-in";
const MOCK_ACCOUNT: AuthAccount = {
  id: "local-mock-account",
  name: "Local mock customer",
  username: "local-mock@example.invalid",
};

/** Development-only sign-in stand-in; it never produces a token and represents no real person. */
export class MockAuthClient implements AuthClient {
  async initialize() {
    return window.sessionStorage.getItem(FLAG) ? MOCK_ACCOUNT : null;
  }

  async signIn() {
    window.sessionStorage.setItem(FLAG, "1");
    return MOCK_ACCOUNT;
  }

  async signOut() {
    window.sessionStorage.removeItem(FLAG);
  }

  async getAccessToken(): Promise<string> {
    throw new Error("The mock sign-in issues no tokens.");
  }
}

export function createMockServices() {
  const api = new InMemoryApiClient({ latencyMs: 150, roles: ["Customer", "Admin"] });
  // Local demo of the scheduled fulfillment job.
  window.setInterval(() => api.advanceFulfillment(), 20000);
  return { auth: new MockAuthClient(), api, pollIntervalMs: 5000 };
}

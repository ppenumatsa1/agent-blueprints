import { render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";

import { App } from "../src/app";
import type { AuthAccount, AuthClient } from "../src/auth/auth-client";
import { InMemoryApiClient } from "../src/dev/in-memory-client";

export const ALICE: AuthAccount = {
  id: "acct-alice",
  name: "Test Customer",
  username: "t@example.test",
};

export class FakeAuthClient implements AuthClient {
  constructor(private account: AuthAccount | null = ALICE) {}
  initialize = async () => this.account;
  signIn = async () => {
    this.account = ALICE;
    return ALICE;
  };
  signOut = async () => {
    this.account = null;
  };
  getAccessToken = async () => "unused-in-tests";
}

export function renderApp({
  route = "/",
  api = new InMemoryApiClient(),
  auth = new FakeAuthClient(),
  pollIntervalMs = 60_000,
}: {
  route?: string;
  api?: InMemoryApiClient;
  auth?: FakeAuthClient;
  pollIntervalMs?: number;
} = {}) {
  const user = userEvent.setup();
  const view = render(
    <MemoryRouter initialEntries={[route]}>
      <App
        authClient={auth}
        apiClient={api}
        pollIntervalMs={pollIntervalMs}
        retryTransient={false}
      />
    </MemoryRouter>,
  );
  return { user, api, auth, ...view };
}

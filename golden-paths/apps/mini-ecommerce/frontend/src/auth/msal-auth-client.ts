import {
  InteractionRequiredAuthError,
  PublicClientApplication,
  type AccountInfo,
} from "@azure/msal-browser";

import type { ClientConfig } from "../config";
import type { AuthAccount, AuthClient } from "./auth-client";

// Accounts in any organizational directory; consumer Microsoft accounts are not accepted.
const AUTHORITY = "https://login.microsoftonline.com/organizations";

const toAccount = (account: AccountInfo): AuthAccount => ({
  id: account.homeAccountId,
  name: account.name || account.username,
  username: account.username,
});

export class MsalAuthClient implements AuthClient {
  private readonly app: PublicClientApplication;
  private account: AccountInfo | null = null;

  constructor(private readonly config: Pick<ClientConfig, "clientId" | "apiScope">) {
    this.app = new PublicClientApplication({
      auth: {
        clientId: config.clientId,
        authority: AUTHORITY,
        redirectUri: window.location.origin,
        postLogoutRedirectUri: window.location.origin,
      },
      cache: { cacheLocation: "sessionStorage" },
    });
  }

  async initialize(): Promise<AuthAccount | null> {
    await this.app.initialize();
    const redirect = await this.app.handleRedirectPromise();
    const accounts = this.app.getAllAccounts();
    this.account = redirect?.account ?? this.app.getActiveAccount() ?? accounts[0] ?? null;
    if (accounts.length > 1 && !redirect?.account && !this.app.getActiveAccount()) {
      // Never guess between cached accounts; ask the user to sign in again.
      this.account = null;
    }
    if (this.account) this.app.setActiveAccount(this.account);
    return this.account ? toAccount(this.account) : null;
  }

  async signIn(): Promise<void> {
    await this.app.loginRedirect({ scopes: [this.config.apiScope] });
  }

  async signOut(): Promise<void> {
    await this.app.logoutRedirect({ account: this.account ?? undefined });
  }

  async getAccessToken(): Promise<string> {
    if (!this.account) throw new Error("Sign in is required.");
    try {
      const result = await this.app.acquireTokenSilent({
        account: this.account,
        scopes: [this.config.apiScope],
      });
      return result.accessToken;
    } catch (error) {
      if (error instanceof InteractionRequiredAuthError) {
        await this.app.acquireTokenRedirect({
          account: this.account,
          scopes: [this.config.apiScope],
        });
      }
      throw error;
    }
  }
}

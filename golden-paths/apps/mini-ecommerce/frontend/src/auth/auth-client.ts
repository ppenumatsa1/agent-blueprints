export interface AuthAccount {
  id: string;
  name: string;
  username: string;
}

/** The organizational sign-in integration boundary; the UI never handles credentials. */
export interface AuthClient {
  /** Completes any pending redirect sign-in and returns the signed-in account, if any. */
  initialize(): Promise<AuthAccount | null>;
  /**
   * Redirect-based implementations navigate away and never resolve; in-page implementations
   * resolve with the signed-in account.
   */
  signIn(): Promise<AuthAccount | void>;
  signOut(): Promise<void>;
  /** Delegated access token for the API; the backend validates it and owns authorization. */
  getAccessToken(): Promise<string>;
}

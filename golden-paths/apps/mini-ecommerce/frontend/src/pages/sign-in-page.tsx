import { useState } from "react";

import { useAuth } from "../auth/auth-context";

export function SignInPage({ expired }: { expired: boolean }) {
  const { signIn } = useAuth();
  const [failed, setFailed] = useState(false);

  return (
    <main className="page page--narrow">
      <h1>Mini Shop</h1>
      <p>Sign in with your organizational Microsoft account to browse products and place orders.</p>
      {expired && (
        <p role="alert" className="notice notice--error">
          Your session has expired. Sign in again to continue.
        </p>
      )}
      {failed && (
        <p role="alert" className="notice notice--error">
          Sign-in could not be completed. Try again.
        </p>
      )}
      <button
        type="button"
        className="button"
        onClick={() => {
          setFailed(false);
          signIn().catch(() => setFailed(true));
        }}
      >
        Sign in
      </button>
    </main>
  );
}

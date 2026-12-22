import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import type { AuthAccount, AuthClient } from "./auth-client";

type AuthState =
  | { status: "loading" }
  | { status: "signed-out"; expired: boolean }
  | { status: "signed-in"; account: AuthAccount }
  | { status: "error" };

interface AuthContextValue {
  state: AuthState;
  signIn: () => Promise<void>;
  signOut: () => Promise<void>;
  /** Called when the API rejects the bearer token (401). */
  expireSession: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ client, children }: { client: AuthClient; children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: "loading" });

  useEffect(() => {
    let active = true;
    client
      .initialize()
      .then((account) => {
        if (active) {
          setState(
            account ? { status: "signed-in", account } : { status: "signed-out", expired: false },
          );
        }
      })
      .catch(() => {
        if (active) setState({ status: "error" });
      });
    return () => {
      active = false;
    };
  }, [client]);

  const signIn = useCallback(async () => {
    const account = await client.signIn();
    if (account) setState({ status: "signed-in", account });
  }, [client]);
  const signOut = useCallback(async () => {
    await client.signOut();
    setState({ status: "signed-out", expired: false });
  }, [client]);
  const expireSession = useCallback(
    () =>
      setState((current) =>
        current.status === "signed-in" ? { status: "signed-out", expired: true } : current,
      ),
    [],
  );
  const value = useMemo(
    () => ({ state, signIn, signOut, expireSession }),
    [state, signIn, signOut, expireSession],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider.");
  return value;
}

export function useAccount(): AuthAccount {
  const { state } = useAuth();
  if (state.status !== "signed-in") throw new Error("A signed-in account is required.");
  return state.account;
}

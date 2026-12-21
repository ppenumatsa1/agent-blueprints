import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";

import { HttpApiClient } from "./api/client";
import { App } from "./app";
import { MsalAuthClient } from "./auth/msal-auth-client";
import { ConfigError, readConfig } from "./config";
import "./styles.css";

async function createServices() {
  if (import.meta.env.DEV && import.meta.env.MODE === "mock") {
    const { createMockServices } = await import("./dev/mock-services");
    return createMockServices();
  }
  const config = readConfig(import.meta.env);
  const auth = new MsalAuthClient(config);
  const api = new HttpApiClient({
    baseUrl: config.apiBaseUrl,
    getAccessToken: () => auth.getAccessToken(),
  });
  return { auth, api, pollIntervalMs: config.pollIntervalMs };
}

async function start() {
  const rootElement = document.getElementById("root");
  if (!rootElement) throw new Error("The application root is missing.");
  const root = createRoot(rootElement);
  try {
    const services = await createServices();
    root.render(
      <StrictMode>
        <BrowserRouter>
          <App
            authClient={services.auth}
            apiClient={services.api}
            pollIntervalMs={services.pollIntervalMs}
          />
        </BrowserRouter>
      </StrictMode>,
    );
  } catch (error) {
    root.render(
      <main className="page page--narrow">
        <h1>Configuration required</h1>
        <p role="alert" className="notice notice--error">
          {error instanceof ConfigError
            ? error.message
            : "The application could not be configured. Check the build settings."}
        </p>
      </main>,
    );
  }
}

void start();

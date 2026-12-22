import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ApiError } from "../src/api/client";
import { InMemoryApiClient } from "../src/dev/in-memory-client";
import { FakeAuthClient, renderApp } from "./helpers";

describe("organizational sign-in boundary", () => {
  it("shows only the sign-in prompt and makes no API call until signed in", async () => {
    const api = new InMemoryApiClient();
    const spy = vi.spyOn(api, "listProducts");
    const { user } = renderApp({ api, auth: new FakeAuthClient(null) });

    expect(await screen.findByRole("button", { name: "Sign in" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Catalog" })).not.toBeInTheDocument();
    expect(spy).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByTestId("signed-in-user")).toHaveTextContent("Test Customer");
    expect(await screen.findAllByTestId("product-card")).not.toHaveLength(0);
  });

  it("signs out and discards the signed-in view", async () => {
    const { user } = renderApp();
    await screen.findAllByTestId("product-card");

    await user.click(screen.getByRole("button", { name: "Sign out" }));

    expect(await screen.findByRole("button", { name: "Sign in" })).toBeInTheDocument();
    expect(screen.queryByTestId("product-card")).not.toBeInTheDocument();
  });

  it("returns to sign-in with an explanation when the API rejects the token", async () => {
    const api = new InMemoryApiClient();
    const { user } = renderApp({ api });
    await screen.findAllByTestId("product-card");
    vi.spyOn(api, "getCart").mockRejectedValue(new ApiError(401, "unauthorized", "Invalid token."));

    await user.click(screen.getByRole("link", { name: "Cart" }));

    expect(await screen.findByText(/Your session has expired/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sign in" })).toBeInTheDocument();
    expect(screen.queryByTestId("product-card")).not.toBeInTheDocument();
  });

  it("reports an initialization failure instead of rendering the app", async () => {
    const auth = new FakeAuthClient();
    auth.initialize = async () => {
      throw new Error("boom");
    };
    renderApp({ auth });

    expect(await screen.findByRole("alert")).toHaveTextContent("Sign-in could not be started");
  });

  it("derives the Admin link from the API, not from the browser", async () => {
    const admin = new InMemoryApiClient({ roles: ["Customer", "Admin"] });
    renderApp({ api: admin });

    expect(await screen.findByRole("link", { name: "Admin" })).toHaveAttribute("href", "/admin");
  });

  it("does not show the Admin link to customers", async () => {
    renderApp();
    await screen.findByTestId("signed-in-user");
    await screen.findAllByTestId("product-card");

    expect(screen.queryByRole("link", { name: "Admin" })).not.toBeInTheDocument();
  });
});

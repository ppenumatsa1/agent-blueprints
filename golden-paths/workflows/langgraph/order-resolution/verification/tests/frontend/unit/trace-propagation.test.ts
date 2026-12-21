import { afterEach, expect, it, vi } from "vitest";

import { HttpWorkflowClient } from "../../../../frontend/src/api";

const parent = "00-1234567890abcdef1234567890abcdef-1234567890abcdef-01";
const record = {
  id: "synthetic-case",
  correlation_id: "synthetic-case",
  status: "pending",
  decision: "pending",
  payload: {},
  execution_complete: false,
  failure_code: null,
};

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

it("reports only a bounded preparation duration on workflow writes", async () => {
  const fetcher = vi.fn().mockImplementation(async () => Response.json(record));
  vi.stubGlobal("fetch", fetcher);
  vi.spyOn(performance, "now").mockReturnValueOnce(10).mockReturnValueOnce(52);
  const client = new HttpWorkflowClient(async () => "synthetic-token");
  await client.submit("reviewer", {}, "request-key");
  await client.read("synthetic-case");
  expect(fetcher.mock.calls[0][1].headers["X-Workflow-Browser-Prepare-Ms"]).toBe("42");
  expect(fetcher.mock.calls[1][1].headers).not.toHaveProperty("X-Workflow-Browser-Prepare-Ms");
});

it("propagates only an active W3C parent and resolves it after authentication for each request", async () => {
  let current = parent;
  const fetcher = vi.fn().mockImplementation(async () => Response.json(record));
  vi.stubGlobal("fetch", fetcher);
  const client = new HttpWorkflowClient(
    async () => "synthetic-token",
    () => current,
  );
  await client.read("synthetic-case");
  current = parent.slice(0, -2) + "00";
  await client.read("synthetic-case");
  expect(fetcher.mock.calls.map((call) => call[1].headers.traceparent)).toEqual([parent, current]);
  for (const [url, options] of fetcher.mock.calls) {
    expect(url).not.toContain(parent);
    expect(Object.keys(options.headers).sort()).toEqual(["Authorization", "traceparent"]);
    expect(options.body).toBeUndefined();
  }
});

it.each([
  undefined,
  "",
  "privacy-canary-baggage=secret",
  `${parent}\r\nbaggage: privacy-canary`,
  parent.replace("00-", "ff-"),
  parent.replace(/-01$/, "-zz"),
  `00-${"0".repeat(32)}-1234567890abcdef-01`,
  `00-1234567890abcdef1234567890abcdef-${"0".repeat(16)}-01`,
])("omits absent or invalid context without inventing a parent: %s", async (value) => {
  const fetcher = vi.fn().mockResolvedValue(Response.json(record));
  vi.stubGlobal("fetch", fetcher);
  await new HttpWorkflowClient(
    async () => "synthetic-token",
    () => value,
  ).read("synthetic-case");
  expect(fetcher.mock.calls[0][1].headers).toEqual({ Authorization: "Bearer synthetic-token" });
});

it("does not fail business requests when the telemetry owner fails", async () => {
  const fetcher = vi.fn().mockResolvedValue(Response.json(record));
  vi.stubGlobal("fetch", fetcher);
  const client = new HttpWorkflowClient(
    async () => "synthetic-token",
    () => {
      throw new Error("privacy-canary-telemetry-owner");
    },
  );
  await expect(client.read("synthetic-case")).resolves.toEqual(record);
  expect(fetcher.mock.calls[0][1].headers).not.toHaveProperty("traceparent");
});

it("preserves valid W3C flags without adding vendor trace state", async () => {
  const fetcher = vi.fn().mockResolvedValue(Response.json(record));
  vi.stubGlobal("fetch", fetcher);
  const sampledRandom = parent.slice(0, -2) + "03";
  await new HttpWorkflowClient(
    async () => "synthetic-token",
    () => sampledRandom,
  ).read("synthetic-case");
  expect(fetcher.mock.calls[0][1].headers.traceparent).toBe(sampledRandom);
  expect(fetcher.mock.calls[0][1].headers).not.toHaveProperty("tracestate");
});

it.each(["events", "activity"])(
  "propagates the active parent on the %s stream without baggage or state",
  async (stream) => {
    const fetcher = vi.fn().mockImplementation(
      async () =>
        new Response(
          new ReadableStream({
            start(controller) {
              controller.close();
            },
          }),
          { headers: { "Content-Type": "text/event-stream" } },
        ),
    );
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(
      async () => "synthetic-token",
      () => parent,
    );
    const signal = new AbortController().signal;
    if (stream === "events") await client.eventStream("synthetic-case", null, signal, vi.fn());
    else await client.activityStream("synthetic-case", signal, vi.fn());
    expect(fetcher.mock.calls[0][1].headers).toEqual({
      Authorization: "Bearer synthetic-token",
      Accept: "text/event-stream",
      traceparent: parent,
    });
    expect(fetcher.mock.calls[0][1].credentials).toBe("omit");
    expect(fetcher.mock.calls[0][1].redirect).toBe("error");
  },
);

import { ApiError, type CheckoutInput } from "../api/client";
import type { PaymentScenario } from "../api/contract";

/**
 * Holds the Idempotency-Key for one checkout intent. The key is kept only while the outcome of a
 * request is unknown (network failure, 5xx), so a retry replays the original result instead of
 * creating a second order. Any definitive answer, or a change of scenario, starts a new intent.
 */
export class CheckoutIntent {
  private current: { scenario: PaymentScenario; key: string } | null = null;

  constructor(private readonly newKey: () => string = () => crypto.randomUUID()) {}

  begin(scenario: PaymentScenario): CheckoutInput {
    if (this.current?.scenario !== scenario) {
      this.current = { scenario, key: this.newKey() };
    }
    return { paymentScenario: scenario, idempotencyKey: this.current.key };
  }

  settle(error?: unknown): void {
    if (error instanceof ApiError && error.outcomeUnknown) return;
    this.current = null;
  }
}

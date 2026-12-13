import type { WorkflowStudioProfile } from "./studio-profile";

export function parseRequestDraft(payload: string): Record<string, unknown> | undefined {
  try {
    const data: unknown = JSON.parse(payload);
    if (data && typeof data === "object" && !Array.isArray(data)) {
      return data as Record<string, unknown>;
    }
  } catch (error) {
    if (!(error instanceof SyntaxError)) throw error;
  }
  return undefined;
}

export function withSelectedRequestIntent(
  value: Readonly<Record<string, unknown>>,
  draft: Record<string, unknown> | undefined,
  intent: WorkflowStudioProfile["requestIntent"],
): Record<string, unknown> {
  const selected = intent?.options.find(({ value: option }) => option === draft?.[intent.field]);
  return intent && selected ? { ...value, [intent.field]: selected.value } : { ...value };
}

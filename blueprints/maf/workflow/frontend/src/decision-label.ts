import type { WorkflowHistoryItem } from "./api";

export function decisionLabel(
  { decision, status }: Pick<WorkflowHistoryItem, "decision" | "status">,
  approvalRequired?: boolean,
): string {
  if (decision !== "pending") return decision;
  // The API also uses "pending" for a null decision, including automatic completions.
  if (approvalRequired === false || status === "completed") return "Not applicable";
  return status === "pending" ? "pending" : "Not recorded";
}

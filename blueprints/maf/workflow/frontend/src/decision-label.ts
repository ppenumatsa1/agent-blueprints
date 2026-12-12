import type { WorkflowHistoryItem } from "./api";

export function decisionLabel(
  { decision, status }: Pick<WorkflowHistoryItem, "decision" | "status">,
  approvalRequired?: boolean,
  authoritative = false,
): string {
  if (decision !== "pending") return decision;
  if (authoritative) {
    if (approvalRequired === false) return "Not applicable";
    if (approvalRequired === undefined) return "Unavailable";
    return status === "pending" ? "pending" : "Not recorded";
  }
  // The API also uses "pending" for a null decision, including automatic completions.
  if (approvalRequired === false || status === "completed") return "Not applicable";
  return status === "pending" ? "pending" : "Not recorded";
}

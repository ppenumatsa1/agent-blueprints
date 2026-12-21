export const legacyWorkflowStages = [
  "authorization",
  "policy",
  "proposal",
  "approval",
  "effect",
  "persistence",
] as const;
export const workflowExecutors = ["triage", "policy", "resolution", "hitl"] as const;

export type LegacyWorkflowStage = (typeof legacyWorkflowStages)[number];
export type WorkflowExecutor = (typeof workflowExecutors)[number];

export const workflowStageLabels: Record<LegacyWorkflowStage, string> = {
  authorization: "Authorization",
  policy: "Policy",
  proposal: "Proposal",
  approval: "Approval",
  effect: "Effect",
  persistence: "Persistence",
};

export const workflowExecutorLabels: Record<WorkflowExecutor, string> = {
  triage: "Triage milestone",
  policy: "Policy milestone",
  resolution: "Resolution milestone",
  hitl: "HITL milestone",
};

export function isLegacyWorkflowStage(value: unknown): value is LegacyWorkflowStage {
  return typeof value === "string" && (legacyWorkflowStages as readonly string[]).includes(value);
}

export function isWorkflowExecutor(value: unknown): value is WorkflowExecutor {
  return typeof value === "string" && (workflowExecutors as readonly string[]).includes(value);
}

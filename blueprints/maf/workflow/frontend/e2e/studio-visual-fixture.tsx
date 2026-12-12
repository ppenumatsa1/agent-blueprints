import { createRoot } from "react-dom/client";

import { WorkflowWorkspace } from "../src/workspace";
import { fixtureCase, fixtureClient, fixtureProfile, fixtureView } from "../src/test/studio-fixtures";
import "../src/styles.css";

const client = fixtureClient({
  studioView: async () => ({
    ...fixtureView,
    decision_availability: { allowed: false, reason: "not_authorized" },
  }),
});
const root = document.getElementById("root");
if (!root) throw new Error("Missing visual fixture root");
createRoot(root).render(
  <WorkflowWorkspace
    signedIn
    signedInUser="synthetic.user@example.test"
    client={client}
    signIn={async () => {}}
    signOut={async () => {}}
    profile={{
      ...fixtureProfile,
      useCaseCatalog: {
        schema_version: "workflow-use-cases/1",
        status: "available",
        scenario_set: "synthetic",
        cases: [fixtureCase],
      },
    }}
  />,
);

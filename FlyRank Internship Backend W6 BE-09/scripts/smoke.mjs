// End-to-end smoke test: queue a workflow through the HTTP API, then poll the
// persisted run until Inngest finishes executing every decision node.
// Usage: node scripts/smoke.mjs [baseUrl]

const baseUrl = (process.argv[2] ?? "http://localhost:3000").replace(/\/$/, "");

const workflow = {
  name: "Customer triage (smoke test)",
  startNodeId: "intent",
  nodes: [
    {
      id: "intent",
      type: "decision",
      position: { x: 0, y: 180 },
      data: {
        label: "Intent router",
        prompt: "Is the customer asking for help with a problem?",
        isStart: true,
      },
    },
    {
      id: "support_urgency",
      type: "decision",
      position: { x: 360, y: 40 },
      data: {
        label: "Support urgency",
        prompt: "Is the customer blocked right now?",
      },
    },
    {
      id: "sales_fit",
      type: "decision",
      position: { x: 360, y: 350 },
      data: {
        label: "Sales qualification",
        prompt: "Is the customer ready to discuss pricing or a demo?",
      },
    },
    {
      id: "escalate",
      type: "decision",
      position: { x: 720, y: -70 },
      data: {
        label: "Escalation",
        prompt: "Should this be escalated to the on-call engineer?",
      },
    },
    {
      id: "self_serve",
      type: "decision",
      position: { x: 720, y: 150 },
      data: {
        label: "Self-serve",
        prompt: "Can the documentation solve the customer's problem?",
      },
    },
    {
      id: "demo",
      type: "decision",
      position: { x: 720, y: 390 },
      data: {
        label: "Demo booking",
        prompt: "Should we book a live demo this week?",
      },
    },
    {
      id: "nurture",
      type: "decision",
      position: { x: 720, y: 580 },
      data: {
        label: "Nurture",
        prompt: "Should this lead receive the pricing guide instead of a call?",
      },
    },
  ],
  edges: [
    ["intent", "yes", "support_urgency"],
    ["intent", "no", "sales_fit"],
    ["support_urgency", "yes", "escalate"],
    ["support_urgency", "no", "self_serve"],
    ["sales_fit", "yes", "demo"],
    ["sales_fit", "no", "nurture"],
  ].map(([source, branch, target]) => ({
    id: `${source}-${branch}-${target}`,
    type: "branch",
    source,
    target,
    sourceHandle: branch,
    targetHandle: "in",
    data: { branch },
  })),
};

const input =
  "I'm locked out of my account and login keeps failing. We launch tomorrow morning — can someone help?";

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function main() {
  const startResponse = await fetch(`${baseUrl}/api/workflows/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ workflow, input }),
  });
  const started = await startResponse.json();
  console.log("POST /api/workflows/run", startResponse.status, started);
  if (!startResponse.ok) process.exit(1);

  const runId = started.runId;
  for (let attempt = 0; attempt < 90; attempt += 1) {
    await sleep(1000);
    const response = await fetch(`${baseUrl}/api/runs/${runId}`);
    if (!response.ok) {
      console.error("GET run failed", response.status);
      process.exit(1);
    }
    const { run } = await response.json();
    process.stdout.write(
      `\r${run.status.padEnd(9)} steps=${run.trace.length} current=${run.currentNodeLabel ?? "-"}`,
    );
    if (run.status === "completed" || run.status === "failed") {
      console.log("\n");
      console.log("engine:", run.engine, "model:", run.model);
      for (const step of run.trace) {
        console.log(
          `${step.index + 1}. ${step.nodeLabel} -> ${step.answer} (${step.engine}, ${step.durationMs} ms) next=${step.nextNodeId ?? "END"}`,
        );
      }
      console.log("\nlogs:");
      for (const log of run.logs) console.log(`[${log.level}] ${log.message}`);
      if (run.error) console.log("ERROR:", run.error);
      process.exit(run.status === "completed" ? 0 : 1);
    }
  }
  console.error("\nTimed out waiting for the run.");
  process.exit(1);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});

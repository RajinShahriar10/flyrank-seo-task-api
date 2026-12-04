# BE-09 — AI Decision Flow

A visual React Flow editor where every node asks an LLM one YES/NO question. The answer selects the matching edge, and Inngest executes the traversal step by step in the background until the flow reaches an end.

Built with Next.js 16, React Flow (`@xyflow/react`), Inngest, the OpenAI SDK, Tailwind CSS 4 and shadcn-style UI primitives. It runs against a local Ollama model through the OpenAI-compatible API, so no paid key is required.

![Decision flow editor](docs/screenshots/01-editor.png)

## What it does

- Build a decision graph on a draggable canvas: add nodes, edit prompts, connect YES/NO branches, pick a start node and delete nodes/edges.
- Validate the graph before every run: missing prompts, missing start node, dangling edges, self-loops, duplicate YES/NO edges and cycles are rejected.
- Send the graph to Inngest with one click. Each decision node executes as its own `step.run()` inside the `run-decision-flow` function.
- The model answers only `YES` or `NO`; the runner follows the matching coloured edge and records every answer, engine, model and duration.
- Watch the run live: active node, animated traversed edge, decision trace, execution log and run history all update from persisted run state.
- Save/load flows locally, import/export workflow JSON, and reuse previous run inputs.

| Live run | Completed trace |
| --- | --- |
| ![Run in progress](docs/screenshots/02-running.png) | ![Decision trace](docs/screenshots/03-trace.png) |

| Run history | Inngest dev server |
| --- | --- |
| ![Run history](docs/screenshots/04-history.png) | ![Inngest runs](docs/screenshots/05-inngest-runs.png) |

## Stack

| Layer | Choice |
| --- | --- |
| App | Next.js 16.5 (App Router), React 19, TypeScript |
| Canvas | React Flow 13 (`@xyflow/react`) |
| Background jobs | Inngest 4.27 (local dev server) |
| Model call | OpenAI SDK 7 against any OpenAI-compatible endpoint |
| Local model | Ollama + `qwen2.5:3b` (default) |
| UI | Tailwind CSS 4, Radix primitives, CVA, lucide-react |
| Persistence | Browser `localStorage` for drafts/saved flows; ignored `.data/runs.json` for run records |

## Quick start

Prerequisites: Node.js 20+, npm and Ollama.

```cmd
ollama pull qwen2.5:3b
```

Install dependencies and create the local environment file:

```cmd
cd "FlyRank Internship Backend W6 BE-09"
npm install
copy .env.example .env.local
```

Set `.env.local` for local Ollama:

```env
OPENAI_API_KEY=ollama
OPENAI_BASE_URL=http://127.0.0.1:11434/v1
OPENAI_MODEL=qwen2.5:3b
INNGEST_DEV=1
```

The app is also configured for the real OpenAI API or Groq; use the commented examples in [`.env.example`](.env.example). The value of `OPENAI_API_KEY` can be any non-empty string for Ollama because the local server ignores it.

Run the two development services in separate terminals:

```cmd
npm run dev
```

```cmd
npm run inngest
```

- App: <http://localhost:3000>
- Inngest dev UI: <http://localhost:8288>

`npm run inngest` starts `inngest-cli dev` pointed at `http://localhost:3000/api/inngest`. It must stay running while flows execute.

## Using the editor

1. Pick the start node in the left outline, or press **Add decision** on the canvas.
2. Select a node and edit its label and YES/NO question in the **Build** inspector.
3. Drag from the green **YES** handle or rose **NO** handle into another node's input handle.
4. Press **Run flow** in the header (or **Start run** in the Run panel). The demo input is an urgent locked-out customer.
5. Watch the active node and edge on the canvas while the Run panel fills in the trace and logs.
6. Open **History** to reopen an earlier run or load its input into the Run panel.

The sample flow routes a support request through support urgency and escalation. With the default input the expected path is:

```text
Intent router -> YES -> Support urgency -> YES -> Escalation -> YES -> END
```

## How a run works

```text
Browser
  POST /api/workflows/run
        |
        v
  validate graph -> create queued run -> inngest.send("workflow/run")
        |
        v
  Inngest function: run-decision-flow
        |
        +-- step.run("start-run")        mark running
        +-- step.run("decide-0-intent")  LLM -> YES/NO -> next node
        +-- step.run("decide-1-...")     LLM -> YES/NO -> next node
        +-- ...
        +-- step.run("finish-run")       mark completed
        |
        v
  .data/runs.json  <-- polled by GET /api/runs/[runId]
        |
        v
  Browser trace, logs, canvas highlights
```

Details:

- **One node = one Inngest step.** Steps are named `decide-<index>-<nodeId>`, so retries and the Inngest UI show exactly where execution happened.
- **Dynamic traversal.** The next node is resolved from the model's answer and the edge with that branch. A missing branch ends the flow cleanly.
- **Safety limits.** The runner caps traversal at 48 steps and the API rejects cyclic or invalid graphs before anything is queued.
- **Strict model output.** The decision helper accepts only a single `YES` or `NO` token. Ambiguous output (for example `YES and NO`) is rejected.
- **Honest fallback.** If the model endpoint is offline or returns unusable output, a keyword heuristic keeps the demo runnable and the trace is labelled `engine: heuristic` instead of pretending an LLM answered.
- **Durable dev state.** Run records are written atomically to `.data/runs.json` (ignored by Git) and capped at the latest 80 runs. The UI polls while a run is queued/running.

### Graph contract

```json
{
  "name": "Customer triage",
  "startNodeId": "intent",
  "nodes": [
    {
      "id": "intent",
      "type": "decision",
      "position": { "x": 0, "y": 180 },
      "data": {
        "label": "Intent router",
        "prompt": "Is the customer asking for help with a problem?"
      }
    }
  ],
  "edges": [
    {
      "id": "intent-yes-support_urgency",
      "type": "branch",
      "source": "intent",
      "target": "support_urgency",
      "sourceHandle": "yes",
      "targetHandle": "in",
      "data": { "branch": "yes" }
    }
  ]
}
```

A node may have at most one outgoing YES edge and one outgoing NO edge. Edges without a `yes`/`no` source handle fall back to the edge data branch, then to `yes`.

## API

| Method | Route | Purpose |
| --- | --- | --- |
| `POST` | `/api/workflows/run` | Validate a workflow, create a run and send `workflow/run` to Inngest. Returns `202` with `runId`. |
| `GET` | `/api/runs` | List recent run summaries plus the configured engine/model. Supports `?limit=1..80`. |
| `GET` | `/api/runs/[runId]` | Full run record: status, trace, logs and error. |
| `DELETE` | `/api/runs/[runId]` | Remove a run from history. |
| `GET/POST/PUT` | `/api/inngest` | Inngest serve endpoint for the registered function. |

Example:

```cmd
curl -X POST http://localhost:3000/api/workflows/run ^
  -H "Content-Type: application/json" ^
  -d "{\"workflow\":{...},\"input\":\"I am locked out and launch tomorrow\"}"
```

## Reliability notes

`qwen2.5:3b` is small, so the decision system prompt uses a few-shot classifier framing rather than open-ended reasoning. The sample prompts are phrased as concrete questions ("Is the customer blocked right now?") instead of compound thresholds. The shared prompt and strict parser live in [`lib/decision.ts`](lib/decision.ts).

Verified direct model check for the default input:

```text
Intent router: YES
Support urgency: YES
Escalation: YES
```

## Proof

### End-to-end smoke test

[`scripts/smoke.mjs`](scripts/smoke.mjs) posts a workflow to the HTTP API and polls the persisted run until Inngest completes it. The latest run used the real Inngest dev server and Ollama:

```text
runId:  4147047a-d5ff-4492-9a3e-f8109ae25fdd
status: completed
engine: ollama
model:  qwen2.5:3b

1. Intent router -> YES (3865 ms) next=support_urgency
2. Support urgency -> YES (1130 ms) next=escalate
3. Escalation -> YES (1135 ms) next=END

[info] Event accepted by Inngest (01M90276VQDR6JMMTHKYTYBN5P).
[info] Inngest picked up run 4147047a for "Customer triage (smoke test)".
[decision] Intent router -> YES (ollama/qwen2.5:3b, 3865 ms)
[info] Following YES edge to "Support urgency".
[decision] Support urgency -> YES (ollama/qwen2.5:3b, 1130 ms)
[info] Following YES edge to "Escalation".
[decision] Escalation -> YES (ollama/qwen2.5:3b, 1135 ms)
[info] No YES edge connected - ending the flow here.
[success] Run completed after 3 decisions. Last node: Escalation.
```

The screenshot run (`fbebb37c-...`) completed in 4.7 seconds with the same path.

### Verification commands

```cmd
npm run typecheck
npm run build
node scripts/smoke.mjs
node scripts/capture.mjs
```

`capture.mjs` uses the locally installed Microsoft Edge through `playwright-core`; set `EDGE_PATH` if Edge lives elsewhere. The screenshots in `docs/screenshots/` are generated by that script.

## Project structure

```text
app/
  api/inngest/route.ts          Inngest serve endpoint
  api/runs/route.ts             run history + runtime info
  api/runs/[runId]/route.ts     run detail + delete
  api/workflows/run/route.ts    validate, create and queue a run
components/flow/
  decision-flow-app.tsx         editor state, polling, run controls
  decision-node.tsx             custom node with YES/NO handles
  branch-edge.tsx               custom coloured/animated branch edge
  build-panel.tsx               prompt and graph inspector
  run-panel.tsx                 input, trace, logs, status
  history-panel.tsx             persisted run list
lib/
  decision.ts                   OpenAI-compatible call + strict parsing
  inngest/functions.ts          dynamic traversal, one step per node
  server/store.ts               atomic JSON run store
  workflow.ts                   sample graph, validation, layout, drafts
scripts/
  smoke.mjs                     HTTP -> Inngest -> polling proof
  capture.mjs                   Playwright screenshots
docs/screenshots/               captured proof
```

## Limitations

- The run store is a development JSON file, not a production database.
- The Inngest dev server runs in memory; restarting it does not delete the app's persisted run records, but queued executions do not survive a dev-server restart.
- `qwen2.5:3b` is a demo-sized model. Larger OpenAI/Groq/Ollama models will produce better decisions; keep prompts concrete and answerable with YES or NO.

import { NextResponse } from "next/server";

import { getModelConfig } from "@/lib/decision";
import { inngest } from "@/lib/inngest/client";
import { createRun, updateRun } from "@/lib/server/store";
import type { RunRecord, WorkflowGraph } from "@/lib/types";
import {
  parseWorkflow,
  toSerializableWorkflow,
  validateWorkflow,
} from "@/lib/workflow";

export const runtime = "nodejs";

type RunBody = {
  workflow?: unknown;
  input?: unknown;
};

export async function POST(request: Request) {
  let body: RunBody;
  try {
    body = (await request.json()) as RunBody;
  } catch {
    return NextResponse.json({ error: "Send a JSON body." }, { status: 400 });
  }

  const input = typeof body.input === "string" ? body.input.trim() : "";
  if (!input) {
    return NextResponse.json(
      { error: "Add some workflow input before running." },
      { status: 400 },
    );
  }

  let workflow: WorkflowGraph;
  try {
    workflow = toSerializableWorkflow(parseWorkflow(body.workflow));
  } catch (error) {
    return NextResponse.json(
      {
        error:
          error instanceof Error ? error.message : "The workflow is not valid JSON.",
      },
      { status: 400 },
    );
  }

  const validation = validateWorkflow(workflow);
  if (!validation.valid) {
    return NextResponse.json(
      { error: "Fix the flow before running it.", details: validation.errors },
      { status: 422 },
    );
  }

  const config = getModelConfig();
  const now = new Date().toISOString();
  const runId = crypto.randomUUID();
  const run: RunRecord = {
    id: runId,
    workflowName: workflow.name,
    status: "queued",
    startedAt: now,
    currentNodeId: workflow.startNodeId,
    currentNodeLabel:
      workflow.nodes.find((node) => node.id === workflow.startNodeId)?.data.label ??
      null,
    input,
    trace: [],
    logs: [
      {
        at: now,
        level: "info",
        message: `Queued "${workflow.name}" with ${workflow.nodes.length} nodes. Sending event workflow/run.`,
      },
    ],
    engine: config.engine,
    model: config.model,
  };

  createRun(run);

  try {
    const sent = await inngest.send({
      name: "workflow/run",
      data: { runId, workflow, input },
    });
    updateRun(runId, (current) => ({
      ...current,
      logs: [
        ...current.logs,
        {
          at: new Date().toISOString(),
          level: "info",
          message: `Event accepted by Inngest (${sent.ids.join(", ")}).`,
        },
      ],
    }));
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "Could not reach Inngest.";
    const hint =
      "Could not reach the Inngest dev server. Start it with `npm run inngest` and try again.";
    updateRun(runId, (current) => ({
      ...current,
      status: "failed",
      error: `${hint} (${message})`,
      finishedAt: new Date().toISOString(),
      logs: [
        ...current.logs,
        { at: new Date().toISOString(), level: "error", message: hint },
      ],
    }));
    return NextResponse.json({ error: hint, runId }, { status: 502 });
  }

  return NextResponse.json(
    { runId, status: "queued", engine: config.engine, model: config.model },
    { status: 202 },
  );
}

import { decide } from "@/lib/decision";
import { inngest } from "@/lib/inngest/client";
import { getRun, updateRun } from "@/lib/server/store";
import type { RunRecord, TraceStep, WorkflowGraph } from "@/lib/types";
import { getNode, nextNodeId } from "@/lib/workflow";

type RunWorkflowEvent = {
  name: "workflow/run";
  data: {
    runId: string;
    workflow: WorkflowGraph;
    input: string;
  };
};

const MAX_STEPS = 48;

export const runDecisionFlow = inngest.createFunction(
  {
    id: "run-decision-flow",
    name: "Run decision flow",
    retries: 2,
    triggers: [{ event: "workflow/run" }],
  },
  async ({ event, step }) => {
    const { runId, workflow, input } = event.data as RunWorkflowEvent["data"];

    const markFailed = (message: string, currentNodeId?: string | null) => {
      updateRun(runId, (run) => ({
        ...run,
        status: "failed",
        error: message,
        currentNodeId: currentNodeId ?? run.currentNodeId ?? null,
        finishedAt: new Date().toISOString(),
        logs: [
          ...run.logs,
          { at: new Date().toISOString(), level: "error", message },
        ],
      }));
    };

    await step.run("start-run", async () => {
      const run = getRun(runId);
      if (!run) throw new Error(`Run ${runId} was not prepared by the API.`);
      updateRun(runId, {
        status: "running",
        currentNodeId: workflow.startNodeId,
        currentNodeLabel: getNode(workflow, workflow.startNodeId)?.data.label,
        logs: [
          ...run.logs,
          {
            at: new Date().toISOString(),
            level: "info",
            message: `Inngest picked up run ${runId.slice(0, 8)} for "${workflow.name}".`,
          },
        ],
      });
      return { started: true };
    });

    let nodeId: string | null = workflow.startNodeId;
    let index = 0;

    try {
      while (nodeId && index < MAX_STEPS) {
        const currentNode = getNode(workflow, nodeId);
        if (!currentNode) {
          throw new Error(`Traversal reached unknown node "${nodeId}".`);
        }

        const currentIndex = index;
        const currentId: string = nodeId;

        const stepResult = await step.run(
          `decide-${currentIndex}-${currentId}`,
          async () => {
            const node = getNode(workflow, currentId);
            if (!node) throw new Error(`Decision node "${currentId}" disappeared.`);
            const run = getRun(runId);
            if (!run) throw new Error(`Run ${runId} disappeared.`);

            const startedAt = new Date().toISOString();
            const startedMs = Date.now();
            const result = await decide({
              nodeLabel: node.data.label,
              prompt: node.data.prompt,
              input,
              context: run.trace,
            });
            const finishedAt = new Date().toISOString();
            const branch = result.answer === "YES" ? "yes" : "no";
            const nextId = nextNodeId(workflow, currentId, branch);
            const nextNode = nextId ? getNode(workflow, nextId) : undefined;
            const traceStep: TraceStep = {
              index: currentIndex,
              nodeId: currentId,
              nodeLabel: node.data.label,
              prompt: node.data.prompt,
              answer: result.answer,
              branch,
              nextNodeId: nextId,
              engine: result.engine,
              model: result.model,
              reason: result.reason,
              startedAt,
              finishedAt,
              durationMs: Date.now() - startedMs,
            };

            updateRun(runId, (latest) => {
              const trace = [
                ...latest.trace.filter((item) => item.index !== currentIndex),
                traceStep,
              ].sort((a, b) => a.index - b.index);
              const logs: RunRecord["logs"] = [
                ...latest.logs,
                {
                  at: finishedAt,
                  level: "decision",
                  message: `${node.data.label} → ${result.answer} (${result.engine}${
                    result.engine === "heuristic" ? "" : `/${result.model}`
                  }, ${traceStep.durationMs} ms)`,
                },
                {
                  at: finishedAt,
                  level: "info",
                  message: nextNode
                    ? `Following ${branch.toUpperCase()} edge to "${nextNode.data.label}".`
                    : `No ${branch.toUpperCase()} edge connected — ending the flow here.`,
                },
              ];
              return {
                ...latest,
                trace,
                logs,
                currentNodeId: nextId,
                currentNodeLabel: nextNode?.data.label ?? null,
                engine: result.engine,
                model: result.model,
              };
            });

            return {
              answer: result.answer,
              branch,
              nextNodeId: nextId,
              engine: result.engine,
            };
          },
        );

        nodeId = stepResult.nextNodeId;
        index += 1;
      }
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "The workflow run failed.";
      markFailed(message, nodeId);
      throw error;
    }

    const lastNode = getRun(runId)?.trace.at(-1)?.nodeLabel ?? "start";
    await step.run("finish-run", async () => {
      const run = getRun(runId);
      if (!run) throw new Error(`Run ${runId} disappeared before finishing.`);
      updateRun(runId, {
        status: "completed",
        finishedAt: new Date().toISOString(),
        currentNodeId: null,
        currentNodeLabel: null,
        logs: [
          ...run.logs,
          {
            at: new Date().toISOString(),
            level: "success",
            message: `Run completed after ${run.trace.length} decision${
              run.trace.length === 1 ? "" : "s"
            }. Last node: ${lastNode}.`,
          },
        ],
      });
      return { completed: true };
    });

    return { runId, decisions: index };
  },
);

import type { Edge, Node } from "@xyflow/react";

export type Branch = "yes" | "no";

export type NodeExecutionState = "idle" | "active" | "yes" | "no" | "error";

export type DecisionNodeData = {
  label: string;
  prompt: string;
  isStart?: boolean;
  execution?: NodeExecutionState;
} & Record<string, unknown>;

export type BranchEdgeData = {
  branch: Branch;
  active?: boolean;
} & Record<string, unknown>;

export type DecisionNode = Node<DecisionNodeData, "decision">;
export type BranchEdge = Edge<BranchEdgeData, "branch">;

export type WorkflowGraph = {
  name: string;
  startNodeId: string;
  nodes: DecisionNode[];
  edges: BranchEdge[];
};

export type DecisionEngine = "openai" | "groq" | "ollama" | "heuristic";

export type TraceStep = {
  index: number;
  nodeId: string;
  nodeLabel: string;
  prompt: string;
  answer: "YES" | "NO";
  branch: Branch;
  nextNodeId: string | null;
  engine: DecisionEngine;
  model: string;
  reason: string;
  startedAt: string;
  finishedAt: string;
  durationMs: number;
};

export type RunStatus = "queued" | "running" | "completed" | "failed";

export type RunLog = {
  at: string;
  level: "info" | "decision" | "success" | "error";
  message: string;
};

export type RunRecord = {
  id: string;
  workflowName: string;
  status: RunStatus;
  startedAt: string;
  finishedAt?: string;
  currentNodeId?: string | null;
  currentNodeLabel?: string | null;
  input: string;
  trace: TraceStep[];
  logs: RunLog[];
  error?: string;
  engine?: DecisionEngine;
  model?: string;
};

export type RunSummary = {
  id: string;
  workflowName: string;
  status: RunStatus;
  startedAt: string;
  finishedAt?: string;
  steps: number;
  finalNode?: string | null;
  input: string;
};

export type SavedWorkflow = {
  id: string;
  name: string;
  updatedAt: string;
  workflow: WorkflowGraph;
};

export type ValidationResult = {
  valid: boolean;
  errors: string[];
};

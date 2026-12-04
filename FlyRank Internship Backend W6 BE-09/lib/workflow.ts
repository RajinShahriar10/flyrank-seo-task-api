import type {
  Branch,
  BranchEdge,
  DecisionNode,
  SavedWorkflow,
  ValidationResult,
  WorkflowGraph,
} from "@/lib/types";

export const DEFAULT_INPUT =
  "I'm locked out of my account and login keeps failing. We launch tomorrow morning — can someone help?";

export const DEFAULT_WORKFLOW_NAME = "Customer triage";

export const SAMPLE_WORKFLOW: WorkflowGraph = {
  name: DEFAULT_WORKFLOW_NAME,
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
    branchEdge("intent", "yes", "support_urgency"),
    branchEdge("intent", "no", "sales_fit"),
    branchEdge("support_urgency", "yes", "escalate"),
    branchEdge("support_urgency", "no", "self_serve"),
    branchEdge("sales_fit", "yes", "demo"),
    branchEdge("sales_fit", "no", "nurture"),
  ],
};

export function branchEdge(
  source: string,
  branch: Branch,
  target: string,
): BranchEdge {
  return {
    id: `${source}-${branch}-${target}`,
    type: "branch",
    source,
    target,
    sourceHandle: branch,
    targetHandle: "in",
    data: { branch },
    animated: false,
  };
}

export function edgeBranch(edge: BranchEdge): Branch {
  return edge.data?.branch ?? (edge.sourceHandle === "no" ? "no" : "yes");
}

export function getNode(workflow: WorkflowGraph, nodeId: string) {
  return workflow.nodes.find((node) => node.id === nodeId);
}

export function nextNodeId(
  workflow: WorkflowGraph,
  nodeId: string,
  branch: Branch,
): string | null {
  return (
    workflow.edges.find(
      (edge) => edge.source === nodeId && edgeBranch(edge) === branch,
    )?.target ?? null
  );
}

export function validateWorkflow(workflow: WorkflowGraph): ValidationResult {
  const errors: string[] = [];
  const nodeIds = new Set(workflow.nodes.map((node) => node.id));

  if (!workflow.nodes.length) errors.push("Add at least one decision node.");
  if (!nodeIds.has(workflow.startNodeId)) {
    errors.push("Choose a start node.");
  }

  for (const node of workflow.nodes) {
    if (!node.data.prompt?.trim()) {
      errors.push(`"${node.data.label || node.id}" has an empty prompt.`);
    }
  }

  const branchesUsed = new Map<string, Set<Branch>>();
  for (const edge of workflow.edges) {
    if (!nodeIds.has(edge.source) || !nodeIds.has(edge.target)) {
      errors.push("An edge points at a missing node.");
      continue;
    }
    if (edge.source === edge.target) {
      errors.push("A node cannot connect to itself.");
    }
    const branch = edgeBranch(edge);
    const branches = branchesUsed.get(edge.source) ?? new Set<Branch>();
    if (branches.has(branch)) {
      errors.push(
        `"${edge.source}" has more than one ${branch.toUpperCase()} edge.`,
      );
    }
    branches.add(branch);
    branchesUsed.set(edge.source, branches);
  }

  // Any cycle can make a real workflow run forever, so reject it up front.
  const visiting = new Set<string>();
  const visited = new Set<string>();
  const adjacency = new Map<string, string[]>();
  for (const edge of workflow.edges) {
    const targets = adjacency.get(edge.source) ?? [];
    targets.push(edge.target);
    adjacency.set(edge.source, targets);
  }

  function walk(nodeId: string): boolean {
    if (visiting.has(nodeId)) return true;
    if (visited.has(nodeId)) return false;
    visiting.add(nodeId);
    for (const target of adjacency.get(nodeId) ?? []) {
      if (walk(target)) return true;
    }
    visiting.delete(nodeId);
    visited.add(nodeId);
    return false;
  }

  if ([...nodeIds].some((nodeId) => walk(nodeId))) {
    errors.push("The flow contains a cycle. Use a one-way decision tree.");
  }

  return { valid: errors.length === 0, errors: [...new Set(errors)] };
}

export function toSerializableWorkflow(workflow: WorkflowGraph): WorkflowGraph {
  return {
    name: workflow.name,
    startNodeId: workflow.startNodeId,
    nodes: workflow.nodes.map((node) => ({
      id: node.id,
      type: "decision",
      position: node.position,
      data: {
        label: node.data.label,
        prompt: node.data.prompt,
        isStart: node.id === workflow.startNodeId,
      },
    })),
    edges: workflow.edges.map((edge) => ({
      id: edge.id,
      type: "branch",
      source: edge.source,
      target: edge.target,
      sourceHandle: edge.sourceHandle,
      targetHandle: edge.targetHandle,
      data: { branch: edgeBranch(edge) },
    })),
  };
}

export function parseWorkflow(value: unknown): WorkflowGraph {
  if (!value || typeof value !== "object") {
    throw new Error("The imported JSON is not an object.");
  }
  const candidate = value as Partial<WorkflowGraph> & {
    nodes?: Array<Partial<DecisionNode>>;
    edges?: Array<Partial<BranchEdge>>;
  };
  if (!Array.isArray(candidate.nodes) || !Array.isArray(candidate.edges)) {
    throw new Error("The imported JSON needs nodes and edges arrays.");
  }

  const nodes: DecisionNode[] = candidate.nodes.map((node, index) => {
    if (!node?.id || !node.data || typeof node.data.prompt !== "string") {
      throw new Error(`Node ${index + 1} is missing an id or prompt.`);
    }
    return {
      id: String(node.id),
      type: "decision",
      position: node.position ?? { x: index * 280, y: 80 },
      data: {
        label: String(node.data.label || `Decision ${index + 1}`),
        prompt: String(node.data.prompt),
        isStart: Boolean(node.data.isStart),
      },
    };
  });

  const nodeIds = new Set(nodes.map((node) => node.id));
  const startNodeId =
    candidate.startNodeId && nodeIds.has(String(candidate.startNodeId))
      ? String(candidate.startNodeId)
      : (nodes.find((node) => node.data.isStart)?.id ?? nodes[0]?.id ?? "");

  const edges: BranchEdge[] = candidate.edges.map((edge, index) => {
    if (!edge?.source || !edge.target || !nodeIds.has(edge.source)) {
      throw new Error(`Edge ${index + 1} points at a missing node.`);
    }
    const branch: Branch =
      edge.data?.branch === "no" || edge.sourceHandle === "no" ? "no" : "yes";
    return {
      id: String(edge.id || `${edge.source}-${branch}-${edge.target}`),
      type: "branch",
      source: String(edge.source),
      target: String(edge.target),
      sourceHandle: branch,
      targetHandle: "in",
      data: { branch },
    };
  });

  return {
    name: String(candidate.name || "Imported workflow"),
    startNodeId,
    nodes,
    edges,
  };
}

export const SAVED_WORKFLOWS_KEY = "decision-flow:saved:v1";
export const DRAFT_KEY = "decision-flow:draft:v1";

export function readSavedWorkflows(): SavedWorkflow[] {
  if (typeof window === "undefined") return [];
  try {
    const parsed = JSON.parse(localStorage.getItem(SAVED_WORKFLOWS_KEY) ?? "[]");
    if (!Array.isArray(parsed)) return [];
    // Ignore entries written by older/broken versions instead of crashing the UI.
    return (parsed as SavedWorkflow[]).filter(
      (item) => item?.id && item.workflow?.nodes?.length,
    );
  } catch {
    return [];
  }
}

function writeSavedWorkflows(workflows: SavedWorkflow[]) {
  if (typeof window === "undefined") return;
  localStorage.setItem(SAVED_WORKFLOWS_KEY, JSON.stringify(workflows));
}

export function saveWorkflowToLibrary(workflow: WorkflowGraph): SavedWorkflow[] {
  const snapshot = toSerializableWorkflow(workflow);
  const saved = readSavedWorkflows();
  const existing = saved.find(
    (item) => item.name.toLowerCase() === workflow.name.toLowerCase(),
  );
  const entry: SavedWorkflow = {
    id: existing?.id ?? crypto.randomUUID(),
    name: workflow.name,
    updatedAt: new Date().toISOString(),
    workflow: snapshot,
  };
  const next = [entry, ...saved.filter((item) => item.id !== entry.id)];
  writeSavedWorkflows(next);
  return next;
}

export function removeSavedWorkflow(id: string): SavedWorkflow[] {
  const next = readSavedWorkflows().filter((item) => item.id !== id);
  writeSavedWorkflows(next);
  return next;
}

export function readDraft(): WorkflowGraph | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = localStorage.getItem(DRAFT_KEY);
    if (!raw) return null;
    return toSerializableWorkflow(parseWorkflow(JSON.parse(raw)));
  } catch {
    return null;
  }
}

export function writeDraft(workflow: WorkflowGraph) {
  if (typeof window === "undefined") return;
  try {
    localStorage.setItem(
      DRAFT_KEY,
      JSON.stringify(toSerializableWorkflow(workflow)),
    );
  } catch {
    // Quota or privacy-mode failures should never break the editor.
  }
}

export function traceKey(
  source: string,
  branch: Branch,
  target: string | null,
): string {
  return `${source}|${branch}|${target ?? ""}`;
}

export function edgeTraceKey(edge: BranchEdge): string {
  return traceKey(edge.source, edgeBranch(edge), edge.target);
}

/** Arrange a decision tree in columns by depth, ordered by the current Y. */
export function tidyLayout(
  nodes: DecisionNode[],
  edges: BranchEdge[],
  startNodeId: string,
): DecisionNode[] {
  if (!nodes.length) return nodes;

  const adjacency = new Map<string, string[]>();
  for (const edge of edges) {
    const targets = adjacency.get(edge.source) ?? [];
    if (!targets.includes(edge.target)) targets.push(edge.target);
    adjacency.set(edge.source, targets);
  }

  const root = nodes.some((node) => node.id === startNodeId)
    ? startNodeId
    : nodes[0].id;
  const depth = new Map<string, number>([[root, 0]]);
  const queue = [root];

  while (queue.length) {
    const current = queue.shift();
    if (!current) break;
    for (const next of adjacency.get(current) ?? []) {
      if (!depth.has(next)) {
        depth.set(next, (depth.get(current) ?? 0) + 1);
        queue.push(next);
      }
    }
  }

  const maxDepth = Math.max(0, ...depth.values());
  for (const node of nodes) {
    if (!depth.has(node.id)) depth.set(node.id, maxDepth + 1);
  }

  const layers = new Map<number, DecisionNode[]>();
  const originalOrder = new Map(nodes.map((node, index) => [node.id, index]));
  for (const node of nodes) {
    const layer = depth.get(node.id) ?? 0;
    const bucket = layers.get(layer) ?? [];
    bucket.push(node);
    layers.set(layer, bucket);
  }
  for (const bucket of layers.values()) {
    bucket.sort(
      (a, b) =>
        a.position.y - b.position.y ||
        (originalOrder.get(a.id) ?? 0) - (originalOrder.get(b.id) ?? 0),
    );
  }

  const position = new Map<string, { x: number; y: number }>();
  for (const [layer, bucket] of layers) {
    bucket.forEach((node, index) => {
      position.set(node.id, {
        x: layer * 330,
        y: (index - (bucket.length - 1) / 2) * 190,
      });
    });
  }

  return nodes.map((node) => ({
    ...node,
    position: position.get(node.id) ?? node.position,
  }));
}

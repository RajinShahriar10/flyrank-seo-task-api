"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Background,
  BackgroundVariant,
  Controls,
  MarkerType,
  MiniMap,
  Panel,
  ReactFlow,
  ReactFlowProvider,
  useEdgesState,
  useNodesState,
  useReactFlow,
  type Connection,
  type EdgeTypes,
  type NodeTypes,
} from "@xyflow/react";
import {
  Bot,
  Download,
  FolderOpen,
  History,
  LayoutGrid,
  Loader2,
  Maximize2,
  PenLine,
  Play,
  Plus,
  Save,
  Sparkles,
  Trash2,
  Upload,
  Workflow,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { BranchEdgeView } from "@/components/flow/branch-edge";
import { BuildPanel } from "@/components/flow/build-panel";
import { DecisionNodeCard } from "@/components/flow/decision-node";
import { FlowSidebar } from "@/components/flow/flow-sidebar";
import { HistoryPanel } from "@/components/flow/history-panel";
import { RunPanel, type RuntimeInfo } from "@/components/flow/run-panel";
import { cn } from "@/lib/utils";
import type {
  Branch,
  BranchEdge,
  DecisionNode,
  DecisionNodeData,
  NodeExecutionState,
  RunRecord,
  RunSummary,
  SavedWorkflow,
  WorkflowGraph,
} from "@/lib/types";
import {
  DEFAULT_INPUT,
  DEFAULT_WORKFLOW_NAME,
  SAMPLE_WORKFLOW,
  branchEdge,
  edgeBranch,
  edgeTraceKey,
  parseWorkflow,
  readDraft,
  readSavedWorkflows,
  removeSavedWorkflow,
  saveWorkflowToLibrary,
  tidyLayout,
  toSerializableWorkflow,
  traceKey,
  validateWorkflow,
  writeDraft,
} from "@/lib/workflow";

const nodeTypes = { decision: DecisionNodeCard } satisfies NodeTypes;
const edgeTypes = { branch: BranchEdgeView } satisfies EdgeTypes;

type Tab = "build" | "run" | "history";

type Notice = {
  id: number;
  message: string;
  tone: "info" | "success" | "error";
};

function cloneSampleNodes(): DecisionNode[] {
  return SAMPLE_WORKFLOW.nodes.map((node) => ({
    ...node,
    selected: false,
    data: { ...node.data },
  }));
}

function cloneSampleEdges(): BranchEdge[] {
  return SAMPLE_WORKFLOW.edges.map((edge) => ({ ...edge, selected: false }));
}

function makeNodeId() {
  return `node_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`;
}

function slugify(value: string) {
  return (
    value
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "") || "decision-flow"
  );
}

function durationText(run: RunRecord) {
  const start = new Date(run.startedAt).getTime();
  const end = run.finishedAt ? new Date(run.finishedAt).getTime() : Date.now();
  if (Number.isNaN(start) || Number.isNaN(end)) return "—";
  const ms = Math.max(0, end - start);
  if (ms < 1000) return `${Math.round(ms)} ms`;
  return `${(ms / 1000).toFixed(2)} s`;
}

export function DecisionFlowApp() {
  return (
    <ReactFlowProvider>
      <FlowWorkspace />
    </ReactFlowProvider>
  );
}

function FlowWorkspace() {
  const [nodes, setNodes, onNodesChange] = useNodesState<DecisionNode>(
    cloneSampleNodes(),
  );
  const [edges, setEdges, onEdgesChange] = useEdgesState<BranchEdge>(
    cloneSampleEdges(),
  );
  const [workflowName, setWorkflowName] = useState(DEFAULT_WORKFLOW_NAME);
  const [startNodeId, setStartNodeId] = useState(SAMPLE_WORKFLOW.startNodeId);
  const [input, setInput] = useState(DEFAULT_INPUT);
  const [tab, setTab] = useState<Tab>("build");
  const [run, setRun] = useState<RunRecord | null>(null);
  const [currentRunId, setCurrentRunId] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const [history, setHistory] = useState<RunSummary[]>([]);
  const [savedWorkflows, setSavedWorkflows] = useState<SavedWorkflow[]>([]);
  const [runtime, setRuntime] = useState<RuntimeInfo | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [showSavedMenu, setShowSavedMenu] = useState(false);

  const canvasRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const { fitView, screenToFlowPosition, setCenter } = useReactFlow<
    DecisionNode,
    BranchEdge
  >();

  const notify = useCallback(
    (message: string, tone: Notice["tone"] = "info") => {
      setNotice({ id: Date.now(), message, tone });
    },
    [],
  );

  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(null), 4200);
    return () => clearTimeout(timer);
  }, [notice]);

  const refreshHistory = useCallback(async () => {
    try {
      const response = await fetch("/api/runs?limit=40", { cache: "no-store" });
      if (!response.ok) return;
      const data = (await response.json()) as {
        runs?: RunSummary[];
        engine?: RuntimeInfo["engine"];
        model?: string;
        inngestDev?: boolean;
      };
      setHistory(Array.isArray(data.runs) ? data.runs : []);
      if (data.engine && data.model) {
        setRuntime({
          engine: data.engine,
          model: data.model,
          inngestDev: Boolean(data.inngestDev),
        });
      }
    } catch {
      // A transient network error should not break the editor.
    }
  }, []);

  // Restore the last draft + saved flows once the client is mounted.
  useEffect(() => {
    setSavedWorkflows(readSavedWorkflows());
    const draft = readDraft();
    if (draft) {
      setWorkflowName(draft.name);
      setStartNodeId(draft.startNodeId);
      setNodes(draft.nodes.map((node) => ({ ...node, selected: false })));
      setEdges(draft.edges.map((edge) => ({ ...edge, selected: false })));
    }
    void refreshHistory();
  }, [refreshHistory, setEdges, setNodes]);

  // Debounced draft autosave to localStorage.
  useEffect(() => {
    const timer = setTimeout(() => {
      writeDraft({
        name: workflowName.trim() || "Untitled flow",
        startNodeId,
        nodes,
        edges,
      });
    }, 450);
    return () => clearTimeout(timer);
  }, [nodes, edges, workflowName, startNodeId]);

  const liveWorkflow = useMemo<WorkflowGraph>(
    () =>
      toSerializableWorkflow({
        name: workflowName.trim() || "Untitled flow",
        startNodeId,
        nodes,
        edges,
      }),
    [workflowName, startNodeId, nodes, edges],
  );

  const validation = useMemo(() => validateWorkflow(liveWorkflow), [liveWorkflow]);

  // Poll the persisted run while Inngest is executing it.
  useEffect(() => {
    if (!currentRunId) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const load = async () => {
      try {
        const response = await fetch(`/api/runs/${currentRunId}`, {
          cache: "no-store",
        });
        if (response.status === 404) {
          if (!cancelled) {
            setRun(null);
            setCurrentRunId(null);
            setTab("history");
            notify("That run no longer exists.", "error");
            void refreshHistory();
          }
          return;
        }
        if (!response.ok) throw new Error(`Request failed (${response.status})`);
        const data = (await response.json()) as { run: RunRecord };
        if (cancelled) return;
        setRun(data.run);
        if (data.run.status === "queued" || data.run.status === "running") {
          timer = setTimeout(load, 700);
        } else {
          void refreshHistory();
        }
      } catch {
        if (!cancelled) timer = setTimeout(load, 1600);
      }
    };

    void load();
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [currentRunId, refreshHistory, notify]);

  const handleRun = useCallback(async () => {
    if (!input.trim()) {
      notify("Add some workflow input before running.", "error");
      setTab("run");
      return;
    }
    if (!validation.valid) {
      notify("Fix the flow validation issues first.", "error");
      setTab("build");
      return;
    }

    setStarting(true);
    setTab("run");
    try {
      const response = await fetch("/api/workflows/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ workflow: liveWorkflow, input }),
      });
      const data = (await response.json().catch(() => ({}))) as {
        runId?: string;
        error?: string;
        details?: string[];
      };
      if (!response.ok) {
        notify(data.error ?? "Could not start the run.", "error");
        if (data.runId) {
          setRun(null);
          setCurrentRunId(data.runId);
        }
        return;
      }
      setRun(null);
      setCurrentRunId(data.runId ?? null);
      notify("Run queued — Inngest is taking over.", "success");
    } catch {
      notify("Could not reach the backend. Is `npm run dev` running?", "error");
    } finally {
      setStarting(false);
    }
  }, [input, liveWorkflow, notify, validation.valid]);

  const selectNode = useCallback(
    (id: string) => {
      setNodes((current) =>
        current.map((node) => ({ ...node, selected: node.id === id })),
      );
      setEdges((current) => current.map((edge) => ({ ...edge, selected: false })));
      const node = nodes.find((item) => item.id === id);
      if (node) {
        void setCenter(node.position.x + 126, node.position.y + 85, {
          zoom: 1.05,
          duration: 450,
        });
      }
      setTab("build");
    },
    [nodes, setCenter, setEdges, setNodes],
  );

  const addNode = useCallback(() => {
    const rect = canvasRef.current?.getBoundingClientRect();
    const center = rect
      ? screenToFlowPosition({
          x: rect.left + rect.width / 2,
          y: rect.top + rect.height / 2,
        })
      : { x: 80, y: 80 };
    const id = makeNodeId();
    const node: DecisionNode = {
      id,
      type: "decision",
      position: {
        x: center.x + (nodes.length % 3) * 36 - 60,
        y: center.y + (nodes.length % 3) * 30 - 30,
      },
      selected: true,
      data: {
        label: `Decision ${nodes.length + 1}`,
        prompt: "",
        isStart: nodes.length === 0,
      },
    };
    setNodes((current) => [
      ...current.map((item) => ({ ...item, selected: false })),
      node,
    ]);
    setEdges((current) => current.map((edge) => ({ ...edge, selected: false })));
    if (nodes.length === 0) setStartNodeId(id);
    setTab("build");
  }, [nodes.length, screenToFlowPosition, setEdges, setNodes]);

  const updateNodeData = useCallback(
    (id: string, patch: Partial<DecisionNodeData>) => {
      setNodes((current) =>
        current.map((node) =>
          node.id === id ? { ...node, data: { ...node.data, ...patch } } : node,
        ),
      );
    },
    [setNodes],
  );

  const deleteNode = useCallback(
    (id: string) => {
      setNodes((current) => current.filter((node) => node.id !== id));
      setEdges((current) =>
        current.filter((edge) => edge.source !== id && edge.target !== id),
      );
      if (startNodeId === id) {
        const remaining = nodes.filter((node) => node.id !== id);
        setStartNodeId(remaining[0]?.id ?? "");
      }
      notify("Decision node deleted.", "info");
    },
    [nodes, notify, setEdges, setNodes, startNodeId],
  );

  const duplicateNode = useCallback(
    (id: string) => {
      const source = nodes.find((node) => node.id === id);
      if (!source) return;
      const copy: DecisionNode = {
        ...source,
        id: makeNodeId(),
        selected: true,
        position: { x: source.position.x + 56, y: source.position.y + 70 },
        data: {
          ...source.data,
          label: `${source.data.label} copy`,
          isStart: false,
        },
      };
      setNodes((current) => [
        ...current.map((node) => ({ ...node, selected: false })),
        copy,
      ]);
      setEdges((current) => current.map((edge) => ({ ...edge, selected: false })));
      notify("Node duplicated.", "success");
    },
    [nodes, notify, setEdges, setNodes],
  );

  const onConnect = useCallback(
    (connection: Connection) => {
      if (!connection.source || !connection.target) return;
      if (connection.source === connection.target) {
        notify("A node cannot connect to itself.", "error");
        return;
      }
      const branch: Branch = connection.sourceHandle === "no" ? "no" : "yes";
      setEdges((current) => {
        const kept = current
          .filter(
            (edge) =>
              !(edge.source === connection.source && edgeBranch(edge) === branch),
          )
          .map((edge) => ({ ...edge, selected: false }));
        return [
          ...kept,
          branchEdge(connection.source!, branch, connection.target!),
        ];
      });
      notify(`${branch.toUpperCase()} branch connected.`, "success");
    },
    [notify, setEdges],
  );

  const onNodesDelete = useCallback(
    (deleted: DecisionNode[]) => {
      const ids = new Set(deleted.map((node) => node.id));
      if (ids.has(startNodeId)) {
        const next = nodes.find((node) => !ids.has(node.id));
        setStartNodeId(next?.id ?? "");
      }
    },
    [nodes, startNodeId],
  );

  const loadWorkflow = useCallback(
    (workflow: WorkflowGraph) => {
      setWorkflowName(workflow.name);
      setStartNodeId(workflow.startNodeId);
      setNodes(workflow.nodes.map((node) => ({ ...node, selected: false })));
      setEdges(workflow.edges.map((edge) => ({ ...edge, selected: false })));
      setRun(null);
      setCurrentRunId(null);
      setTab("build");
      setShowSavedMenu(false);
      window.setTimeout(() => fitView({ padding: 0.22, duration: 550 }), 60);
      notify(`Loaded “${workflow.name}”.`, "success");
    },
    [fitView, notify, setEdges, setNodes],
  );

  const handleSave = useCallback(() => {
    const next = saveWorkflowToLibrary({
      name: workflowName.trim() || "Untitled flow",
      startNodeId,
      nodes,
      edges,
    });
    setSavedWorkflows(next);
    notify(`Saved “${workflowName.trim() || "Untitled flow"}” in this browser.`, "success");
  }, [edges, nodes, notify, startNodeId, workflowName]);

  const handleDeleteSaved = useCallback(
    (id: string) => {
      setSavedWorkflows(removeSavedWorkflow(id));
      notify("Saved flow removed.", "info");
    },
    [notify],
  );

  const handleTidy = useCallback(() => {
    setNodes((current) => tidyLayout(current, edges, startNodeId));
    window.setTimeout(() => fitView({ padding: 0.22, duration: 500 }), 60);
  }, [edges, fitView, setNodes, startNodeId]);

  const handleExport = useCallback(() => {
    const blob = new Blob([JSON.stringify(liveWorkflow, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${slugify(workflowName)}.json`;
    link.click();
    URL.revokeObjectURL(url);
    notify("Flow exported as JSON.", "success");
  }, [liveWorkflow, notify, workflowName]);

  const handleImportFile = useCallback(
    async (file: File) => {
      try {
        const text = await file.text();
        const workflow = parseWorkflow(JSON.parse(text));
        loadWorkflow(workflow);
        notify(`Imported “${workflow.name}”.`, "success");
      } catch (error) {
        notify(
          error instanceof Error ? error.message : "Could not import that file.",
          "error",
        );
      } finally {
        if (fileInputRef.current) fileInputRef.current.value = "";
      }
    },
    [loadWorkflow, notify],
  );

  const handleDeleteRun = useCallback(
    async (id: string) => {
      if (!window.confirm("Delete this run from history?")) return;
      try {
        const response = await fetch(`/api/runs/${id}`, { method: "DELETE" });
        if (!response.ok) throw new Error("Delete failed");
        if (currentRunId === id) {
          setCurrentRunId(null);
          setRun(null);
        }
        await refreshHistory();
        notify("Run deleted from history.", "success");
      } catch {
        notify("Could not delete that run.", "error");
      }
    },
    [currentRunId, notify, refreshHistory],
  );

  const selectedNode = nodes.find((node) => node.selected);
  const selectedEdge = selectedNode
    ? undefined
    : edges.find((edge) => edge.selected);

  const executionByNode = useMemo(() => {
    const map = new Map<string, NodeExecutionState>();
    if (!run) return map;
    for (const step of run.trace) {
      map.set(step.nodeId, step.answer === "YES" ? "yes" : "no");
    }
    if (run.currentNodeId) {
      if (run.status === "running" || run.status === "queued") {
        map.set(run.currentNodeId, "active");
      } else if (run.status === "failed") {
        map.set(run.currentNodeId, "error");
      }
    }
    return map;
  }, [run]);

  const decoratedNodes = useMemo(
    () =>
      nodes.map((node) => ({
        ...node,
        data: {
          ...node.data,
          execution: executionByNode.get(node.id) ?? "idle",
          isStart: node.id === startNodeId,
        },
      })),
    [executionByNode, nodes, startNodeId],
  );

  const traversedKeys = useMemo(
    () =>
      new Set(
        (run?.trace ?? []).map((step) =>
          traceKey(step.nodeId, step.branch, step.nextNodeId),
        ),
      ),
    [run],
  );

  const activeStep = run?.trace.at(-1);
  const isRunning = run?.status === "running" || run?.status === "queued";

  const decoratedEdges = useMemo(
    () =>
      edges.map((edge) => {
        const branch = edgeBranch(edge);
        const active =
          Boolean(isRunning) &&
          activeStep?.nodeId === edge.source &&
          activeStep?.branch === branch &&
          activeStep?.nextNodeId === edge.target;
        return {
          ...edge,
          animated: active,
          data: {
            ...edge.data,
            branch,
            active,
            traversed: traversedKeys.has(edgeTraceKey(edge)),
          },
          markerEnd: {
            type: MarkerType.ArrowClosed,
            color: branch === "yes" ? "#34d399" : "#fb7185",
            width: 16,
            height: 16,
          },
        };
      }),
    [activeStep, edges, isRunning, traversedKeys],
  );

  const tabs: Array<{
    id: Tab;
    label: string;
    icon: typeof PenLine;
    badge?: string | number;
  }> = [
    { id: "build", label: "Build", icon: PenLine },
    { id: "run", label: "Run", icon: Play, badge: run?.status },
    { id: "history", label: "History", icon: History, badge: history.length || undefined },
  ];

  return (
    <div className="flex h-dvh flex-col overflow-hidden">
      <header className="relative z-30 flex h-16 shrink-0 items-center gap-2.5 border-b border-border bg-[#081422]/90 px-3 backdrop-blur sm:px-4">
        <div className="flex items-center gap-2.5">
          <div className="grid size-9 shrink-0 place-items-center rounded-xl border border-primary/30 bg-primary/10 text-primary">
            <Workflow className="size-5" />
          </div>
          <div className="hidden sm:block">
            <p className="text-sm font-semibold leading-none">DecisionFlow</p>
            <p className="mt-1 text-[8px] uppercase tracking-[0.2em] text-muted-foreground">
              AI decision studio
            </p>
          </div>
        </div>

        <div className="mx-1 hidden h-8 w-px bg-border md:block" />

        <Input
          value={workflowName}
          onChange={(event) => setWorkflowName(event.target.value)}
          aria-label="Workflow name"
          className="h-8 w-[140px] border-transparent bg-transparent px-2 text-xs font-semibold hover:border-border focus-visible:border-primary/50 sm:w-[180px]"
        />

        {runtime && (
          <Badge
            variant="outline"
            className="hidden normal-case tracking-normal xl:inline-flex"
            title={`${runtime.engine} · ${runtime.model}`}
          >
            <Bot className="size-3" />
            {runtime.model}
          </Badge>
        )}
        <Badge
          variant={runtime?.inngestDev ? "default" : "outline"}
          className="hidden lg:inline-flex"
        >
          <span className="size-1.5 rounded-full bg-current" />
          {runtime?.inngestDev ? "Inngest dev" : "Inngest"}
        </Badge>

        <div className="ml-auto flex items-center gap-1">
          <Button size="sm" variant="ghost" onClick={handleSave} title="Save flow">
            <Save />
            <span className="hidden lg:inline">Save</span>
          </Button>

          <div className="relative">
            <Button
              size="sm"
              variant="ghost"
              onClick={() => setShowSavedMenu((value) => !value)}
              title="Load a saved flow"
            >
              <FolderOpen />
              <span className="hidden lg:inline">Load</span>
            </Button>
            {showSavedMenu && (
              <>
                <button
                  type="button"
                  aria-hidden
                  tabIndex={-1}
                  className="fixed inset-0 z-40 cursor-default"
                  onClick={() => setShowSavedMenu(false)}
                />
                <div className="absolute right-0 top-10 z-50 w-72 rounded-xl border border-border bg-card p-2 shadow-[0_24px_60px_rgba(0,0,0,0.5)]">
                  <div className="flex items-center justify-between px-2 py-1.5">
                    <span className="text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
                      Saved flows
                    </span>
                    <span className="text-[9px] text-muted-foreground">
                      {savedWorkflows.length}
                    </span>
                  </div>
                  <div className="max-h-72 space-y-1 overflow-y-auto scroll-thin">
                    {savedWorkflows.length === 0 && (
                      <p className="rounded-lg border border-dashed border-border p-3 text-[10px] leading-relaxed text-muted-foreground">
                        No saved flows yet. Hit Save to snapshot the current
                        canvas.
                      </p>
                    )}
                    {savedWorkflows.map((item) => (
                      <div
                        key={item.id}
                        className="flex items-center gap-1 rounded-lg border border-transparent px-1.5 py-1.5 transition hover:border-border hover:bg-accent/50"
                      >
                        <button
                          type="button"
                          className="min-w-0 flex-1 text-left"
                          onClick={() => loadWorkflow(item.workflow)}
                        >
                          <span className="block truncate text-[11px] font-medium">
                            {item.name}
                          </span>
                          <span className="block text-[9px] text-muted-foreground">
                            {item.workflow.nodes.length} nodes ·{" "}
                            {new Date(item.updatedAt).toLocaleDateString()}
                          </span>
                        </button>
                        <button
                          type="button"
                          aria-label={`Delete ${item.name}`}
                          onClick={() => handleDeleteSaved(item.id)}
                          className="rounded p-1 text-muted-foreground/60 transition hover:bg-destructive/15 hover:text-destructive"
                        >
                          <Trash2 className="size-3" />
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              </>
            )}
          </div>

          <Button
            size="sm"
            variant="ghost"
            onClick={() => fileInputRef.current?.click()}
            title="Import JSON"
          >
            <Upload />
            <span className="hidden xl:inline">Import</span>
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={handleExport}
            title="Export JSON"
          >
            <Download />
            <span className="hidden xl:inline">Export</span>
          </Button>

          <Button
            size="sm"
            onClick={handleRun}
            disabled={starting || Boolean(isRunning) || !validation.valid}
            className="ml-1"
          >
            {starting || isRunning ? (
              <Loader2 className="animate-spin" />
            ) : (
              <Play />
            )}
            <span className="hidden sm:inline">
              {starting || isRunning ? "Running…" : "Run flow"}
            </span>
          </Button>
        </div>
      </header>

      <div className="flex min-h-0 flex-1">
        <FlowSidebar
          nodes={decoratedNodes}
          edges={edges}
          startNodeId={startNodeId}
          errors={validation.errors}
          valid={validation.valid}
          savedWorkflows={savedWorkflows}
          activeNodeId={run?.currentNodeId ?? null}
          onSelectNode={selectNode}
          onSetStart={setStartNodeId}
          onAddNode={addNode}
          onSave={handleSave}
          onLoadSaved={(item) => loadWorkflow(item.workflow)}
          onDeleteSaved={handleDeleteSaved}
        />

        <main
          ref={canvasRef}
          className="relative min-w-0 flex-1 bg-[#06101d]"
        >
          <ReactFlow
            nodes={decoratedNodes}
            edges={decoratedEdges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onConnect={onConnect}
            onNodesDelete={onNodesDelete}
            nodeTypes={nodeTypes}
            edgeTypes={edgeTypes}
            defaultEdgeOptions={{ type: "branch" }}
            deleteKeyCode={["Backspace", "Delete"]}
            fitView
            fitViewOptions={{ padding: 0.22 }}
            minZoom={0.3}
            maxZoom={1.7}
            connectionLineStyle={{ stroke: "#2dd4bf", strokeWidth: 2 }}
            className="[&_.react-flow__pane]:cursor-grab"
          >
            <Background
              variant={BackgroundVariant.Dots}
              gap={24}
              size={1.2}
              color="#1b3450"
            />
            <Controls position="bottom-left" showInteractive={false} />
            <MiniMap
              pannable
              zoomable
              position="bottom-right"
              maskColor="rgba(7, 17, 31, 0.72)"
              nodeColor={(node) => {
                const state = (node.data as DecisionNodeData | undefined)
                  ?.execution;
                if (state === "yes") return "#34d399";
                if (state === "no") return "#fb7185";
                if (state === "active") return "#2dd4bf";
                if (state === "error") return "#f87171";
                return "#28415f";
              }}
            />
            <Panel position="top-left" className="!m-3">
              <div className="flex items-center gap-1 rounded-xl border border-border bg-card/90 p-1.5 shadow-[0_12px_30px_rgba(0,0,0,0.3)] backdrop-blur">
                <Button size="sm" onClick={addNode}>
                  <Plus /> Add decision
                </Button>
                <Button size="sm" variant="ghost" onClick={handleTidy}>
                  <LayoutGrid />
                  <span className="hidden md:inline">Tidy</span>
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => fitView({ padding: 0.22, duration: 500 })}
                  title="Fit view"
                >
                  <Maximize2 />
                </Button>
              </div>
            </Panel>
            <Panel position="top-right" className="!m-3">
              <div className="flex items-center gap-2 rounded-full border border-border bg-card/90 px-3 py-1.5 text-[10px] text-muted-foreground shadow-lg backdrop-blur">
                <span
                  className={cn(
                    "size-1.5 rounded-full",
                    isRunning
                      ? "animate-pulse bg-primary"
                      : run?.status === "completed"
                        ? "bg-yes"
                        : run?.status === "failed"
                          ? "bg-destructive"
                          : "bg-muted-foreground/40",
                  )}
                />
                {run
                  ? `${run.status} · ${run.trace.length} steps · ${durationText(run)}`
                  : "idle · drag a YES/NO handle to connect"}
              </div>
            </Panel>
          </ReactFlow>

          {nodes.length === 0 && (
            <div className="pointer-events-none absolute inset-0 z-10 flex items-center justify-center">
              <div className="rounded-2xl border border-dashed border-border bg-card/80 p-8 text-center backdrop-blur">
                <Sparkles className="mx-auto size-8 text-primary" />
                <p className="mt-3 text-sm font-semibold">Build your first flow</p>
                <p className="mt-1 max-w-xs text-[11px] leading-relaxed text-muted-foreground">
                  Add a decision, write a yes/no prompt, then drag from the YES
                  and NO handles to branch.
                </p>
                <Button className="pointer-events-auto mt-4" onClick={addNode}>
                  <Plus /> Add decision
                </Button>
              </div>
            </div>
          )}
        </main>

        <aside className="hidden w-[372px] shrink-0 flex-col border-l border-border bg-[#081422]/75 md:flex">
          <div className="flex shrink-0 border-b border-border">
            {tabs.map((item) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setTab(item.id)}
                  className={cn(
                    "relative flex flex-1 items-center justify-center gap-1.5 px-2 py-3 text-[11px] font-medium transition",
                    tab === item.id
                      ? "text-primary"
                      : "text-muted-foreground hover:text-foreground",
                  )}
                >
                  <Icon className="size-3.5" />
                  {item.label}
                  {item.badge && (
                    <span
                      className={cn(
                        "rounded-full px-1.5 py-0.5 text-[8px] font-semibold uppercase tracking-wide",
                        item.id === "history"
                          ? "bg-secondary text-muted-foreground"
                          : "bg-primary/15 text-primary",
                      )}
                    >
                      {item.badge}
                    </span>
                  )}
                  {tab === item.id && (
                    <span className="absolute inset-x-3 bottom-0 h-0.5 rounded-full bg-primary" />
                  )}
                </button>
              );
            })}
          </div>

          <ScrollArea className="min-h-0 flex-1">
            {tab === "build" && (
              <BuildPanel
                node={selectedNode}
                edge={selectedEdge}
                nodes={nodes}
                edges={edges}
                startNodeId={startNodeId}
                errors={validation.errors}
                valid={validation.valid}
                starting={starting}
                onUpdateNode={updateNodeData}
                onSetStart={(id) => setStartNodeId(id)}
                onDeleteNode={deleteNode}
                onDuplicateNode={duplicateNode}
                onDeleteEdge={(id) =>
                  setEdges((current) => current.filter((edge) => edge.id !== id))
                }
                onAddNode={addNode}
                onRun={handleRun}
              />
            )}

            {tab === "run" && (
              <RunPanel
                input={input}
                onInputChange={setInput}
                onRun={handleRun}
                starting={starting}
                run={run}
                runtime={runtime}
                valid={validation.valid}
                errors={validation.errors}
                onSelectNode={selectNode}
              />
            )}

            {tab === "history" && (
              <HistoryPanel
                runs={history}
                currentRunId={currentRunId}
                onOpen={(id) => {
                  setRun(null);
                  setCurrentRunId(id);
                  setTab("run");
                }}
                onDelete={handleDeleteRun}
                onRefresh={() => void refreshHistory()}
                onUseInput={(value) => {
                  setInput(value);
                  setTab("run");
                  notify("Input loaded into the run panel.", "success");
                }}
              />
            )}
          </ScrollArea>
        </aside>
      </div>

      <input
        ref={fileInputRef}
        type="file"
        accept="application/json,.json"
        className="hidden"
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) void handleImportFile(file);
        }}
      />

      {notice && (
        <div
          className={cn(
            "fixed bottom-5 left-1/2 z-[100] -translate-x-1/2 rounded-xl border px-4 py-2.5 text-xs shadow-[0_20px_60px_rgba(0,0,0,0.5)] backdrop-blur",
            notice.tone === "success" &&
              "border-yes/40 bg-[#0a241c] text-yes",
            notice.tone === "error" &&
              "border-destructive/40 bg-[#2a1015] text-destructive",
            notice.tone === "info" && "border-border bg-card text-foreground",
          )}
        >
          {notice.message}
        </div>
      )}
    </div>
  );
}

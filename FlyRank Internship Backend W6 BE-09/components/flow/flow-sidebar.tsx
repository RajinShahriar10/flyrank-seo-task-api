"use client";

import {
  CircleAlert,
  CircleCheck,
  GitBranch,
  Play,
  Plus,
  Save,
  Trash2,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { cn, formatDate } from "@/lib/utils";
import type {
  BranchEdge,
  DecisionNode,
  SavedWorkflow,
} from "@/lib/types";

type FlowSidebarProps = {
  nodes: DecisionNode[];
  edges: BranchEdge[];
  startNodeId: string;
  errors: string[];
  valid: boolean;
  savedWorkflows: SavedWorkflow[];
  activeNodeId?: string | null;
  onSelectNode: (id: string) => void;
  onSetStart: (id: string) => void;
  onAddNode: () => void;
  onSave: () => void;
  onLoadSaved: (item: SavedWorkflow) => void;
  onDeleteSaved: (id: string) => void;
};

const executionDot: Record<string, string> = {
  idle: "bg-muted-foreground/30",
  active: "bg-primary animate-pulse",
  yes: "bg-yes",
  no: "bg-no",
  error: "bg-destructive",
};

export function FlowSidebar({
  nodes,
  edges,
  startNodeId,
  errors,
  valid,
  savedWorkflows,
  activeNodeId,
  onSelectNode,
  onSetStart,
  onAddNode,
  onSave,
  onLoadSaved,
  onDeleteSaved,
}: FlowSidebarProps) {
  return (
    <aside className="hidden w-[268px] shrink-0 flex-col border-r border-border bg-[#081422]/70 xl:flex">
      <div className="flex items-center justify-between border-b border-border px-4 py-3">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted-foreground">
            Outline
          </p>
          <p className="text-xs font-semibold">{nodes.length} decisions</p>
        </div>
        <Button size="icon" variant="secondary" onClick={onAddNode} title="Add decision">
          <Plus />
        </Button>
      </div>

      <ScrollArea className="min-h-0 flex-1">
        <div className="space-y-5 p-3">
          <div className="space-y-1">
            {nodes.map((node, index) => {
              const outgoing = edges.filter((edge) => edge.source === node.id);
              return (
                <button
                  key={node.id}
                  type="button"
                  onClick={() => onSelectNode(node.id)}
                  className={cn(
                    "group flex w-full items-center gap-2 rounded-lg border border-transparent px-2 py-2 text-left transition",
                    node.selected && "border-primary/30 bg-primary/10",
                    activeNodeId === node.id && "border-primary/50 bg-primary/10",
                    !node.selected && "hover:border-border hover:bg-accent/50",
                  )}
                >
                  <span
                    className={cn(
                      "size-1.5 shrink-0 rounded-full",
                      executionDot[node.data.execution ?? "idle"],
                    )}
                  />
                  <span className="w-4 shrink-0 text-center font-mono text-[9px] text-muted-foreground/60">
                    {index + 1}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-[11px] font-medium">
                      {node.data.label || "Untitled"}
                    </span>
                    <span className="block text-[9px] text-muted-foreground">
                      {outgoing.length}/2 branches connected
                    </span>
                  </span>
                  {node.id === startNodeId ? (
                    <span className="rounded bg-primary/15 px-1 py-0.5 text-[8px] font-bold uppercase tracking-wider text-primary">
                      start
                    </span>
                  ) : (
                    <span
                      role="button"
                      tabIndex={0}
                      title="Set as start node"
                      onClick={(event) => {
                        event.stopPropagation();
                        onSetStart(node.id);
                      }}
                      onKeyDown={(event) => {
                        if (event.key === "Enter" || event.key === " ") {
                          event.stopPropagation();
                          onSetStart(node.id);
                        }
                      }}
                      className="rounded p-1 text-muted-foreground/0 transition hover:bg-primary/10 hover:text-primary group-hover:text-muted-foreground/50"
                    >
                      <Play className="size-3" />
                    </span>
                  )}
                </button>
              );
            })}
            {!nodes.length && (
              <div className="rounded-lg border border-dashed border-border p-4 text-center text-[11px] text-muted-foreground">
                No decisions yet.
                <Button
                  size="sm"
                  variant="secondary"
                  className="mt-2 w-full"
                  onClick={onAddNode}
                >
                  <Plus /> Add the first node
                </Button>
              </div>
            )}
          </div>

          <div className="rounded-xl border border-border bg-background/40 p-3">
            <div className="flex items-center justify-between">
              <span className="text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
                Validation
              </span>
              {valid ? (
                <CircleCheck className="size-3.5 text-yes" />
              ) : (
                <CircleAlert className="size-3.5 text-destructive" />
              )}
            </div>
            {valid ? (
              <p className="mt-1.5 text-[10px] leading-relaxed text-muted-foreground">
                Flow is valid. Every node has a prompt, the graph is acyclic and
                each branch is unique.
              </p>
            ) : (
              <ul className="mt-1.5 space-y-1">
                {errors.slice(0, 4).map((error) => (
                  <li
                    key={error}
                    className="text-[10px] leading-relaxed text-destructive/90"
                  >
                    • {error}
                  </li>
                ))}
                {errors.length > 4 && (
                  <li className="text-[10px] text-muted-foreground">
                    +{errors.length - 4} more in the inspector
                  </li>
                )}
              </ul>
            )}
          </div>

          <div>
            <div className="mb-2 flex items-center justify-between">
              <span className="text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
                Saved flows
              </span>
              <Button size="sm" variant="ghost" className="h-6 px-2" onClick={onSave}>
                <Save className="size-3" /> Save
              </Button>
            </div>
            <div className="space-y-1.5">
              {savedWorkflows.length === 0 && (
                <p className="rounded-lg border border-dashed border-border p-3 text-[10px] leading-relaxed text-muted-foreground">
                  Save the current canvas as a reusable snapshot. Stored in your
                  browser.
                </p>
              )}
              {savedWorkflows.map((item) => (
                <div
                  key={item.id}
                  className="group flex items-center gap-1 rounded-lg border border-border/70 bg-background/40 px-2 py-1.5"
                >
                  <button
                    type="button"
                    className="min-w-0 flex-1 text-left"
                    onClick={() => onLoadSaved(item)}
                    title={`Load ${item.name}`}
                  >
                    <span className="block truncate text-[11px] font-medium">
                      {item.name}
                    </span>
                    <span className="block text-[9px] text-muted-foreground">
                      {formatDate(item.updatedAt)} · {item.workflow.nodes.length} nodes
                    </span>
                  </button>
                  <button
                    type="button"
                    onClick={() => onDeleteSaved(item.id)}
                    aria-label={`Delete saved flow ${item.name}`}
                    className="rounded p-1 text-muted-foreground/50 opacity-0 transition hover:bg-destructive/15 hover:text-destructive group-hover:opacity-100"
                  >
                    <Trash2 className="size-3" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-xl border border-border bg-background/40 p-3">
            <p className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
              <GitBranch className="size-3" /> Legend
            </p>
            <div className="mt-2 grid grid-cols-2 gap-1.5 text-[9px] text-muted-foreground">
              <span className="flex items-center gap-1.5">
                <i className="size-2 rounded-full bg-yes" /> YES edge
              </span>
              <span className="flex items-center gap-1.5">
                <i className="size-2 rounded-full bg-no" /> NO edge
              </span>
              <span className="flex items-center gap-1.5">
                <i className="size-2 rounded-full bg-primary" /> running
              </span>
              <span className="flex items-center gap-1.5">
                <i className="size-2 rounded-full bg-destructive" /> error
              </span>
            </div>
          </div>
        </div>
      </ScrollArea>
    </aside>
  );
}

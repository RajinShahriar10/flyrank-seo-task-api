"use client";

import {
  ArrowRight,
  CircleAlert,
  CircleCheck,
  Copy,
  GitBranch,
  MousePointerClick,
  Play,
  Plus,
  Sparkles,
  Trash2,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import type {
  BranchEdge,
  DecisionNode,
  DecisionNodeData,
  WorkflowGraph,
} from "@/lib/types";
import { edgeBranch } from "@/lib/workflow";

type BuildPanelProps = {
  node?: DecisionNode;
  edge?: BranchEdge;
  nodes: DecisionNode[];
  edges: BranchEdge[];
  startNodeId: string;
  errors: string[];
  valid: boolean;
  starting: boolean;
  onUpdateNode: (id: string, patch: Partial<DecisionNodeData>) => void;
  onSetStart: (id: string) => void;
  onDeleteNode: (id: string) => void;
  onDuplicateNode: (id: string) => void;
  onDeleteEdge: (id: string) => void;
  onAddNode: () => void;
  onRun: () => void;
};

function BranchRow({
  branch,
  target,
  onDelete,
}: {
  branch: "yes" | "no";
  target?: BranchEdge;
  onDelete: (id: string) => void;
}) {
  const isYes = branch === "yes";
  return (
    <div className="flex items-center justify-between gap-2 rounded-lg border border-border/70 bg-background/40 px-2.5 py-2">
      <span
        className={`rounded px-1.5 py-0.5 text-[9px] font-bold tracking-[0.12em] ${
          isYes ? "bg-yes/15 text-yes" : "bg-no/15 text-no"
        }`}
      >
        {branch.toUpperCase()}
      </span>
      <span className="min-w-0 flex-1 truncate text-[11px] text-muted-foreground">
        {target ? target.target : "not connected → ends flow"}
      </span>
      {target && (
        <button
          type="button"
          onClick={() => onDelete(target.id)}
          className="rounded p-1 text-muted-foreground/60 transition hover:bg-destructive/15 hover:text-destructive"
          aria-label={`Remove ${branch} edge`}
        >
          <Trash2 className="size-3" />
        </button>
      )}
    </div>
  );
}

export function BuildPanel({
  node,
  edge,
  nodes,
  edges,
  startNodeId,
  errors,
  valid,
  starting,
  onUpdateNode,
  onSetStart,
  onDeleteNode,
  onDuplicateNode,
  onDeleteEdge,
  onAddNode,
  onRun,
}: BuildPanelProps) {
  const outgoing = node
    ? edges.filter((item) => item.source === node.id)
    : [];
  const yesEdge = outgoing.find((item) => edgeBranch(item) === "yes");
  const noEdge = outgoing.find((item) => edgeBranch(item) === "no");

  return (
    <div className="flex flex-col gap-4 p-4">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted-foreground">
            Build
          </p>
          <h2 className="text-sm font-semibold">Node inspector</h2>
        </div>
        <Badge variant={node ? "default" : "outline"}>
          {node ? "editing" : "no selection"}
        </Badge>
      </div>

      {node ? (
        <div className="space-y-4">
          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label className="text-[11px] font-semibold text-foreground">
                Label
              </label>
              {node.id === startNodeId && (
                <Badge variant="amber">
                  <Play className="size-2.5" /> start
                </Badge>
              )}
            </div>
            <Input
              value={node.data.label}
              onChange={(event) =>
                onUpdateNode(node.id, { label: event.target.value })
              }
              placeholder="Intent router"
            />
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label className="text-[11px] font-semibold text-foreground">
                YES / NO prompt
              </label>
              <span className="text-[10px] text-muted-foreground">
                {node.data.prompt.trim().length} chars
              </span>
            </div>
            <Textarea
              value={node.data.prompt}
              onChange={(event) =>
                onUpdateNode(node.id, { prompt: event.target.value })
              }
              rows={6}
              placeholder="Is this customer asking for urgent help?"
              className="resize-none"
            />
            <p className="flex items-start gap-1.5 text-[10px] leading-relaxed text-muted-foreground">
              <Sparkles className="mt-0.5 size-3 shrink-0 text-primary/70" />
              The model receives this question and must answer only YES or NO.
              Phrase it as a single, unambiguous question.
            </p>
          </div>

          <div className="space-y-1.5">
            <p className="text-[11px] font-semibold text-foreground">
              Branch routing
            </p>
            <BranchRow
              branch="yes"
              target={yesEdge}
              onDelete={onDeleteEdge}
            />
            <BranchRow branch="no" target={noEdge} onDelete={onDeleteEdge} />
            <p className="flex items-center gap-1 text-[10px] text-muted-foreground">
              <MousePointerClick className="size-3" />
              Drag from the green or red handle to route a branch.
            </p>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => onSetStart(node.id)}
              disabled={node.id === startNodeId}
            >
              <Play /> Set start
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => onDuplicateNode(node.id)}
            >
              <Copy /> Duplicate
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => onDeleteNode(node.id)}
              className="col-span-2 text-destructive hover:bg-destructive/10 hover:text-destructive"
            >
              <Trash2 /> Delete node
            </Button>
          </div>
          <p className="truncate font-mono text-[9px] text-muted-foreground/50">
            id: {node.id}
          </p>
        </div>
      ) : edge ? (
        <div className="space-y-4">
          <div className="rounded-xl border border-border bg-background/40 p-3">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-semibold">Selected edge</span>
              <Badge variant={edgeBranch(edge) === "yes" ? "yes" : "no"}>
                {edgeBranch(edge).toUpperCase()}
              </Badge>
            </div>
            <div className="mt-3 flex items-center gap-2 text-[11px] text-muted-foreground">
              <span className="truncate">
                {nodes.find((item) => item.id === edge.source)?.data.label ??
                  edge.source}
              </span>
              <ArrowRight className="size-3 shrink-0 text-primary" />
              <span className="truncate">
                {nodes.find((item) => item.id === edge.target)?.data.label ??
                  edge.target}
              </span>
            </div>
          </div>
          <Button
            variant="destructive"
            size="sm"
            onClick={() => onDeleteEdge(edge.id)}
          >
            <Trash2 /> Delete connection
          </Button>
        </div>
      ) : (
        <div className="rounded-xl border border-dashed border-border bg-background/30 p-5 text-center">
          <GitBranch className="mx-auto size-7 text-muted-foreground/50" />
          <p className="mt-2 text-xs font-medium">Nothing selected</p>
          <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">
            Click a decision card to edit its prompt, or add another node to grow
            the tree.
          </p>
          <Button variant="secondary" size="sm" className="mt-3" onClick={onAddNode}>
            <Plus /> Add decision
          </Button>
        </div>
      )}

      <div className="rounded-xl border border-border bg-background/40 p-3">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-semibold">Flow validation</span>
          {valid ? (
            <Badge variant="yes">
              <CircleCheck className="size-2.5" /> ready
            </Badge>
          ) : (
            <Badge variant="destructive">
              <CircleAlert className="size-2.5" /> {errors.length} issue
              {errors.length === 1 ? "" : "s"}
            </Badge>
          )}
        </div>
        {valid ? (
          <p className="mt-2 text-[11px] leading-relaxed text-muted-foreground">
            Acyclic, one start node, every branch unique. Start a run and watch
            the canvas light up.
          </p>
        ) : (
          <ul className="mt-2 space-y-1">
            {errors.slice(0, 5).map((error) => (
              <li
                key={error}
                className="flex items-start gap-1.5 text-[10px] leading-relaxed text-destructive/90"
              >
                <CircleAlert className="mt-0.5 size-2.5 shrink-0" />
                {error}
              </li>
            ))}
          </ul>
        )}
        <Button
          className="mt-3 w-full"
          size="sm"
          onClick={onRun}
          disabled={!valid || starting}
        >
          <Play /> {starting ? "Starting…" : "Run this flow"}
        </Button>
      </div>
    </div>
  );
}

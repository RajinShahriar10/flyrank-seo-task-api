"use client";

import { Handle, Position, type NodeProps } from "@xyflow/react";
import {
  AlertTriangle,
  Check,
  GitBranch,
  Loader2,
  Play,
  X,
} from "lucide-react";

import { cn } from "@/lib/utils";
import type { DecisionNode } from "@/lib/types";

const stateStyles: Record<string, string> = {
  idle: "border-border bg-card/95",
  active: "border-primary/80 bg-card active-node shadow-[0_0_30px_rgba(45,212,191,0.3)]",
  yes: "border-yes/60 bg-[linear-gradient(160deg,rgba(52,211,153,0.12),rgba(12,26,45,0.96))]",
  no: "border-no/60 bg-[linear-gradient(160deg,rgba(251,113,133,0.12),rgba(12,26,45,0.96))]",
  error: "border-destructive/70 bg-[linear-gradient(160deg,rgba(248,113,113,0.16),rgba(12,26,45,0.96))]",
};

function StateIcon({ state }: { state: string }) {
  if (state === "active")
    return <Loader2 className="size-3.5 animate-spin text-primary" />;
  if (state === "yes") return <Check className="size-3.5 text-yes" />;
  if (state === "no") return <X className="size-3.5 text-no" />;
  if (state === "error")
    return <AlertTriangle className="size-3.5 text-destructive" />;
  return <GitBranch className="size-3.5 text-muted-foreground/60" />;
}

export function DecisionNodeCard({ data, selected }: NodeProps<DecisionNode>) {
  const state = data.execution ?? "idle";

  return (
    <div
      className={cn(
        "decision-card relative w-[252px] rounded-xl border text-left shadow-[0_18px_40px_rgba(0,0,0,0.3)] backdrop-blur transition-all",
        stateStyles[state] ?? stateStyles.idle,
        selected && "ring-1 ring-primary/40",
      )}
    >
      <Handle
        type="target"
        position={Position.Left}
        id="in"
        className="target"
        aria-label="Decision input"
      />

      <div className="flex items-start justify-between gap-2 px-3.5 pt-3">
        <div className="flex flex-wrap items-center gap-1.5">
          {data.isStart ? (
            <span className="inline-flex items-center gap-1 rounded-full border border-primary/40 bg-primary/15 px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-[0.14em] text-primary">
              <Play className="size-2.5" /> Start
            </span>
          ) : (
            <span className="rounded-full border border-border bg-secondary/80 px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
              Decision
            </span>
          )}
          {state !== "idle" && state !== "active" && (
            <span
              className={cn(
                "rounded-full px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-[0.12em]",
                state === "yes" && "bg-yes/15 text-yes",
                state === "no" && "bg-no/15 text-no",
                state === "error" && "bg-destructive/15 text-destructive",
              )}
            >
              {state === "yes" ? "YES" : state === "no" ? "NO" : "Error"}
            </span>
          )}
        </div>
        <StateIcon state={state} />
      </div>

      <div className="px-3.5 pb-3 pt-2">
        <p className="truncate text-[13px] font-semibold leading-tight text-foreground">
          {data.label || "Untitled decision"}
        </p>
        <p className="mt-1.5 line-clamp-3 min-h-[48px] text-[11px] leading-relaxed text-muted-foreground">
          {data.prompt || "Add a yes/no prompt in the inspector →"}
        </p>
      </div>

      <div className="flex items-center justify-between border-t border-border/70 px-3.5 py-1.5">
        <span className="text-[9px] uppercase tracking-[0.12em] text-muted-foreground/60">
          Branch
        </span>
        <div className="flex items-center gap-1.5">
          <span className="rounded bg-yes/10 px-1.5 py-0.5 text-[9px] font-bold tracking-[0.1em] text-yes">
            YES
          </span>
          <span className="rounded bg-no/10 px-1.5 py-0.5 text-[9px] font-bold tracking-[0.1em] text-no">
            NO
          </span>
        </div>
      </div>

      <Handle
        type="source"
        position={Position.Right}
        id="yes"
        className="yes"
        style={{ top: "52%" }}
        aria-label="YES branch"
      />
      <Handle
        type="source"
        position={Position.Right}
        id="no"
        className="no"
        style={{ top: "76%" }}
        aria-label="NO branch"
      />
    </div>
  );
}

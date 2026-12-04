"use client";

import {
  Clock,
  History,
  RefreshCw,
  RotateCcw,
  Trash2,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn, formatDate } from "@/lib/utils";
import type { RunStatus, RunSummary } from "@/lib/types";

type HistoryPanelProps = {
  runs: RunSummary[];
  currentRunId?: string | null;
  onOpen: (id: string) => void;
  onDelete: (id: string) => void;
  onRefresh: () => void;
  onUseInput: (input: string) => void;
};

const statusVariant: Record<
  RunStatus,
  "default" | "amber" | "yes" | "destructive"
> = {
  queued: "amber",
  running: "default",
  completed: "yes",
  failed: "destructive",
};

export function HistoryPanel({
  runs,
  currentRunId,
  onOpen,
  onDelete,
  onRefresh,
  onUseInput,
}: HistoryPanelProps) {
  return (
    <div className="flex flex-col gap-4 p-4">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted-foreground">
            Archive
          </p>
          <h2 className="text-sm font-semibold">Run history</h2>
        </div>
        <Button size="sm" variant="outline" onClick={onRefresh}>
          <RefreshCw /> Refresh
        </Button>
      </div>

      {runs.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border bg-background/30 p-6 text-center">
          <History className="mx-auto size-7 text-muted-foreground/50" />
          <p className="mt-2 text-xs font-medium">No runs yet</p>
          <p className="mt-1 text-[10px] leading-relaxed text-muted-foreground">
            Every execution is stored under <code>.data/runs.json</code> and
            listed here with its full decision trace.
          </p>
        </div>
      ) : (
        <div className="space-y-2">
          {runs.map((run) => (
            <div
              key={run.id}
              className={cn(
                "rounded-xl border border-border bg-background/40 p-3 transition",
                currentRunId === run.id && "border-primary/40 bg-primary/5",
              )}
            >
              <button
                type="button"
                onClick={() => onOpen(run.id)}
                className="w-full text-left"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate text-[11px] font-semibold">
                    {run.workflowName}
                  </span>
                  <Badge variant={statusVariant[run.status]}>
                    {run.status}
                  </Badge>
                </div>
                <p className="mt-1.5 line-clamp-2 text-[10px] leading-relaxed text-muted-foreground">
                  “{run.input}”
                </p>
                <div className="mt-2 flex flex-wrap items-center gap-2 text-[9px] text-muted-foreground">
                  <span className="flex items-center gap-1">
                    <Clock className="size-2.5" />
                    {formatDate(run.startedAt)}
                  </span>
                  <span>{run.steps} steps</span>
                  {run.finalNode && (
                    <span className="truncate">→ {run.finalNode}</span>
                  )}
                </div>
              </button>
              <div className="mt-2 flex justify-end gap-1">
                <Button
                  size="sm"
                  variant="ghost"
                  className="h-6 px-2 text-[9px]"
                  onClick={() => onUseInput(run.input)}
                >
                  <RotateCcw className="size-3" /> Reuse input
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  className="h-6 px-2 text-[9px] text-muted-foreground hover:bg-destructive/10 hover:text-destructive"
                  onClick={() => onDelete(run.id)}
                >
                  <Trash2 className="size-3" /> Delete
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

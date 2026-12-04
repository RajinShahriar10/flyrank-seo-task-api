"use client";

import { useEffect, useRef } from "react";
import {
  ArrowRight,
  Bot,
  CircleAlert,
  Clock,
  Loader2,
  Play,
  Sparkles,
  Terminal,
  Workflow,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { cn, formatDate, formatDuration } from "@/lib/utils";
import type {
  DecisionEngine,
  RunLog,
  RunRecord,
  RunStatus,
} from "@/lib/types";

export type RuntimeInfo = {
  engine: DecisionEngine;
  model: string;
  inngestDev: boolean;
};

type RunPanelProps = {
  input: string;
  onInputChange: (value: string) => void;
  onRun: () => void;
  starting: boolean;
  run: RunRecord | null;
  runtime: RuntimeInfo | null;
  valid: boolean;
  errors: string[];
  onSelectNode: (id: string) => void;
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

const logColor: Record<RunLog["level"], string> = {
  info: "text-muted-foreground",
  decision: "text-primary",
  success: "text-yes",
  error: "text-destructive",
};

const presets = [
  {
    label: "Urgent support",
    value:
      "Hi — I'm locked out of my account and we launch tomorrow morning. Login keeps failing. Can someone help?",
  },
  {
    label: "Sales demo",
    value:
      "We're evaluating your product for our 40-person team and want pricing plus a live demo this week.",
  },
  {
    label: "Just browsing",
    value:
      "I'm just reading the documentation for now, maybe later I'll look at plans. No rush.",
  },
];

function durationOf(run: RunRecord) {
  const start = new Date(run.startedAt).getTime();
  const end = run.finishedAt ? new Date(run.finishedAt).getTime() : Date.now();
  if (Number.isNaN(start) || Number.isNaN(end)) return null;
  return Math.max(0, end - start);
}

export function RunPanel({
  input,
  onInputChange,
  onRun,
  starting,
  run,
  runtime,
  valid,
  errors,
  onSelectNode,
}: RunPanelProps) {
  const logRef = useRef<HTMLDivElement>(null);
  const logCount = run?.logs.length ?? 0;

  useEffect(() => {
    if (logRef.current) {
      logRef.current.scrollTop = logRef.current.scrollHeight;
    }
  }, [logCount]);

  const running = run?.status === "queued" || run?.status === "running";

  return (
    <div className="flex flex-col gap-4 p-4">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted-foreground">
            Execute
          </p>
          <h2 className="text-sm font-semibold">Run the decision flow</h2>
        </div>
        {runtime && (
          <Badge variant="outline" className="normal-case tracking-normal">
            <Bot className="size-2.5" />
            {runtime.engine} · {runtime.model}
          </Badge>
        )}
      </div>

      <div className="space-y-1.5">
        <label className="text-[11px] font-semibold">Workflow input</label>
        <Textarea
          value={input}
          onChange={(event) => onInputChange(event.target.value)}
          rows={4}
          placeholder="Paste the customer message or any text the flow should reason about…"
          className="resize-none"
        />
        <div className="flex flex-wrap gap-1.5">
          {presets.map((preset) => (
            <button
              key={preset.label}
              type="button"
              onClick={() => onInputChange(preset.value)}
              className="rounded-full border border-border bg-background/50 px-2 py-0.5 text-[9px] text-muted-foreground transition hover:border-primary/40 hover:text-primary"
            >
              {preset.label}
            </button>
          ))}
        </div>
      </div>

      {!valid && (
        <div className="flex items-start gap-2 rounded-lg border border-destructive/30 bg-destructive/10 p-2.5 text-[10px] leading-relaxed text-destructive/90">
          <CircleAlert className="mt-0.5 size-3 shrink-0" />
          Fix {errors.length} validation issue{errors.length === 1 ? "" : "s"}{" "}
          before running.
        </div>
      )}

      <Button onClick={onRun} disabled={!valid || starting || running}>
        {starting || running ? (
          <>
            <Loader2 className="animate-spin" /> Run in progress…
          </>
        ) : (
          <>
            <Play /> Start run
          </>
        )}
      </Button>

      {run ? (
        <>
          <div className="rounded-xl border border-border bg-background/40 p-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                {running ? (
                  <Loader2 className="size-3.5 animate-spin text-primary" />
                ) : (
                  <Workflow className="size-3.5 text-primary" />
                )}
                <span className="text-[11px] font-semibold">
                  {run.workflowName}
                </span>
              </div>
              <Badge variant={statusVariant[run.status]}>{run.status}</Badge>
            </div>
            <div className="mt-2 grid grid-cols-2 gap-x-3 gap-y-1 text-[10px] text-muted-foreground">
              <span className="flex items-center gap-1">
                <Clock className="size-2.5" />
                {formatDate(run.startedAt)}
              </span>
              <span>{formatDuration(durationOf(run))}</span>
              <span>{run.trace.length} decision steps</span>
              <span className="truncate">
                {run.engine} · {run.model}
              </span>
            </div>
            <p className="mt-2 truncate font-mono text-[9px] text-muted-foreground/50">
              run {run.id}
            </p>
            {run.error && (
              <p className="mt-2 rounded-md border border-destructive/30 bg-destructive/10 p-2 text-[10px] leading-relaxed text-destructive">
                {run.error}
              </p>
            )}
          </div>

          <div>
            <div className="mb-2 flex items-center justify-between">
              <span className="text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
                Decision trace
              </span>
              <span className="text-[10px] text-muted-foreground">
                {run.trace.length} step{run.trace.length === 1 ? "" : "s"}
              </span>
            </div>
            <div className="space-y-2">
              {run.trace.length === 0 && (
                <div className="flex items-center gap-2 rounded-lg border border-dashed border-border p-3 text-[10px] text-muted-foreground">
                  <Sparkles className="size-3 text-primary" />
                  {running
                    ? "Waiting for the first Inngest step to finish…"
                    : "No decisions recorded."}
                </div>
              )}
              {run.trace.map((step) => (
                <button
                  key={`${step.index}-${step.nodeId}`}
                  type="button"
                  onClick={() => onSelectNode(step.nodeId)}
                  className="w-full rounded-xl border border-border bg-background/40 p-3 text-left transition hover:border-primary/40 hover:bg-accent/40"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="flex size-5 shrink-0 items-center justify-center rounded-full border border-border bg-secondary font-mono text-[9px] text-muted-foreground">
                        {step.index + 1}
                      </span>
                      <span className="text-[11px] font-semibold">
                        {step.nodeLabel}
                      </span>
                    </div>
                    <Badge variant={step.answer === "YES" ? "yes" : "no"}>
                      {step.answer}
                    </Badge>
                  </div>
                  <p className="mt-2 line-clamp-2 text-[10px] leading-relaxed text-muted-foreground">
                    {step.prompt}
                  </p>
                  <div className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-[9px] text-muted-foreground">
                    <span className="flex items-center gap-1">
                      <Clock className="size-2.5" />
                      {formatDuration(step.durationMs)}
                    </span>
                    <span className="rounded bg-secondary px-1 py-0.5">
                      {step.engine}/{step.model}
                    </span>
                    {step.nextNodeId ? (
                      <span className="flex items-center gap-1 text-muted-foreground/70">
                        <ArrowRight className="size-2.5" /> next
                      </span>
                    ) : (
                      <span className="text-muted-foreground/70">flow ends</span>
                    )}
                  </div>
                </button>
              ))}
            </div>
          </div>

          <div>
            <div className="mb-2 flex items-center justify-between">
              <span className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
                <Terminal className="size-3" /> Logs
              </span>
              <span className="text-[10px] text-muted-foreground">
                {run.logs.length} lines
              </span>
            </div>
            <div
              ref={logRef}
              className="scroll-thin max-h-64 overflow-y-auto rounded-xl border border-border bg-[#050c16] p-3 font-mono text-[9px] leading-relaxed"
            >
              {run.logs.map((log, index) => (
                <div key={`${log.at}-${index}`} className="flex gap-2">
                  <span className="shrink-0 text-muted-foreground/40">
                    {new Date(log.at).toLocaleTimeString("en", {
                      hour12: false,
                      hour: "2-digit",
                      minute: "2-digit",
                      second: "2-digit",
                    })}
                  </span>
                  <span className={cn("min-w-0 break-words", logColor[log.level])}>
                    {log.message}
                  </span>
                </div>
              ))}
              {run.logs.length === 0 && (
                <span className="text-muted-foreground/50">
                  No log lines yet.
                </span>
              )}
            </div>
          </div>
        </>
      ) : (
        <div className="rounded-xl border border-dashed border-border bg-background/30 p-4 text-[10px] leading-relaxed text-muted-foreground">
          Each node becomes one Inngest <code>step.run()</code>. The model only
          returns YES or NO, then the run follows the matching coloured edge.
          Start the Inngest dev server before running.
        </div>
      )}
    </div>
  );
}

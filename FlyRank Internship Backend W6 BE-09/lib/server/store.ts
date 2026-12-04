import fs from "node:fs";
import path from "node:path";

import type { RunRecord, RunSummary } from "@/lib/types";

const DATA_DIR = path.join(process.cwd(), ".data");
const RUNS_FILE = path.join(DATA_DIR, "runs.json");
const MAX_RUNS = 80;

function ensureDataDir() {
  if (!fs.existsSync(DATA_DIR)) {
    fs.mkdirSync(DATA_DIR, { recursive: true });
  }
}

function readRuns(): RunRecord[] {
  try {
    ensureDataDir();
    if (!fs.existsSync(RUNS_FILE)) return [];
    const parsed = JSON.parse(fs.readFileSync(RUNS_FILE, "utf8"));
    return Array.isArray(parsed) ? (parsed as RunRecord[]) : [];
  } catch {
    return [];
  }
}

function writeRuns(runs: RunRecord[]) {
  ensureDataDir();
  const temp = `${RUNS_FILE}.tmp`;
  fs.writeFileSync(temp, JSON.stringify(runs.slice(0, MAX_RUNS), null, 2), "utf8");
  fs.renameSync(temp, RUNS_FILE);
}

export function createRun(run: RunRecord) {
  const runs = readRuns();
  writeRuns([run, ...runs.filter((item) => item.id !== run.id)]);
  return run;
}

export function getRun(runId: string): RunRecord | null {
  return readRuns().find((run) => run.id === runId) ?? null;
}

export function updateRun(
  runId: string,
  update: Partial<RunRecord> | ((run: RunRecord) => RunRecord),
): RunRecord | null {
  const runs = readRuns();
  const index = runs.findIndex((run) => run.id === runId);
  if (index === -1) return null;
  const next =
    typeof update === "function" ? update(runs[index]) : { ...runs[index], ...update };
  runs[index] = next;
  writeRuns(runs);
  return next;
}

export function appendRunLog(
  runId: string,
  log: RunRecord["logs"][number],
): RunRecord | null {
  return updateRun(runId, (run) => ({ ...run, logs: [...run.logs, log] }));
}

export function listRuns(limit = 30): RunSummary[] {
  return readRuns()
    .slice()
    .sort((a, b) => (a.startedAt < b.startedAt ? 1 : -1))
    .slice(0, limit)
    .map((run) => ({
      id: run.id,
      workflowName: run.workflowName,
      status: run.status,
      startedAt: run.startedAt,
      finishedAt: run.finishedAt,
      steps: run.trace.length,
      finalNode: run.trace.at(-1)?.nodeLabel ?? null,
      input: run.input,
    }));
}

export function deleteRun(runId: string) {
  const runs = readRuns();
  const next = runs.filter((run) => run.id !== runId);
  writeRuns(next);
  return next.length !== runs.length;
}

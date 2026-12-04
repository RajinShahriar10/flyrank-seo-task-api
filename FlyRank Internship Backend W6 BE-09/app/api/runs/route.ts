import { NextResponse } from "next/server";

import { getModelConfig } from "@/lib/decision";
import { listRuns } from "@/lib/server/store";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  const url = new URL(request.url);
  const limitParam = Number(url.searchParams.get("limit") ?? "30");
  const limit = Number.isFinite(limitParam)
    ? Math.min(Math.max(Math.trunc(limitParam), 1), 80)
    : 30;
  const config = getModelConfig();

  return NextResponse.json({
    runs: listRuns(limit),
    engine: config.engine,
    model: config.model,
    inngestDev: process.env.INNGEST_DEV === "1",
  });
}

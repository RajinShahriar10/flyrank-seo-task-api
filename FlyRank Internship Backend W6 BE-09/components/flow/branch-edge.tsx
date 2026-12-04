"use client";

import {
  BaseEdge,
  EdgeLabelRenderer,
  getSmoothStepPath,
  type EdgeProps,
} from "@xyflow/react";

import type { BranchEdge } from "@/lib/types";

export function BranchEdgeView({
  id,
  sourceX,
  sourceY,
  targetX,
  targetY,
  sourcePosition,
  targetPosition,
  data,
  markerEnd,
  selected,
}: EdgeProps<BranchEdge>) {
  const branch = data?.branch ?? "yes";
  const active = Boolean(data?.active);
  const traversed = Boolean(data?.traversed);
  const color = branch === "yes" ? "#34d399" : "#fb7185";

  const [edgePath, labelX, labelY] = getSmoothStepPath({
    sourceX,
    sourceY,
    targetX,
    targetY,
    sourcePosition,
    targetPosition,
    borderRadius: 18,
    offset: 24,
  });

  return (
    <>
      <BaseEdge
        id={id}
        path={edgePath}
        markerEnd={markerEnd}
        style={{
          stroke: color,
          strokeWidth: active ? 2.8 : traversed ? 2.2 : 1.5,
          opacity: active ? 1 : traversed ? 0.95 : selected ? 0.9 : 0.55,
          filter: active
            ? `drop-shadow(0 0 6px ${color})`
            : traversed
              ? `drop-shadow(0 0 3px ${color}66)`
              : undefined,
        }}
      />
      <EdgeLabelRenderer>
        <div
          style={{
            transform: `translate(-50%, -50%) translate(${labelX}px, ${labelY}px)`,
          }}
          className={`pointer-events-none absolute rounded-full border px-1.5 py-0.5 text-[8px] font-bold tracking-[0.14em] ${
            branch === "yes"
              ? "border-yes/40 bg-[#07111f] text-yes"
              : "border-no/40 bg-[#07111f] text-no"
          } ${traversed ? "opacity-100" : "opacity-75"}`}
        >
          {branch.toUpperCase()}
        </div>
      </EdgeLabelRenderer>
    </>
  );
}

import OpenAI from "openai";

import type { DecisionEngine, TraceStep } from "@/lib/types";

export type DecisionRequest = {
  nodeLabel: string;
  prompt: string;
  input: string;
  context: TraceStep[];
};

export type DecisionResult = {
  answer: "YES" | "NO";
  engine: DecisionEngine;
  model: string;
  reason: string;
};

type ModelConfig = {
  apiKey: string;
  baseURL?: string;
  model: string;
  engine: DecisionEngine;
};

const FALLBACK_BASE_URL = "http://127.0.0.1:11434/v1";
const FALLBACK_MODEL = "qwen2.5:3b";

export function getModelConfig(): ModelConfig {
  const key = process.env.OPENAI_API_KEY?.trim();
  const baseURL = process.env.OPENAI_BASE_URL?.trim() || undefined;
  const model = process.env.OPENAI_MODEL?.trim() || FALLBACK_MODEL;

  const resolvedKey = key || "ollama";
  const resolvedBase = baseURL || (key ? undefined : FALLBACK_BASE_URL);

  let engine: DecisionEngine = "openai";
  const marker = `${resolvedBase ?? ""} ${model}`.toLowerCase();
  if (marker.includes("groq")) engine = "groq";
  else if (marker.includes("11434") || marker.includes("ollama")) engine = "ollama";
  if (resolvedKey === "ollama" && !baseURL) engine = "ollama";

  return { apiKey: resolvedKey, baseURL: resolvedBase, model, engine };
}

const SYSTEM_PROMPT = `You are a strict yes/no classifier inside a visual workflow.
You receive the workflow input and the decisions already taken.
Decide whether the node's question is true for the input. Use ordinary business common sense.

Rules:
- Reply with exactly one token: YES or NO.
- Never add punctuation, explanations, quotes, or markdown.
- If the question does not apply, answer NO.

Examples:
Input: "Our site is down and customers cannot pay. This is critical."
Question: "Is this urgent?" -> YES
Input: "I am just browsing your documentation for now."
Question: "Is the customer ready to buy today?" -> NO`;

function buildUserPrompt(request: DecisionRequest) {
  const context = request.context.length
    ? request.context
        .map(
          (step, index) =>
            `${index + 1}. ${step.nodeLabel}: ${step.prompt} -> ${step.answer}`,
        )
        .join("\n")
    : "No decisions taken yet.";

  return `Workflow input:
"""${request.input}"""

Previous decisions:
${context}

Current node: ${request.nodeLabel}
Question: ${request.prompt}

Answer with YES or NO only.`;
}

function parseAnswer(content: string): "YES" | "NO" | null {
  const cleaned = content.trim().replace(/^["'`*\s]+|["'`*\s.]+$/g, "");
  const match = cleaned.match(/\b(YES|NO)\b/i);
  if (!match) return null;
  // Reject answers like "YES and NO" instead of silently picking one.
  const tokens = cleaned.toUpperCase().match(/\b(YES|NO)\b/g) ?? [];
  if (new Set(tokens).size > 1) return null;
  return match[1].toUpperCase() as "YES" | "NO";
}

function heuristicAnswer(request: DecisionRequest): "YES" | "NO" {
  const text = `${request.prompt} ${request.input}`.toLowerCase();
  const positive = [
    "urgent",
    "error",
    "fail",
    "broken",
    "bug",
    "support",
    "help",
    "login",
    "locked",
    "refund",
    "cancel",
    "pricing",
    "demo",
    "ready",
    "buy",
    "today",
    "tomorrow",
    "asap",
    "important",
    "blocked",
  ];
  const negative = [
    "not",
    "later",
    "maybe",
    "browsing",
    "curious",
    "free",
    "documentation",
    "newsletter",
    "unsubscribe",
    "no thanks",
  ];

  let score = 0;
  for (const word of positive) if (text.includes(word)) score += 1;
  for (const word of negative) if (text.includes(word)) score -= 1;

  if (score === 0) {
    // Stable tie-breaker so repeated demo runs stay reproducible.
    const seed = `${request.nodeLabel}:${request.input}`;
    let hash = 0;
    for (let index = 0; index < seed.length; index += 1) {
      hash = (hash * 31 + seed.charCodeAt(index)) | 0;
    }
    return Math.abs(hash) % 2 === 0 ? "YES" : "NO";
  }

  return score > 0 ? "YES" : "NO";
}

export async function decide(request: DecisionRequest): Promise<DecisionResult> {
  const config = getModelConfig();
  const started = Date.now();

  try {
    const client = new OpenAI({
      apiKey: config.apiKey,
      baseURL: config.baseURL,
      timeout: 30_000,
      maxRetries: 1,
    });

    const completion = await client.chat.completions.create({
      model: config.model,
      temperature: 0,
      max_tokens: 8,
      messages: [
        { role: "system", content: SYSTEM_PROMPT },
        { role: "user", content: buildUserPrompt(request) },
      ],
    });

    const raw = completion.choices[0]?.message?.content ?? "";
    const answer = parseAnswer(raw);
    if (!answer) {
      throw new Error(`Model did not return YES or NO (received "${raw.slice(0, 60)}")`);
    }

    return {
      answer,
      engine: config.engine,
      model: config.model,
      reason: `LLM (${config.model}) answered ${answer} in ${Date.now() - started} ms.`,
    };
  } catch (error) {
    // Keep the demo runnable if the local model is offline. The trace records
    // that a heuristic answered instead of pretending the model succeeded.
    const message = error instanceof Error ? error.message : "Unknown model error";
    return {
      answer: heuristicAnswer(request),
      engine: "heuristic",
      model: "keyword-fallback",
      reason: `Model call failed, heuristic fallback used: ${message}`,
    };
  }
}

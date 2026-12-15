import type { StepEvent } from "./api";

function parts(timestamp: string): { wholeMilliseconds: number; fraction: string } {
  // Parse the timezone-normalized whole second separately: Date.parse discards
  // sub-millisecond digits, so the fractional digits must remain a string.
  const match = /^(.*T\d{2}:\d{2}:\d{2})(?:\.(\d+))?(Z|[+-]\d{2}:\d{2})$/i.exec(timestamp);
  if (!match) throw new Error("Invalid observation timestamp.");
  return { wholeMilliseconds: Date.parse(`${match[1]}${match[3]}`), fraction: match[2] ?? "" };
}

export function compareObservationTime(left: string, right: string): number {
  const a = parts(left);
  const b = parts(right);
  const whole = a.wholeMilliseconds - b.wholeMilliseconds;
  if (whole) return whole;
  const width = Math.max(a.fraction.length, b.fraction.length);
  const x = a.fraction.padEnd(width, "0");
  const y = b.fraction.padEnd(width, "0");
  return x < y ? -1 : x > y ? 1 : 0;
}

export function stageInstanceKey(event: StepEvent): string {
  return `${event.invocation_id}:${event.phase}:${event.stage_instance_id}:${event.stage}`;
}

export function compareStepEvents(a: StepEvent, b: StepEvent): number {
  const instant = compareObservationTime(a.created_at, b.created_at);
  if (instant) return instant;
  // A total-order tie-break keeps paired started events first at equal instants.
  // Group identity precedes state to avoid non-transitive pair-only comparisons.
  const group = stageInstanceKey(a).localeCompare(stageInstanceKey(b));
  if (group) return group;
  const phase = Number(a.state !== "started") - Number(b.state !== "started");
  return phase || a.event_id.localeCompare(b.event_id);
}

export function observationElapsedMilliseconds(start: string, end: string): number {
  const a = parts(start);
  const b = parts(end);
  const elapsed =
    b.wholeMilliseconds -
    a.wholeMilliseconds +
    (Number(`0.${b.fraction || "0"}`) - Number(`0.${a.fraction || "0"}`)) * 1000;
  // Display rounding only; ordering above preserves every fractional digit.
  return Number(elapsed.toFixed(6));
}

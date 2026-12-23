/**
 * Scorecard fixtures (ADR-118): grades whose arithmetic holds, covering every verdict.
 *
 * Start/Sit is ahead and starts at week 4, rest of season is ahead through the week before the
 * last, and the draft board is behind ADP but too close to call. In Standard, tight ends have no
 * draft grade and the draft board is behind outright, so both of those states are reachable too.
 */

import type { ScorecardModel, ScorecardRecord, ScorecardWeek, ScoringPreset } from "../../src/data/contracts";

const YARDSTICKS = { draft: "adp", ros: "season_points", start_sit: "season_average" } as const;
const POOLS = { ALL: 156, QB: 24, RB: 48, WR: 60, TE: 24 } as const;

const round = (value: number, digits = 4): number => Number(value.toFixed(digits));

/** Rates by model: ours, then the simple rule's. */
const RATES: Readonly<Record<ScorecardModel, readonly [number, number]>> = {
  draft: [0.65, 0.68],
  ros: [0.71, 0.67],
  start_sit: [0.68, 0.65],
};

export function scorecardRecord(
  model: ScorecardModel,
  position: ScorecardRecord["position"],
  scoring: ScoringPreset = "PPR",
  throughWeek = 8,
): ScorecardRecord {
  const [ours, rule] = scoring === "STD" && model === "draft" ? [0.55, 0.68] : RATES[model];
  const first = model === "start_sit" ? 4 : 1;
  const last = model === "ros" ? throughWeek - 1 : throughWeek;
  const calls = position === "ALL" ? 1000 : 200;
  const weeks: ScorecardWeek[] = [];
  for (let week = first; week <= last; week += 1) {
    const swing = ((week % 3) - 1) * 0.02;
    // The last week is the headline itself, so the draft's one grade is its last week's.
    const mine = week === last ? ours : ours + swing;
    const theirs = week === last ? rule : rule - swing;
    weeks.push({
      week,
      calls,
      right_calls: round(calls * mine, 1),
      yardstick_right_calls: round(calls * theirs, 1),
      right_rate: round(mine),
      yardstick_rate: round(theirs),
    });
  }
  const total = model === "draft" ? weeks.slice(-1) : weeks;
  const sum = (of: (week: ScorecardWeek) => number): number => round(total.reduce((value, week) => value + of(week), 0), 1);
  const graded = sum((week) => week.calls);
  const right = sum((week) => week.right_calls);
  const ruleRight = sum((week) => week.yardstick_right_calls);
  const gap = round((right - ruleRight) / graded);
  // The draft's one ranking is the least certain of the three.
  const half = model === "draft" && scoring !== "STD" ? 0.045 : 0.02;
  const low = round(gap - half);
  const high = round(gap + half);
  return {
    schema_version: "1.0",
    build_id: `2026w${String(throughWeek).padStart(2, "0")}-scorecard-fixture`,
    season: 2026,
    through_week: throughWeek,
    scoring_preset: scoring,
    model,
    position,
    rule_version: "right_calls_v1",
    model_version: `${model}-fixture`,
    yardstick: YARDSTICKS[model],
    pool_size: POOLS[position as keyof typeof POOLS],
    calls: graded,
    right_calls: right,
    yardstick_right_calls: ruleRight,
    right_rate: round(right / graded),
    yardstick_rate: round(ruleRight / graded),
    gap,
    gap_low: low,
    gap_high: high,
    verdict: low > 0 ? "ahead" : high < 0 ? "behind" : "too_close",
    weeks,
  };
}

export function scorecardRecords(throughWeek = 8): readonly ScorecardRecord[] {
  return (["STD", "HALF", "PPR"] as const).flatMap((scoring) =>
    (["draft", "ros", "start_sit"] as const).flatMap((model) =>
      (["ALL", "QB", "RB", "WR", "TE"] as const)
        .filter((position) => !(scoring === "STD" && model === "draft" && position === "TE"))
        .map((position) => scorecardRecord(model, position, scoring, throughWeek)),
    ),
  );
}

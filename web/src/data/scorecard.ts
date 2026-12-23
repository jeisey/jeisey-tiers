/**
 * The Scorecard (ADR-118): how often each model's ranking turned out right.
 *
 * Every number is the artifact's. This module validates the rows, names the models and their
 * simple rules in plain words, and works out where a chart's axis starts and stops. It grades
 * nothing: the pairs, the rates, the interval and the verdict are all decided at build time.
 *
 * Imported only by the lazy Scorecard chunk, so the entry bundle never pays for it.
 */

import type {
  Position,
  ScorecardModel,
  ScorecardRecord,
  ScorecardVerdict,
  ScorecardWeek,
  ScorecardYardstick,
} from "./contracts";
import type { PositionFilter } from "./state";

export const SCORECARD_MODELS: readonly ScorecardModel[] = ["draft", "ros", "start_sit"];
/** Where a grade can be: the board positions, and all of them together. */
export type GradedPosition = Exclude<Position, "K" | "DST"> | "ALL";
export const SCORECARD_POSITIONS: readonly GradedPosition[] = ["ALL", "QB", "RB", "WR", "TE"];

export interface ModelWords {
  /** As the row is headed. */
  readonly name: string;
  /** As it reads inside a sentence. */
  readonly inline: string;
  /** What the ranking is checked against. */
  readonly against: string;
  /** What each point of the week-by-week chart is. */
  readonly weekly: string;
}

export const MODEL_WORDS: Readonly<Record<ScorecardModel, ModelWords>> = {
  draft: {
    name: "Draft board",
    inline: "the draft board",
    against: "Graded on season points so far",
    weekly: "The preseason board against the season to date, after each week",
  },
  ros: {
    name: "Rest of season",
    inline: "rest of season",
    against: "Graded on points scored after each board",
    weekly: "The board made after each week, against everything since",
  },
  start_sit: {
    name: "Start/Sit",
    inline: "Start/Sit",
    against: "Graded on each week's points",
    weekly: "Each week's projections against that week's points",
  },
};

/** The simple rule, as something a manager does and as a short label, both mid-sentence. */
export const YARDSTICK_WORDS: Readonly<Record<ScorecardYardstick, { readonly rule: string; readonly short: string }>> = {
  adp: { rule: "drafting by ADP", short: "ADP" },
  season_points: { rule: "ranking by points so far", short: "points so far" },
  season_average: { rule: "starting the higher season average", short: "season average" },
};

const YARDSTICK_OF: Readonly<Record<ScorecardModel, ScorecardYardstick>> = {
  draft: "adp",
  ros: "season_points",
  start_sit: "season_average",
};

const VERDICTS: readonly ScorecardVerdict[] = ["ahead", "behind", "too_close"];

// ------------------------------------------------------------------------------- parsing

type Raw = Record<string, unknown>;

const isText = (value: unknown): value is string => typeof value === "string" && value !== "";
const isNumber = (value: unknown): value is number => typeof value === "number" && Number.isFinite(value);
const isShare = (value: unknown): value is number => isNumber(value) && value >= 0 && value <= 1;
const isWeek = (value: unknown): value is number => Number.isInteger(value) && (value as number) >= 1;

function isGradedWeek(value: unknown): value is ScorecardWeek {
  if (typeof value !== "object" || value === null) return false;
  const raw = value as Raw;
  return isWeek(raw.week) && isWeek(raw.calls) && isShare(raw.right_rate) && isShare(raw.yardstick_rate);
}

function isRecord(raw: Raw): boolean {
  const model = raw.model as ScorecardModel;
  return (
    SCORECARD_MODELS.includes(model) &&
    SCORECARD_POSITIONS.includes(raw.position as GradedPosition) &&
    raw.yardstick === YARDSTICK_OF[model] &&
    VERDICTS.includes(raw.verdict as ScorecardVerdict) &&
    isText(raw.model_version) &&
    isWeek(raw.season) &&
    isWeek(raw.through_week) &&
    isWeek(raw.calls) &&
    isShare(raw.right_rate) &&
    isShare(raw.yardstick_rate) &&
    isNumber(raw.gap) &&
    isNumber(raw.gap_low) &&
    isNumber(raw.gap_high) &&
    Array.isArray(raw.weeks) &&
    raw.weeks.length > 0 &&
    raw.weeks.every(isGradedWeek)
  );
}

export type ScorecardState =
  | { readonly kind: "published"; readonly records: readonly ScorecardRecord[]; readonly throughWeek: number }
  | { readonly kind: "absent" | "incompatible"; readonly title: string; readonly reason: string };

/** One bad row refuses the whole card: a scorecard missing its worst model would mislead. */
export function readScorecard(source: {
  readonly published: boolean;
  readonly compatible: boolean;
  readonly rows: readonly Raw[];
}): ScorecardState {
  if (!source.published || (source.compatible && source.rows.length === 0)) {
    return {
      kind: "absent",
      title: "No grades yet.",
      reason: "Grades start once a week's games are finished and scored, and update with each daily build.",
    };
  }
  if (!source.compatible || !source.rows.every(isRecord)) {
    return {
      kind: "incompatible",
      title: "The Scorecard could not be read.",
      reason: "This page and the published grades are from different versions of the site. Reloading usually fixes it.",
    };
  }
  const records = source.rows as unknown as readonly ScorecardRecord[];
  return { kind: "published", records, throughWeek: Math.max(...records.map((record) => record.through_week)) };
}

// ----------------------------------------------------------------------------- selecting

export function positionOf(filter: PositionFilter): GradedPosition {
  return filter === "all" ? "ALL" : (filter.toUpperCase() as GradedPosition);
}

/** The three models at one position, in board order; null where a model has no grade there. */
export function gradesAt(
  records: readonly ScorecardRecord[],
  position: GradedPosition,
): readonly { readonly model: ScorecardModel; readonly record: ScorecardRecord | null }[] {
  return SCORECARD_MODELS.map((model) => ({
    model,
    record: records.find((record) => record.model === model && record.position === position) ?? null,
  }));
}

// --------------------------------------------------------------------------------- words

/** `67.6%`: right calls in a hundred, to one decimal. */
export function formatRate(rate: number): string {
  return `${(rate * 100).toFixed(1)}%`;
}

/**
 * `+2.7` / `−2.4`: right calls per 100, with a true minus sign. A gap too small for one decimal
 * gets two, so the end of a range that just clears zero never prints as zero beside "Ahead".
 */
export function formatGap(gap: number): string {
  if (gap === 0) return "0.0";
  const size = perHundred(gap);
  return `${gap > 0 ? "+" : "−"}${size === 0 ? Math.abs(gap * 100).toFixed(2) : size.toFixed(1)}`;
}

/** The size of a gap in right calls per 100, to one decimal. */
function perHundred(gap: number): number {
  return Math.round(Math.abs(gap) * 1000) / 10;
}

export const VERDICT_LABELS: Readonly<Record<ScorecardVerdict, string>> = {
  ahead: "Ahead",
  behind: "Behind",
  too_close: "Too close to call",
};

/** `2.7 more right calls per 100`. */
export function gapWords(gap: number): string {
  const size = perHundred(gap);
  if (size === 0) return "The same number of right calls";
  return `${size.toFixed(1)} ${gap > 0 ? "more" : "fewer"} right calls per 100`;
}

function listed(items: readonly string[]): string {
  return items.length < 2 ? (items[0] ?? "") : `${items.slice(0, -1).join(", ")} and ${items[items.length - 1] ?? ""}`;
}

export function sentence(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** One or two sentences saying which models beat their simple rule, from the verdicts alone. */
export function summaryLine(records: readonly ScorecardRecord[]): string {
  const named = (kind: (record: ScorecardRecord) => boolean): readonly string[] =>
    SCORECARD_MODELS.flatMap((model) => {
      const record = records.find((candidate) => candidate.model === model);
      return record !== undefined && kind(record) ? [MODEL_WORDS[model].inline] : [];
    });
  const close = (record: ScorecardRecord): boolean => record.verdict === "too_close";
  const groups: readonly (readonly [readonly string[], string, string])[] = [
    [named((record) => record.verdict === "ahead"), "ahead of", "."],
    [named((record) => record.verdict === "behind"), "behind", "."],
    [named((record) => close(record) && record.gap > 0), "slightly ahead of", ", too close to call."],
    [named((record) => close(record) && record.gap < 0), "slightly behind", ", too close to call."],
    [named((record) => close(record) && record.gap === 0), "level with", "."],
  ];
  return groups
    .filter(([names]) => names.length > 0)
    .map(([names, where, end], index) =>
      // The simple rule is named once; after that it is "it".
      sentence(`${listed(names)} ${names.length === 1 ? "is" : "are"} ${where} ${index === 0 ? "the simple rule" : "it"}${end}`),
    )
    .join(" ");
}

// ------------------------------------------------------------------------------ geometry

export interface RateScale {
  readonly low: number;
  readonly high: number;
  readonly ticks: readonly number[];
}

/**
 * A shared axis for a set of rates. It always holds the 50% coin flip, starts there unless
 * something did worse, and is padded so no mark sits on its edge.
 */
export function rateScale(rates: readonly number[], step = 0.05): RateScale {
  const pad = step / 5;
  const down = (value: number): number => Math.floor(value / step + 1e-9) * step;
  const up = (value: number): number => Math.ceil(value / step - 1e-9) * step;
  const least = Math.min(0.5, ...rates);
  const low = least < 0.5 ? Math.max(0, down(least - pad)) : 0.5;
  const high = Math.min(1, up(Math.max(0.5 + 2 * step, ...rates.map((rate) => rate + pad))));
  const ticks: number[] = [];
  for (let index = 0; low + index * step <= high + 1e-9; index += 1) {
    ticks.push(Math.round((low + index * step) * 1000) / 1000);
  }
  return { low, high, ticks };
}

/** Where a rate sits on a scale, 0 to 1. */
export function along(scale: RateScale, rate: number): number {
  return (rate - scale.low) / (scale.high - scale.low);
}

/**
 * Deterministic artifact fixtures for the frontend tests.
 *
 * Separate from `web/public/data/`, which is the real generated build and changes every time
 * it is regenerated. These are fixed, tiny, and constructed to carry the cases the UI has to
 * get right rather than a sample of a real board:
 *
 * | player          | case                                                        |
 * |-----------------|-------------------------------------------------------------|
 * | Bijan Robinson  | top of board, priced, bargain, no injury designation          |
 * | Amon-Ra Bright  | priced bargain, `Questionable` with a body part and a note    |
 * | Joe Burrow      | priced premium, quarterback compression                       |
 * | Zach Ertz       | on the tier board, **no market price** at all                 |
 * | Deebo Gray      | priced, **no player-status record at all**                    |
 * | Kyle Pitts Sr.  | generational suffix, so the short-name path is exercised      |
 * | James Cook III  | the other suffix form, which must not shorten to "III"         |
 *
 * **Two market conditions, because one of them was a trap.** Until Phase 8 this file only
 * described the launch board: every arbitrage row `low`, every trend null, the cohort below
 * the frozen sufficiency bar. That was the real condition in August 2026 and it made the
 * whole verification layer blind — production moved to a mostly-`medium` board with a
 * measured trend and a cohort that *clears* the bar within a week, and not one test in the
 * repository rendered that state. The same class of defect as the Phase-7 trend verifier,
 * which had frozen the null launch condition into an assertion (ADR-052, and the
 * `verify-real-build.mjs` note).
 *
 * So `MARKET_CONDITIONS` describes both, and the market-sensitive tests run against each:
 *
 * | condition  | confidence          | trend            | cohort                        |
 * |------------|---------------------|------------------|-------------------------------|
 * | `launch`   | every row `low`     | null everywhere  | below the frozen bar          |
 * | `matured`  | mixed medium/low    | mostly non-null  | clears every clause           |
 *
 * The matured board deliberately keeps one row with a null trend and one `low` row, because
 * a mature market does not make either impossible and a component that only handles the
 * uniform case would still be wrong.
 */

import type {
  ArbitrageRecord,
  ArtifactEnvelope,
  BehaviorTrendSeriesRecord,
  BuildMetadata,
  DriveBreadth,
  OpportunityRecord,
  UnprojectedRecord,
  PlayerHeadshotRecord,
  PlayerProjectionRecord,
  PlayerStatusRecord,
  PlayerUsageRecord,
  Position,
  RoleChange,
  RoleMetric,
  RosBuildMetadata,
  RosSignalMetadata,
  RosTierRecord,
  ScoringPreset,
  SeasonActualsMetadata,
  SeasonActualsRecord,
  TeamMatchupRecord,
  TierRecord,
  UsageWeek,
  MarketComparison,
  MarketTrendSeriesRecord,
  PlayerSkillMetricRecord,
  SkillTreeDefinitionRecord,
  SkillTreeMetadata,
  RosWeeklyMetadata,
  WeeklyAccount,
  WeeklyGameContextRecord,
  WeeklyProjectionRecord,
} from "../../src/data/contracts";
// ADR-107: the Skill Tree's definitions are player-independent, so the TypeScript fixtures use
// the Python golden's exactly — every word the tree prints is the production builder's.
import { espnFixtureFiles, espnOwnershipMetadata, type EspnFixtureMode } from "./espn";
import { scorecardRecords } from "./scorecard";
import { insightRecordsFor, insightsMetadata, type InsightsFixtureMode } from "./insights";
import { recentFormMetadata, recentFormRecords } from "./recent";
import goldenSkillTreeDefinitions from "../../../tests/fixtures/artifacts/skill_tree_definitions.json";

/**
 * The market condition a fixture board describes.
 *
 * `launch` is August 2026: a thin keeper-free cohort, no trend history, one confidence label.
 * `matured` is the same board a fortnight later. Neither is "the normal one" — that is the
 * point, and every market-sensitive component is checked against both.
 */
export type MarketCondition = "launch" | "matured";

export const MARKET_CONDITIONS: readonly MarketCondition[] = ["launch", "matured"];

export const FIXTURE_BUILD_ID = "fixture-20260821T120000Z";
export const FIXTURE_GENERATED_AT = "2026-08-21T14:38:00Z";
export const FIXTURE_SNAPSHOT_AT = "2026-08-20T14:38:44Z";
/** The same board a fortnight later: a fuller cohort, a trend window, mixed confidence. */
export const FIXTURE_MATURED_SNAPSHOT_AT = "2026-09-03T11:25:57Z";

/**
 * FFC's own capture times, which are **not** MyFantasyLeague's.
 *
 * Two markets captured by two jobs are observed minutes apart at best, and a card that
 * printed one source's snapshot time under the other's name would be wrong in a way nothing
 * could see while both fixtures carried the same instant.
 */
export const FFC_SNAPSHOT_AT: Readonly<Record<MarketCondition, string>> = {
  launch: "2026-08-20T14:41:07Z",
  matured: "2026-09-03T11:27:12Z",
};

interface Seed {
  readonly id: string;
  readonly name: string;
  readonly position: Position;
  readonly team: string;
  /** Median simulated VORP at PPR/12; other presets scale deterministically from it. */
  readonly p50: number;
  /** Null means the player carries no market price at all. */
  readonly adp: number | null;
  readonly sample: number | null;
}

const SEEDS: readonly Seed[] = [
  { id: "gsis:00-0000001", name: "Bijan Robinson", position: "RB", team: "ATL", p50: 135.4, adp: 2.6, sample: 125 },
  { id: "gsis:00-0000002", name: "Amon-Ra Bright", position: "WR", team: "DET", p50: 133.6, adp: 10.5, sample: 126 },
  { id: "gsis:00-0000003", name: "Ja'Marr Swift", position: "WR", team: "CIN", p50: 130.9, adp: 4.1, sample: 124 },
  { id: "gsis:00-0000011", name: "Jahmyr Cook", position: "RB", team: "DET", p50: 124.2, adp: 6.8, sample: 123 },
  { id: "gsis:00-0000012", name: "Puka Nightingale", position: "WR", team: "LAR", p50: 118.7, adp: 21.4, sample: 120 },
  { id: "gsis:00-0000013", name: "James Cook III", position: "RB", team: "BUF", p50: 101.2, adp: 33.7, sample: 117 },
  { id: "gsis:00-0000004", name: "Kyle Pitts Sr.", position: "TE", team: "ATL", p50: 74.2, adp: 96.4, sample: 88 },
  { id: "gsis:00-0000005", name: "Trey McBride", position: "TE", team: "ARI", p50: 71.0, adp: 40.2, sample: 118 },
  { id: "gsis:00-0000014", name: "Derrick Hampton", position: "RB", team: "BAL", p50: 66.5, adp: 58.9, sample: 111 },
  { id: "gsis:00-0000015", name: "Zay Meadows", position: "WR", team: "BAL", p50: 61.8, adp: 47.3, sample: 114 },
  { id: "gsis:00-0000006", name: "Deebo Gray", position: "WR", team: "SF", p50: 55.3, adp: 61.5, sample: 22 },
  { id: "gsis:00-0000016", name: "Omarion Vance", position: "RB", team: "LAC", p50: 48.9, adp: 72.6, sample: 104 },
  { id: "gsis:00-0000007", name: "Zach Ertz", position: "TE", team: "WAS", p50: 40.8, adp: null, sample: null },
  { id: "gsis:00-0000017", name: "Rashee Kirk", position: "WR", team: "KC", p50: 37.4, adp: 84.1, sample: 97 },
  { id: "gsis:00-0000008", name: "Josh Allen", position: "QB", team: "BUF", p50: 33.1, adp: 4.0, sample: 121 },
  { id: "gsis:00-0000018", name: "Jalen Marsh", position: "QB", team: "PHI", p50: 12.6, adp: 31.8, sample: 119 },
  { id: "gsis:00-0000009", name: "Joe Burrow", position: "QB", team: "CIN", p50: -18.4, adp: 3.2, sample: 125 },
  { id: "gsis:00-0000010", name: "Jaylin Lane", position: "WR", team: "WAS", p50: -32.7, adp: 188.2, sample: 41 },
];

const SCORING: readonly ScoringPreset[] = ["STD", "HALF", "PPR"];
const LEAGUES: readonly { id: string; teams: number }[] = [
  { id: "redraft-10", teams: 10 },
  { id: "redraft-12", teams: 12 },
  { id: "redraft-14", teams: 14 },
];

/** Scoring shifts value a little; league size shifts it a little more. Pure and repeatable. */
function scale(p50: number, scoring: ScoringPreset, teams: number): number {
  const scoringFactor = scoring === "PPR" ? 1 : scoring === "HALF" ? 0.94 : 0.88;
  const leagueFactor = teams === 12 ? 1 : teams === 10 ? 0.92 : 1.07;
  return Number((p50 * scoringFactor * leagueFactor).toFixed(4));
}

function round(value: number, digits = 4): number {
  return Number(value.toFixed(digits));
}

/**
 * The one matured-board row that still has no trend estimate.
 *
 * Deebo Gray: 22 drafts at launch, and the thinnest sample on the board afterwards. A window
 * with enough observation days does not guarantee an estimate for every player, so the
 * matured fixture keeps a row that proves the em-dash path is still reachable.
 */
const NULL_TREND_PLAYER_ID = "gsis:00-0000006";

/** Two more weeks of drafts. Not a rescale of the price — only of the evidence behind it. */
function maturedSample(sample: number | null): number | null {
  return sample === null ? null : Math.round(sample * 3.9);
}

/**
 * Tier assignment: three contiguous groups over the fixture board.
 *
 * Contiguous in fair-rank order, which is the artifact contract the UI relies on when it
 * groups rows into lanes (`docs/DATA_CONTRACTS.md` section 8).
 */
function tierOf(fairRank: number): { ordinal: number; label: string } {
  if (fairRank <= 3) return { ordinal: 0, label: "S" };
  if (fairRank <= 8) return { ordinal: 1, label: "A" };
  return { ordinal: 2, label: "B" };
}

export function tierRecords(): TierRecord[] {
  const records: TierRecord[] = [];
  for (const league of LEAGUES) {
    for (const scoring of SCORING) {
      const ranked = [...SEEDS]
        .map((seed) => ({ seed, p50: scale(seed.p50, scoring, league.teams) }))
        .sort((a, b) => b.p50 - a.p50);
      const positionCounts = new Map<Position, number>();
      ranked.forEach(({ seed, p50 }, index) => {
        const fairRank = index + 1;
        const tier = tierOf(fairRank);
        const positionRank = (positionCounts.get(seed.position) ?? 0) + 1;
        positionCounts.set(seed.position, positionRank);
        records.push({
          schema_version: "1.0",
          build_id: FIXTURE_BUILD_ID,
          league_preset_id: league.id,
          scoring_preset: scoring,
          player_id: seed.id,
          display_name: seed.name,
          team: seed.team,
          position: seed.position,
          fair_rank: fairRank,
          position_rank: positionRank,
          tier_ordinal: tier.ordinal,
          tier_label: tier.label,
          expected_vorp: round(p50 * 0.93),
          p10_vorp: round(p50 - 78.2),
          p25_vorp: round(p50 - 41.6),
          p50_vorp: p50,
          p75_vorp: round(p50 + 52.4),
          p90_vorp: round(p50 + 96.1),
          expected_points: round(120 + p50 * 0.8),
          uncertainty: round(94.6 + index),
          quality_flags: seed.name === "Jaylin Lane" ? ["rookie", "no_prior_season_stats"] : [],
        });
      });
    }
  }
  return records;
}

export function arbitrageRecords(condition: MarketCondition = "launch"): ArbitrageRecord[] {
  const tiers = tierRecords();
  const records: ArbitrageRecord[] = [];
  for (const league of LEAGUES) {
    for (const scoring of SCORING) {
      const block = tiers.filter(
        (tier) => tier.league_preset_id === league.id && tier.scoring_preset === scoring,
      );
      const priced = block
        .map((tier) => ({ tier, seed: SEEDS.find((seed) => seed.id === tier.player_id) }))
        .filter(
          (entry): entry is { tier: TierRecord; seed: Seed } =>
            entry.seed !== undefined && entry.seed.adp !== null,
        );
      // `arbitrage_score` is a within-preset midpoint percentile of the regional gap, so it is
      // derived here the same way the build derives it rather than invented per row.
      const gaps = priced.map(({ tier, seed }) => ({
        tier,
        seed,
        regional: Math.log((seed.adp ?? 1) / tier.fair_rank),
      }));
      const sorted = [...gaps].sort((a, b) => a.regional - b.regional);
      for (const entry of gaps) {
        const rank = sorted.findIndex((candidate) => candidate.tier.player_id === entry.tier.player_id);
        const score = Number((((rank + 0.5) / sorted.length) * 100).toFixed(2));
        const adp = entry.seed.adp ?? 0;
        const thinSample = (entry.seed.sample ?? 0) < 30;
        const flags = condition === "launch"
          ? ["cohort_approximate", "cohort_insufficient", "insufficient_trend_history"]
          : ["cohort_approximate"];
        if (thinSample) flags.push("low_market_sample");
        if (adp > 50) flags.push("wide_market_range");
        // A matured board is mixed, not uniformly `medium`: a player only 22 drafts selected
        // still has a thin price, and a component that assumed one label per board would be
        // wrong on the very first row that disagreed.
        const confidence = condition === "launch" ? "low" : thinSample ? "low" : "medium";
        // ...and one player deliberately keeps a null trend on the matured board, because a
        // present trend window does not guarantee an estimate for every row (ADR-042).
        const trend =
          condition === "launch" || entry.tier.player_id === NULL_TREND_PLAYER_ID
            ? null
            : round(Math.sin(entry.tier.fair_rank * 1.7) * 0.42, 2);
        records.push({
          schema_version: "1.2",
          build_id: FIXTURE_BUILD_ID,
          league_preset_id: league.id,
          scoring_preset: scoring,
          player_id: entry.tier.player_id,
          display_name: entry.tier.display_name,
          team: entry.tier.team,
          position: entry.tier.position,
          fair_rank: entry.tier.fair_rank,
          market_adp: adp,
          market_rank: Math.max(1, Math.round(adp / 2)),
          rank_gap: round(adp - entry.tier.fair_rank),
          regional_value_gap: round(entry.regional),
          arbitrage_mode: "baseline",
          arbitrage_score: score,
          expected_surplus_vorp: null,
          p_positive_surplus: null,
          market_trend: trend,
          market_sample_size:
            condition === "launch" ? entry.seed.sample : maturedSample(entry.seed.sample),
          market_adp_sd: null,
          market_adp_low: round(Math.max(1, adp - 18)),
          market_adp_high: round(adp + 44),
          market_source_id: "myfantasyleague_adp",
          market_cohort_id: condition === "launch" ? "no-mock-no-keeper" : "no-keeper",
          market_cohort_detail:
            condition === "launch"
              ? "IS_KEEPER=N&IS_MOCK=0 (approximate cohort)"
              : "IS_KEEPER=N (approximate cohort)",
          market_snapshot_at_utc:
            condition === "launch" ? FIXTURE_SNAPSHOT_AT : FIXTURE_MATURED_SNAPSHOT_AT,
          confidence,
          quality_flags: flags.sort(),
          ...secondMarket(
            entry.tier.player_id,
            adp,
            entry.tier.fair_rank,
            condition,
            rank,
            trend,
            condition === "launch" ? entry.seed.sample : maturedSample(entry.seed.sample),
          ),
        });
      }
    }
  }
  return records;
}

/**
 * The second market, and the reason this fixture has one.
 *
 * Until it did, no fixture in the repository carried more than one market — so the page
 * always rendered MyFantasyLeague whichever source was selected, every consumer that read
 * the flat V1 `market_adp` looked correct, and three consecutive production refreshes were
 * needed to find that the draft rail, the player card and `verify-real-build.mjs` were all
 * reading a different market from the table (ADR-067).
 *
 * The two markets must **disagree** for that to be catchable: if FFC repeated MFL's number,
 * a consumer reading the wrong one would still render the right value. FFC's seven-day
 * window prices a riser earlier than MFL's season aggregate, so the offset leans that way.
 *
 * Three named players are left single-market on purpose. A source covering part of the board
 * is the normal case, and those rows are what prove the cross-market summary says "one
 * market" rather than inventing a spread of zero — and, since the selector defaults to FFC,
 * what proves the card says "this market does not price him" instead of quietly showing
 * MyFantasyLeague's number under an FFC heading (ADR-081).
 *
 * Named rather than derived from a gap rank, so which player is single-market is a fact this
 * file states and a test can rely on, rather than a consequence of the arithmetic above.
 */
/** MyFantasyLeague's own comparison, which is also the whole of a single-market row. */
function onlyMflMarket(
  adp: number,
  fairRank: number,
  condition: MarketCondition,
  trend: number | null,
  sample: number | null,
): MarketComparison {
  return {
    source_id: "myfantasyleague_adp",
    market_signal_type: "adp",
    market_adp: adp,
    market_rank: Math.max(1, Math.round(adp / 2)),
    rank_gap: round(adp - fairRank),
    regional_value_gap: round(Math.log(adp / fairRank), 6),
    // Source-specific: an FFC rolling week and an MFL season aggregate are backed by
    // different numbers of drafts, and a card showing one under the other's name is the
    // same class of mistake as showing one's trend under the other's label.
    market_sample_size: sample,
    // MFL publishes order statistics and no standard deviation; FFC is the other way round.
    // Keeping that asymmetry is what stops the Dispersion column being written for one shape.
    market_adp_sd: null,
    market_adp_low: round(Math.max(1, adp - 18)),
    market_adp_high: round(adp + 44),
    league_size: null,
    aggregation_window_type: "season_cumulative",
    aggregation_window_days: null,
    market_cohort_id: condition === "launch" ? "no-mock-no-keeper" : "no-keeper",
    market_cohort_detail: "IS_KEEPER=N (approximate cohort)",
    market_snapshot_at_utc:
      condition === "launch" ? FIXTURE_SNAPSHOT_AT : FIXTURE_MATURED_SNAPSHOT_AT,
    // The flat V1 field is MyFantasyLeague's, so this entry carries the same number. They
    // are two views of one measurement and a fixture in which they differed would be
    // describing an artifact the build cannot produce.
    market_trend: trend,
    quality_flags: [],
  };
}

const FFC_UNPRICED: ReadonlySet<string> = new Set([
  "gsis:00-0000009", // Joe Burrow, a premium row
  "gsis:00-0000008", // Josh Allen, the other premium row
  "gsis:00-0000015", // Zay Meadows, a bargain row in the middle of the board
]);

function secondMarket(
  playerId: string,
  adp: number,
  fairRank: number,
  condition: MarketCondition,
  rank: number,
  trend: number | null,
  sample: number | null,
): Pick<ArbitrageRecord, "markets" | "cross_market"> | Record<string, never> {
  if (FFC_UNPRICED.has(playerId)) {
    // Still a `markets` array: MyFantasyLeague priced him and says so. An absent array would
    // mean "Release 1 bundle", which is a different shape entirely.
    const only = onlyMflMarket(adp, fairRank, condition, trend, sample);
    return {
      markets: [only],
      cross_market: {
        sources_available: [only.source_id],
        market_adp_min: adp,
        market_adp_max: adp,
        market_adp_median: adp,
        // Null, never zero: one market speaking is not two markets agreeing.
        market_disagreement_range: null,
        cheapest_market_source: only.source_id,
        most_expensive_market_source: only.source_id,
      },
    };
  }
  const ffcAdp = round(Math.max(1, adp - (adp * 0.08 + (rank % 2 ? 1.5 : -2.5))));
  const mfl = onlyMflMarket(adp, fairRank, condition, trend, sample);
  const ffc: MarketComparison = {
    ...mfl,
    source_id: "fantasyfootballcalculator_adp",
    market_adp: ffcAdp,
    market_rank: Math.max(1, Math.round(ffcAdp / 2)),
    // Each source is compared against the same fair rank, so the gaps genuinely differ.
    rank_gap: round(ffcAdp - fairRank),
    regional_value_gap: round(Math.log(ffcAdp / fairRank), 6),
    market_sample_size: condition === "launch" ? 1794 : 3142,
    market_adp_sd: round(2 + (rank % 5)),
    market_adp_low: null,
    market_adp_high: null,
    aggregation_window_type: "rolling",
    aggregation_window_days: 7,
    market_cohort_id: "ffc-half-ppr",
    market_cohort_detail: "format=half-ppr",
    market_snapshot_at_utc: FFC_SNAPSHOT_AT[condition],
    /*
     * **Null on purpose, and never inherited.** FFC is captured on its own cadence and its
     * retained window is younger than MyFantasyLeague's: it has real observations over four
     * calendar days but only 2.6 days of elapsed span, so `phase5_trend_v1` declines to
     * estimate a slope while the chart has five points to draw.
     *
     * This is the production state on the day the bug was found, and no fixture in this
     * repository could express it: FFC simply repeated MFL's null, so nothing distinguished
     * "this market has not moved" from "this market's slope is not computable yet" and
     * nothing could catch a card that filled the null in from MyFantasyLeague (ADR-081).
     */
    market_trend: null,
  };
  const cheapest = ffcAdp <= adp ? ffc.source_id : mfl.source_id;
  return {
    markets: [ffc, mfl],
    cross_market: {
      sources_available: [ffc.source_id, mfl.source_id],
      market_adp_min: Math.min(ffcAdp, adp),
      market_adp_max: Math.max(ffcAdp, adp),
      market_adp_median: round((ffcAdp + adp) / 2),
      market_disagreement_range: round(Math.abs(adp - ffcAdp)),
      cheapest_market_source: cheapest,
      most_expensive_market_source: cheapest === ffc.source_id ? mfl.source_id : ffc.source_id,
    },
  };
}

export function playerStatusRecords(): PlayerStatusRecord[] {
  const base = {
    schema_version: "1.2",
    build_id: FIXTURE_BUILD_ID,
    season: 2026,
    injury_start_date: null,
    practice_participation: null,
    practice_description: null,
    observed_at_utc: "2026-08-20T14:39:19Z",
    source_ids: ["nflreadpy", "sleeper"] as readonly string[],
    quality_flags: [] as readonly string[],
  };
  return SEEDS
    // Deebo Gray deliberately has no status record: the UI must show his numbers and simply
    // omit the annotation, never invent one.
    .filter((seed) => seed.name !== "Deebo Gray")
    .map((seed) => {
      const injured = seed.name === "Amon-Ra Bright";
      const out = seed.name === "Jaylin Lane";
      /*
       * Declared inactive, with no injury designation and no Sleeper annotation at all.
       *
       * Until 2026-09-12 no fixture in this repository carried a *non-injury* roster code:
       * the reserve case above also reports `IR`, so every badge on every fixture board had
       * an `injury_status` behind it. `verify:board` had encoded that coincidence as a list
       * of the roster codes it expected to see, and the first in-season refresh - where
       * nflverse publishes `INA` for a player who was inactive for a game - failed on a
       * board that was right. The state now exists in the fixture, so the local gates meet
       * it before a production refresh does.
       */
      const inactive = seed.name === "Omarion Vance";
      return {
        ...base,
        player_id: seed.id,
        display_name: seed.name,
        current_team: seed.team,
        position: seed.position,
        roster_status: out ? "RES" : inactive ? "INA" : "ACT",
        roster_depth_chart_position: seed.position,
        sleeper_status: out ? "Injured Reserve" : "Active",
        injury_status: injured ? "Questionable" : out ? "IR" : null,
        injury_body_part: injured ? "Hamstring" : null,
        injury_notes: injured ? "Limited in Wednesday's session; expected to test it Friday." : null,
        depth_chart_position: seed.position,
        depth_chart_order: 1,
        // `INA` carries no `current_status_*` flag because the build publishes none for it
        // (`FLAGGED_STATUSES` names `RES`, `CUT` and `E14`); the badge is the whole signal.
        quality_flags: out ? ["current_status_reserve"] : [],
        availability_override: null,
        // ADR-102: every fixture player is on the current roster file.
        employment_status: "signed",
        employment_source: "nflverse_roster",
        employment_observed_at_utc: "2026-08-21T14:38:00Z",
      } satisfies PlayerStatusRecord;
    });
}

/** The player whose season a reviewed override ends in the in-season fixture (ADR-101). */
export const FIXTURE_SEASON_OVER_ID = "gsis:00-0000014";
/** Out for the target week only (Sleeper), not on a reserve list. */
export const FIXTURE_OUT_WEEK_ID = "gsis:00-0000004";
/** Doubtful for the target week (Sleeper only; the official report has not listed him). */
export const FIXTURE_DOUBTFUL_ID = "gsis:00-0000015";
/** Out on the official week report, and in Sleeper. */
const FIXTURE_OFFICIAL_OUT_ID = "gsis:00-0000017";

/**
 * The in-season status artifact (ADR-101): the shapes the 2026-10-02 production build
 * actually published, on fixture players.
 *
 * - every row the rest-of-season board marks `RES` is on injured reserve in Sleeper too
 *   (`RES` / `Inactive` / `IR`, the commonest production shape for a reserve list);
 * - one of them also carries a reviewed season-ending override;
 * - one player is `Out` and one `Doubtful` in Sleeper only, with an active roster code (the
 *   official report has not listed them yet — the 2026-10-02 shape of a week-to-week injury);
 * - the player the official report rules out is `Out` in Sleeper too;
 * - Amon-Ra Bright stays `Questionable` and Deebo Gray keeps no record at all, which the
 *   policy must read as "unknown", never as "healthy".
 */
export function inSeasonPlayerStatusRecords(): PlayerStatusRecord[] {
  const reserve = new Set(
    rosTierRecords()
      .filter((record) => record.current_status === "RES")
      .map((record) => record.player_id),
  );
  return playerStatusRecords().map((record) => {
    if (reserve.has(record.player_id)) {
      return {
        ...record,
        roster_status: "RES",
        sleeper_status: "Inactive",
        injury_status: "IR",
        injury_body_part: record.player_id === FIXTURE_SEASON_OVER_ID ? "Knee - ACL" : "Ankle",
        injury_notes: null,
        quality_flags: ["current_status_reserve"],
        availability_override:
          record.player_id === FIXTURE_SEASON_OVER_ID
            ? {
                horizon: "season",
                summary: "Placed on injured reserve; the team reports he will miss the rest of the season.",
                source_urls: ["https://example.invalid/fixture-report"],
                reviewed_at: "2026-08-20",
                expires_at: "2027-01-12",
              }
            : null,
      } satisfies PlayerStatusRecord;
    }
    if (record.player_id === FIXTURE_OUT_WEEK_ID) {
      return { ...record, injury_status: "Out", injury_body_part: "Quadriceps" };
    }
    if (record.player_id === FIXTURE_DOUBTFUL_ID) {
      return { ...record, injury_status: "Doubtful", injury_body_part: "Ankle" };
    }
    if (record.player_id === FIXTURE_OFFICIAL_OUT_ID) {
      return { ...record, injury_status: "Out", injury_body_part: "Knee" };
    }
    return record;
  }).concat(offRosterStatusRecords());
}

/**
 * ADR-102's two off-roster states, on players no board publishes a value for: a verified
 * unsigned receiver (the shape Tyreek Hill had on 2026-10-06 — last season's roster, no club
 * in Sleeper, hundreds of thousands of adds) and a back whose signing only Sleeper reports
 * (Joe Mixon's shape the same day).
 */
export const FIXTURE_UNSIGNED_ID = "gsis:00-0000020";
export const FIXTURE_SIGNING_ID = "gsis:00-0000021";

function offRosterStatusRecords(): PlayerStatusRecord[] {
  const base = {
    schema_version: "1.2",
    build_id: FIXTURE_BUILD_ID,
    season: 2026,
    roster_status: null,
    roster_depth_chart_position: null,
    sleeper_status: "Active",
    injury_status: null,
    injury_body_part: null,
    injury_notes: null,
    injury_start_date: null,
    practice_participation: null,
    practice_description: null,
    depth_chart_position: null,
    depth_chart_order: null,
    observed_at_utc: "2026-08-21T14:00:00Z",
    source_ids: ["nflreadpy", "sleeper"] as readonly string[],
    quality_flags: ["no_current_roster_entry"] as readonly string[],
    availability_override: null,
    employment_source: "sleeper" as const,
    employment_observed_at_utc: "2026-08-21T14:00:00Z",
  };
  return [
    {
      ...base,
      player_id: FIXTURE_UNSIGNED_ID,
      display_name: "Darnell Ashby",
      current_team: null,
      position: "WR",
      employment_status: "unsigned",
    },
    {
      ...base,
      player_id: FIXTURE_SIGNING_ID,
      display_name: "Corey Halvorsen",
      current_team: "SEA",
      position: "RB",
      employment_status: "signed",
    },
  ];
}

/** Their adds and drops in the fixture feed: well past the surface rule's 500-add bar. */
/**
 * Each fixture feed's smallest count (ADR-114). Below every board player's observed count,
 * because the feeds also carry players off the board.
 */
export const FIXTURE_ADD_FEED_FLOOR = 10;
/** A build with no usable feed publishes states and no numbers. */
const UNAVAILABLE_BEHAVIOR = {
  add_count: null,
  drop_count: null,
  net_add_count: null,
  add_state: "unavailable",
  drop_state: "unavailable",
  add_count_max: null,
  drop_count_max: null,
  add_rank: null,
  drop_rank: null,
} as const;
export const FIXTURE_DROP_FEED_FLOOR = 4;

/**
 * A row's behaviour columns under contract 1.3. A side the fixture's walk takes to zero is a
 * player outside that feed's top 100 — an unknown count, at most the floor — never an observed
 * zero, which a top-100 list of six-figure counts does not produce. The deep rows are therefore
 * in neither feed and row 24 is in the add feed only: the 2026-10-17 shape ADR-114 traced.
 */
export function fixtureBehaviorColumns(
  adds: number,
  drops: number,
  addRank: number | null,
  dropRank: number | null,
): Pick<
  OpportunityRecord,
  | "add_count"
  | "drop_count"
  | "net_add_count"
  | "add_state"
  | "drop_state"
  | "add_count_max"
  | "drop_count_max"
  | "add_rank"
  | "drop_rank"
> {
  const addSeen = adds > 0;
  const dropSeen = drops > 0;
  return {
    add_count: addSeen ? adds : null,
    drop_count: dropSeen ? drops : null,
    net_add_count: addSeen && dropSeen ? adds - drops : null,
    add_state: addSeen ? "observed" : "not_in_feed",
    drop_state: dropSeen ? "observed" : "not_in_feed",
    add_count_max: addSeen ? null : FIXTURE_ADD_FEED_FLOOR,
    drop_count_max: dropSeen ? null : FIXTURE_DROP_FEED_FLOOR,
    add_rank: addSeen ? addRank : null,
    drop_rank: dropSeen ? dropRank : null,
  };
}

const OFF_ROSTER_COUNTS: Readonly<Record<string, readonly [number, number]>> = {
  [FIXTURE_UNSIGNED_ID]: [2400, 35],
  [FIXTURE_SIGNING_ID]: [950, 0],
};

/**
 * The unprojected Opportunity rows (contract 1.2, ADR-102): one per off-roster player per
 * block, identity, club and behaviour, every ROS number null. Only when the feed is up —
 * the rows exist because managers are adding them.
 */
export function unprojectedRecords(behaviorAvailable = true): UnprojectedRecord[] {
  if (!behaviorAvailable) return [];
  const blocks = [
    ...new Map(
      rosTierRecords().map((record) => [
        `${record.league_preset_id}|${record.scoring_preset}`,
        record,
      ]),
    ).values(),
  ];
  return blocks.flatMap((block) =>
    offRosterStatusRecords().map((status, index): UnprojectedRecord => {
      const [adds, drops] = OFF_ROSTER_COUNTS[status.player_id] ?? [0, 0];
      return {
        schema_version: "1.3",
        build_id: FIXTURE_BUILD_ID,
        season: block.season,
        through_week: block.through_week,
        league_preset_id: block.league_preset_id,
        scoring_preset: block.scoring_preset,
        player_id: status.player_id,
        display_name: status.display_name,
        team: status.current_team,
        position: status.position,
        ros_fair_rank: null,
        ros_position_rank: null,
        ros_expected_vorp: null,
        ros_vorp_p50: null,
        ros_expected_points: null,
        ros_expected_games: null,
        ros_uncertainty: null,
        ros_tier: null,
        behavior_source_id: "sleeper",
        behavior_available: true,
        behavior_snapshot_at_utc: FIXTURE_GENERATED_AT,
        behavior_lookback_hours: FIXTURE_BEHAVIOR_LOOKBACK_HOURS,
        behavior_request_limit: 100,
        ...fixtureBehaviorColumns(adds, drops, index + 1, drops > 0 ? index + 1 : null),
        long_absence: false,
        weeks_since_last_game: 0,
        games_played_to_date: null,
        snap_share_last3: null,
        target_share_last3: null,
        current_status: null,
        outside_tier_board: true,
        surface_reasons: ["sleeper_trending_add"],
        quality_flags: ["no_model_output"],
        employment_status: status.employment_status ?? null,
        model_coverage: "unprojected",
      };
    }),
  );
}

export function inSeasonPlayerStatusEnvelope(): ArtifactEnvelope<PlayerStatusRecord> {
  return envelope("player_status", "player_status", inSeasonPlayerStatusRecords());
}

export function projectionRecords(): PlayerProjectionRecord[] {
  const records: PlayerProjectionRecord[] = [];
  for (const scoring of SCORING) {
    for (const seed of SEEDS) {
      const points = 120 + scale(seed.p50, scoring, 12) * 0.8;
      records.push({
        schema_version: "1.0",
        build_id: FIXTURE_BUILD_ID,
        model_version: "intrinsic-cb-hurdle-v1",
        season: 2026,
        as_of_utc: FIXTURE_GENERATED_AT,
        player_id: seed.id,
        display_name: seed.name,
        team: seed.team,
        position: seed.position,
        scoring_preset: scoring,
        expected_points: round(points),
        p10_points: round(points - 90),
        p25_points: round(points - 44),
        p50_points: round(points - 6),
        p75_points: round(points + 48),
        p90_points: round(points + 102),
        uncertainty_points: round(96.4),
        quality_flags: [],
      });
    }
  }
  return records;
}

export function buildMetadata(
  overrides: Partial<BuildMetadata> = {},
  condition: MarketCondition = "launch",
): BuildMetadata {
  const launch = condition === "launch";
  return {
    schema_version: "1.0",
    build_id: FIXTURE_BUILD_ID,
    generated_at_utc: FIXTURE_GENERATED_AT,
    git_sha: "0000000",
    season: 2026,
    // The default fixture is a preseason build, which is what makes it the *draft* fixture:
    // the season has not started, so no rest-of-season board is expected and none is
    // published. The in-season and lifecycle scenarios override this block.
    season_state: {
      rule_version: "season_state_v1",
      state: "preseason_draft",
      product_mode: "draft",
      completed_week: 0,
      latest_snapshot_week: null,
      ros_board_expected: false,
      note: "the season has not kicked off; the draft board is the current product",
    },
    intrinsic_model_version: "intrinsic-cb-hurdle-v1",
    arbitrage_mode: "baseline",
    arbitrage_model_version: null,
    arbitrage_method_version: "a0_rank_gap_v1",
    market: {
      source_id: "myfantasyleague_adp",
      snapshot_key: launch ? "2026-08-20T14-38-44Z" : "2026-09-03T11-25-57Z",
      snapshot_at_utc: launch ? FIXTURE_SNAPSHOT_AT : FIXTURE_MATURED_SNAPSHOT_AT,
      source_as_of_utc: null,
      cohort_rule_version: "phase5_cohort_v2",
      confidence_rubric_version: "phase5_confidence_v1",
      trend_rule_version: "phase5_trend_v1",
      trend_available: !launch,
      trend_history_snapshots: launch ? 2 : 7,
      assignments: LEAGUES.flatMap((league) =>
        SCORING.map((scoring) => ({
          scoring_preset: scoring,
          league_size: league.teams,
          cohort_id: launch ? "no-mock-no-keeper" : "no-keeper",
          // One matured block is exact, so the "approximate" qualifier has to be *derived*
          // rather than assumed: a UI that hardcoded the word would fail this row.
          exact: !launch && league.teams === 10 && scoring === "STD",
          sufficient: !launch,
          source_format_detail: launch
            ? "IS_KEEPER=N&IS_MOCK=0 (approximate cohort)"
            : "IS_KEEPER=N (approximate cohort)",
          failed_clauses: launch ? ["total_drafts 125 < 300"] : [],
        })),
      ),
      confidence_counts: launch ? { low: 153 } : { medium: 135, low: 18 },
      unpriced_top_players: 9,
    },
    player_status: {
      players: 17,
      sleeper_available: true,
      sleeper_matched: 17,
      sleeper_identity_conflicts: 0,
      observed_at_utc: "2026-08-20T14:39:19Z",
      source_ids: ["nflreadpy", "sleeper"],
    },
    supported_presets: ["redraft-10", "redraft-12", "redraft-14"],
    sources: [
      {
        source_id: "myfantasyleague_adp",
        status: "warning",
        retrieved_at_utc: launch ? FIXTURE_SNAPSHOT_AT : FIXTURE_MATURED_SNAPSHOT_AT,
        source_as_of_utc: null,
        record_count: 4364,
        warnings: launch ? ["cohort_approximate", "cohort_insufficient"] : ["cohort_approximate"],
      },
      {
        source_id: "nflreadpy",
        status: "pass",
        retrieved_at_utc: FIXTURE_GENERATED_AT,
        source_as_of_utc: null,
        record_count: 732882,
        warnings: [],
      },
      {
        source_id: "sleeper",
        status: "pass",
        retrieved_at_utc: "2026-08-20T14:39:19Z",
        source_as_of_utc: null,
        record_count: 12240,
        warnings: [],
      },
    ],
    quality_gate: { status: "pass", critical_failures: 0, warnings: 2 },
    warnings: [
      "tiers are published having not passed the frozen tier stability gate; read a tier as a group of comparable players, not as a hard line - membership is reproducible but boundary positions are not (ADR-035)",
      "top-150 board players with no market price are excluded, not filled in",
    ],
    methodology_version: "phase4_intrinsic_v1",
    ...overrides,
  };
}

function envelope<TRecord>(
  artifact: ArtifactEnvelope<TRecord>["artifact"],
  recordSchema: string,
  records: readonly TRecord[],
  schemaVersion = "1.0",
): ArtifactEnvelope<TRecord> {
  return {
    schema_version: schemaVersion,
    artifact,
    record_schema: recordSchema,
    build_id: FIXTURE_BUILD_ID,
    generated_at_utc: FIXTURE_GENERATED_AT,
    record_count: records.length,
    records,
  };
}

export function tierEnvelope(schemaVersion?: string): ArtifactEnvelope<TierRecord> {
  return envelope("tiers", "tier_record", tierRecords(), schemaVersion);
}

export function arbitrageEnvelope(
  condition: MarketCondition = "launch",
): ArtifactEnvelope<ArbitrageRecord> {
  return {
    ...envelope("arbitrage", "arbitrage_record", arbitrageRecords(condition)),
    arbitrage_mode: "baseline",
  };
}

/**
 * The retained capture cadences the two markets actually have, per condition.
 *
 * They differ in every respect that matters, because a fixture whose two histories matched
 * could not tell a chart reading the right source from one reading the wrong source — the
 * exact reason a second market shipped with no chart at all and every gate stayed green
 * (ADR-081).
 *
 * `hours` are offsets back from that source's own snapshot instant, newest last. FFC's
 * matured plan puts **two captures on one calendar day** (55h and 38h back) and spans 62
 * hours in total: four observation days, which `phase5_trend_v1` accepts, over 2.6 days of
 * span, which it does not. That is a chart with five points and a slope of `null`, which is
 * the state the card has to render honestly rather than fill in from elsewhere.
 */
const HISTORY_PLANS: Readonly<
  Record<string, Readonly<Record<MarketCondition, { readonly hours: readonly number[]; readonly drift: number }>>>
> = {
  myfantasyleague_adp: {
    launch: { hours: [26, 0], drift: 0.3 },
    matured: { hours: [144, 120, 96, 72, 48, 24, 0], drift: 0.3 },
  },
  fantasyfootballcalculator_adp: {
    launch: { hours: [0], drift: 0.55 },
    matured: { hours: [62, 55, 38, 19, 0], drift: 0.55 },
  },
};

/**
 * One market's retained history for every player it priced.
 *
 * Derived from the published arbitrage rows, so the chart's newest point is the ADP the card
 * shows and the record's `market_trend` is that market's own slope — the two agreements the
 * artifact validator checks on the Python side and the browser has no way to notice.
 */
export function marketTrendSeriesRecords(
  condition: MarketCondition = "launch",
): MarketTrendSeriesRecord[] {
  const records: MarketTrendSeriesRecord[] = [];
  for (const row of arbitrageRecords(condition)) {
    const quotes: readonly MarketComparison[] =
      (row.markets ?? []).length > 0
        ? (row.markets ?? []).filter((entry) => entry.market_signal_type === "adp")
        : [];
    for (const quote of quotes) {
      const plan = HISTORY_PLANS[quote.source_id]?.[condition];
      if (plan === undefined) continue;
      const anchor = Date.parse(quote.market_snapshot_at_utc);
      // Signed from the player id, so the fixture holds both directions.
      let codes = 0;
      for (let i = 0; i < row.player_id.length; i += 1) codes += row.player_id.charCodeAt(i);
      const step = codes % 2 === 0 ? plan.drift : -plan.drift;
      records.push({
        schema_version: "1.0",
        build_id: FIXTURE_BUILD_ID,
        market_source_id: quote.source_id,
        scoring_preset: row.scoring_preset,
        league_preset_id: row.league_preset_id,
        player_id: row.player_id,
        cohort_id: quote.market_cohort_id,
        window_days: 7,
        market_trend: quote.market_trend,
        points: [...plan.hours]
          .sort((a, b) => b - a)
          .map((offset) => ({
            observed_at: new Date(anchor - offset * 3_600_000).toISOString().replace(/\.\d{3}Z$/, "Z"),
            market_adp: round(Math.max(0.1, quote.market_adp + step * (offset / 24))),
          })),
      });
    }
  }
  return records;
}

export function marketTrendSeriesEnvelope(
  condition: MarketCondition = "launch",
): ArtifactEnvelope<MarketTrendSeriesRecord> {
  return envelope("market_trend_series", "market_trend_series", marketTrendSeriesRecords(condition));
}

/**
 * The in-season fixture bundle.
 *
 * Derived from the draft fixture's own tier rows so the two boards describe the same
 * players, which is what makes the firewall assertion meaningful: an opportunity row copies
 * its intrinsic columns from the rest-of-season row, and a test can compare them.
 *
 * Five shapes are deliberately present, each of which only misbehaves in production: a
 * long-absence row carrying the ADR-076 fields, a player surfaced from beyond the tier depth
 * with a declared reason and no tier, behaviour counts with their requested window, a
 * **breakout** who was never on the preseason board at all, and a row whose usage shares the
 * feed did not publish.
 *
 * The last two exist because of ADR-086 and are the lesson this repository keeps relearning
 * (ADR-081, ADR-082, ADR-084, ADR-085): a fixture that expresses the *shape* of a field and
 * not its *states* leaves the states nothing is aimed at. A constant 0.72 in every row is a
 * snap share the type-checker is happy with and a cohort reading that can only ever say
 * "1st of 6"; a `preseason_fair_rank` present on every row leaves the rookie who was not on
 * the preseason board — the case a rank-move rail most needs to get right — unexercised.
 */
export const FIXTURE_THROUGH_WEEK = 8;
export const FIXTURE_BEHAVIOR_LOOKBACK_HOURS = 24;

export function rosTierRecords(): RosTierRecord[] {
  return tierRecords().map((record, index) => {
    const absent = index % 3 === 2;
    // The breakout: a player the preseason board never held, scoring well above the rate the
    // model projects for him. `preseason_fair_rank` is null and so, necessarily, is the change.
    const breakout = index % 6 === 1;
    const scale = 0.5;
    const preseason = breakout ? null : Math.max(1, record.fair_rank + (absent ? -12 : 3));
    /*
      Production to date, and the rate it implies, over the appearances this row actually claims.

      Two things are deliberate here and both exist because of ADR-086, which has the card
      dividing and comparing these fields rather than only printing them.

      **They reconcile.** The rate used to divide by eight on every row including the ones that
      state five games, so `points_to_date`, `games_played_to_date` and
      `points_per_game_to_date` did not agree — 112.4 points over 5 games printed as 14.0 per
      game. A fixture whose own arithmetic does not hold is a fixture that can hide a defect in
      the thing being compared.

      **They disagree with the projection in both directions.** The long-absence rows carry a
      depressed season total, so the model's remaining rate is *above* what they have scored at;
      the breakout's is far below his. Without that, every row on the board would project less
      than it has produced and the pace rail's other sentence would never render.
    */
    const games = absent ? 5 : breakout ? 4 : 8;
    const pointsToDate = round(record.expected_points * (1 - scale) * (absent ? 0.5 : 1));
    const perGame = round(pointsToDate / games);
    return {
      schema_version: "1.0",
      build_id: FIXTURE_BUILD_ID,
      season: 2026,
      through_week: FIXTURE_THROUGH_WEEK,
      league_preset_id: record.league_preset_id,
      scoring_preset: record.scoring_preset,
      player_id: record.player_id,
      display_name: record.display_name,
      team: record.team,
      position: record.position,
      ros_fair_rank: record.fair_rank,
      ros_position_rank: record.position_rank,
      ros_tier: record.tier_ordinal,
      ros_tier_label: record.tier_label,
      ros_expected_vorp: round(record.expected_vorp * scale),
      ros_vorp_p10: round(record.p10_vorp * scale),
      ros_vorp_p25: round(record.p25_vorp * scale),
      ros_vorp_p50: round(record.p50_vorp * scale),
      ros_vorp_p75: round(record.p75_vorp * scale),
      ros_vorp_p90: round(record.p90_vorp * scale),
      ros_expected_points: round(record.expected_points * scale),
      ros_points_p10: round(record.expected_points * scale * 0.7),
      ros_points_p50: round(record.expected_points * scale),
      ros_points_p90: round(record.expected_points * scale * 1.3),
      ros_expected_games: absent ? 5.4 : 8.1,
      ros_uncertainty: round(record.uncertainty * scale),
      remaining_horizon_weeks: 9,
      team_remaining_scheduled_games: 8,
      // Derived, not asserted independently: `fair_rank_change` is `preseason - ros`, so a
      // fixture that states both must state them consistently or the player card shows two
      // equal ranks beside a non-zero move. A player with no preseason rank has no change
      // either — null and null, never a zero standing in for "we did not know".
      preseason_fair_rank: preseason,
      fair_rank_change: preseason === null ? null : preseason - record.fair_rank,
      games_played_to_date: games,
      points_to_date: pointsToDate,
      points_per_game_to_date: perGame,
      weeks_since_last_game: absent ? 3 : 0,
      consecutive_weeks_missed: absent ? 3 : 0,
      has_played_this_season: true,
      long_absence: absent,
      in_preseason_universe: !breakout,
      current_status: absent ? "RES" : null,
      outside_tier_board: false,
      surface_reasons: ["intrinsic_top_tier_depth"],
      quality_flags: absent ? ["long_absence"] : [],
    };
  });
}

/**
 * Season-to-date actuals (ADR-105), built the way `season_actuals_v1` is: one record per
 * appearing player per scoring preset, ranked over the **whole** population, plus a record
 * for a board player who has not appeared.
 *
 * Board players take the default league's `points_to_date` and games, so the card, the tables
 * and the RoS row describe one season. The population is wider than any board, in the states
 * a real one holds: a quarterback no board publishes outscores every board quarterback (so a
 * board QB's season rank starts at 2), a negative total, a zero-point appearance, a tie, a
 * signing with genuine actuals and no projection, and an unsigned player with no appearances.
 */
export const FIXTURE_OFF_BOARD_QB_ID = "gsis:00-0000090";
export const FIXTURE_TIED_WR_ID = "gsis:00-0000093";

const OFF_BOARD_ACTUALS: readonly {
  readonly id: string;
  readonly name: string;
  readonly position: Position;
  readonly games: number;
  readonly points: Readonly<Record<ScoringPreset, number>> | "tie";
}[] = [
  // A high scorer outside every published board: he occupies QB1 all the same.
  { id: FIXTURE_OFF_BOARD_QB_ID, name: "Off-board Passer", position: "QB", games: 8, points: { STD: 196.4, HALF: 198.9, PPR: 201.4 } },
  // Negative and zero totals are legitimate, and both rank.
  { id: "gsis:00-0000091", name: "Kneel Down", position: "QB", games: 1, points: { STD: -1.5, HALF: -1.5, PPR: -1.5 } },
  { id: "gsis:00-0000092", name: "Blocking End", position: "TE", games: 2, points: { STD: 0, HALF: 0, PPR: 0 } },
  // Exactly level with a board receiver: the two share a rank (1, 2, 2, 4).
  { id: FIXTURE_TIED_WR_ID, name: "Level Pegging", position: "WR", games: 8, points: "tie" },
  // The ADR-102 signing: off the board, no projection, real games.
  { id: FIXTURE_SIGNING_ID, name: "", position: "WR", games: 3, points: { STD: 18.4, HALF: 24.9, PPR: 31.4 } },
];

/** The off-board actuals plus the ADR-113 tight-end peers. */
function offBoardActuals(): typeof OFF_BOARD_ACTUALS {
  return [
    ...OFF_BOARD_ACTUALS,
    ...FIXTURE_TE_PEERS.map((peer) => ({
      id: peer.id,
      name: peer.name,
      position: "TE" as const,
      games: 8,
      points: { STD: peerTotal(peer, "STD"), HALF: peerTotal(peer, "HALF"), PPR: peerTotal(peer, "PPR") },
    })),
  ];
}

/**
 * ADR-113: twelve off-board tight ends who out-scored the board's third tight end early and
 * faded late — the population a genuine recent rise needs (see `fixtures/recent.ts`). Their
 * season totals sit between his and the second tight end's, so no other board player's season
 * rank moves. They appear in season actuals and recent form only.
 */
export const FIXTURE_TE_PEERS: readonly {
  readonly id: string;
  readonly name: string;
  readonly early: number;
  readonly late: number;
}[] = Array.from({ length: 12 }, (_, index) => ({
  id: `gsis:00-00009${String(50 + index)}`,
  name: `Peer End ${String(index + 1)}`,
  early: Math.round((15.2 + index * 0.06) * 100) / 100,
  late: Math.round((1.0 + index * 0.1) * 100) / 100,
}));

/** A peer's points scale with the preset the way the usage fixture's weeks do (PPR 1, HALF 0.93, STD 0.86). */
export const PEER_PRESET_FACTOR: Readonly<Record<ScoringPreset, number>> = { PPR: 1, HALF: 0.93, STD: 0.86 };

function peerTotal(peer: (typeof FIXTURE_TE_PEERS)[number], preset: ScoringPreset): number {
  const factor = PEER_PRESET_FACTOR[preset];
  const early = Math.round(peer.early * factor * 100) / 100;
  const late = Math.round(peer.late * factor * 100) / 100;
  return Math.round((early * 5 + late * 3) * 100) / 100;
}

// ------------------------------------------------------------------- Skill Tree (ADR-107)

/** A fixture player with readings in every state the tree draws (see `skillTreeRecords`). */
export const FIXTURE_SKILL_TREE_ZERO_ID = "gsis:00-0000092";

export function skillTreeDefinitionRecords(): SkillTreeDefinitionRecord[] {
  return (goldenSkillTreeDefinitions.records as unknown as SkillTreeDefinitionRecord[]).map((record) => ({
    ...record,
    build_id: FIXTURE_BUILD_ID,
    through_week: FIXTURE_THROUGH_WEEK,
  }));
}

function skillCode(playerId: string): number {
  let code = 0;
  for (const char of playerId) code += char.charCodeAt(0);
  return code;
}

function fixtureSkillValue(definition: SkillTreeDefinitionRecord, seed: number): number {
  switch (definition.unit) {
    case "count":
      return 4 + (seed % 90);
    case "fraction":
      return round(0.12 + (seed % 61) / 100, 4);
    case "pp":
      return round(((seed % 11) - 5) * 0.93, 2);
    case "yards":
      return definition.metric_id.includes("over_expected")
        ? round(((seed % 9) - 4) * 0.21, 2)
        : round(4 + (seed % 9) * 0.7, 2);
    case "epa":
      return round(((seed % 13) - 6) * 0.047, 3);
    case "seconds":
      return round(2.55 + (seed % 8) * 0.07, 2);
  }
}

/**
 * Readings for every in-season fixture player, deterministic and in every state the card
 * draws: ranked (most), below the minimum (every fifth receiver's and tight end's rates), no
 * opportunity (the zero-point tight end's rates), not covered (Next Gen Stats for every third
 * player, no combine time for every fourth), a cohort too small to rank (where fewer than five
 * of a position qualify), and the presence-only record of a player with no games. The twelve
 * off-board tight-end peers (published names, season actuals) are in the population, as every
 * appearing player is in a real build. Values are shaped like football numbers and mean
 * nothing; ranks and percentiles are re-derived over each cohort exactly as the builder does
 * (ADR-117: a served cohort must reproduce every published rank), so a comparison's checks
 * pass on this fixture for the same reason they pass on a real build.
 */
export function skillTreeRecords(): PlayerSkillMetricRecord[] {
  const definitions = skillTreeDefinitionRecords();
  const players = new Map<string, { position: Position; games: number }>();
  for (const record of seasonActualsRecords()) {
    if (record.scoring_preset !== "PPR") continue;
    players.set(record.player_id, { position: record.position, games: record.games_played });
  }
  const records: PlayerSkillMetricRecord[] = [];
  for (const [playerId, player] of [...players].sort(([a], [b]) => a.localeCompare(b))) {
    const code = skillCode(playerId);
    const base = {
      schema_version: "1.0",
      build_id: FIXTURE_BUILD_ID,
      season: 2026,
      through_week: FIXTURE_THROUGH_WEEK,
      player_id: playerId,
      position: player.position,
      games: player.games,
    };
    if (player.games === 0) {
      records.push({
        ...base,
        metric_id: "appearances",
        state: "no_appearances",
        value: 0,
        numerator: null,
        denominator: null,
        rank: null,
        percentile: null,
        cohort_size: null,
        source_season: null,
        reason: null,
      });
      continue;
    }
    definitions
      .filter((definition) => definition.position === player.position)
      .forEach((definition, index) => {
        const seed = code * 7 + index * 13;
        const cohort = 40;
        const percentile = round(((code * 37 + index * 53) % 101), 1);
        const rank = Math.max(1, Math.round((cohort - 1) * (1 - percentile / 100)) + 1);
        const value = fixtureSkillValue(definition, seed);
        const ranked = {
          state: "ranked" as const,
          value,
          numerator: definition.kind === "volume" ? value : definition.numerator_label === null ? null : 12 + (seed % 40),
          denominator: definition.kind === "volume" ? null : 30 + (seed % 120),
          rank,
          percentile,
          cohort_size: cohort,
          source_season: null,
          reason: null,
        };
        let reading: Omit<PlayerSkillMetricRecord, keyof typeof base | "metric_id"> = ranked;
        if (definition.role === "presence") {
          reading = { ...ranked, value: player.games, numerator: player.games, denominator: null };
        } else if (definition.role === "archive") {
          reading =
            code % 4 === 0
              ? { ...ranked, state: "not_covered", value: null, numerator: null, denominator: null, rank: null, percentile: null, cohort_size: null, reason: "no_combine_forty" }
              : { ...ranked, value: round(4.35 + (code % 30) * 0.015, 2), numerator: null, denominator: null, cohort_size: 718, rank: 1 + (code % 700), source_season: 2018 + (code % 7) };
        } else if (definition.source_id === "next_gen_stats" && code % 3 === 0) {
          reading = { ...ranked, state: "not_covered", value: null, numerator: null, denominator: null, rank: null, percentile: null, cohort_size: null, reason: "not_in_ngs_summary" };
        } else if (playerId === FIXTURE_SKILL_TREE_ZERO_ID && definition.kind !== "volume") {
          reading = { ...ranked, state: "no_opportunity", value: null, numerator: 0, denominator: 0, rank: null, percentile: null, cohort_size: null };
        } else if (
          code % 5 === 0 &&
          (player.position === "WR" || player.position === "TE") &&
          definition.kind === "rate" &&
          definition.minimum !== null
        ) {
          reading = { ...ranked, state: "below_minimum", denominator: Math.max(1, definition.minimum - 3), rank: null, percentile: null, cohort_size: null };
        }
        records.push({ ...base, metric_id: definition.metric_id, ...reading });
      });
  }
  return rankFixtureCohorts(records, definitions);
}

/**
 * Rank every position × metric cohort of the fixture as `skill_tree_v1` does (DATA_CONTRACTS
 * §25.1): a competition rank in the metric's direction (highest first for higher and neutral,
 * lowest first for lower), percentile 100 × (behind + (ties − 1) / 2) ÷ (n − 1) on the
 * published values, and no rank at all in a cohort under five (`small_cohort`, value kept).
 * The archive keeps its historical testers' rank: that cohort is never served.
 */
function rankFixtureCohorts(
  records: PlayerSkillMetricRecord[],
  definitions: readonly SkillTreeDefinitionRecord[],
): PlayerSkillMetricRecord[] {
  const byKey = new Map(definitions.map((definition) => [`${definition.position}.${definition.metric_id}`, definition]));
  const cohorts = new Map<string, number[]>();
  records.forEach((record, index) => {
    const definition = byKey.get(`${record.position}.${record.metric_id}`);
    if (definition === undefined || definition.role === "archive" || record.state !== "ranked") return;
    const key = `${record.position}.${record.metric_id}`;
    cohorts.set(key, [...(cohorts.get(key) ?? []), index]);
  });
  const out = [...records];
  for (const [key, members] of cohorts) {
    const lower = byKey.get(key)?.direction === "lower";
    const n = members.length;
    const adjusted = members.map((index) => (lower ? -1 : 1) * (out[index]?.value ?? 0));
    members.forEach((index, position) => {
      const record = out[index];
      if (record === undefined) return;
      if (n < 5) {
        out[index] = { ...record, state: "small_cohort", rank: null, percentile: null, cohort_size: n };
        return;
      }
      const mine = adjusted[position] ?? 0;
      const behind = adjusted.filter((value) => value < mine).length;
      const ahead = adjusted.filter((value) => value > mine).length;
      const ties = n - behind - ahead;
      out[index] = {
        ...record,
        rank: ahead + 1,
        percentile: Math.round((1000 * (behind + (ties - 1) / 2)) / (n - 1)) / 10,
        cohort_size: n,
      };
    });
  }
  return out;
}

export function skillTreeEnvelope(): ArtifactEnvelope<PlayerSkillMetricRecord> {
  return envelope("player_skill_tree", "player_skill_metric", skillTreeRecords());
}

export function skillTreeDefinitionsEnvelope(): ArtifactEnvelope<SkillTreeDefinitionRecord> {
  return envelope("skill_tree_definitions", "skill_tree_definition", skillTreeDefinitionRecords());
}

export function skillTreeMetadata(overrides: Partial<SkillTreeMetadata> = {}): SkillTreeMetadata {
  return {
    method_version: "skill_tree_v1",
    status: "published",
    season: 2026,
    through_week: FIXTURE_THROUGH_WEEK,
    window: `2026 regular season, weeks 1–${String(FIXTURE_THROUGH_WEEK)}`,
    minimum_cohort: 5,
    ngs_published: true,
    sources: {
      player_stats: { status: "published", reason: null },
      snap_counts: { status: "published", reason: null },
      play_by_play: { status: "published", reason: null },
      next_gen_stats: { status: "published", reason: null },
      combine: { status: "published", reason: null },
    },
    reasons: {
      not_in_ngs_summary:
        "Next Gen Stats publishes no season summary for him (it qualifies players by volume).",
      no_combine_forty: "No linked NFL Scouting Combine 40-yard dash on file for him.",
      next_gen_stats_not_at_cutoff:
        "Next Gen Stats does not yet end at the board's cutoff week (or already includes a later week), so its season summary is not used for this build.",
    },
    statement: "Descriptive context only.",
    ...overrides,
  };
}

function competitionRanks(points: ReadonlyMap<string, number>): Map<string, number> {
  const ordered = [...points.values()].map((value) => Math.round(value * 100)).sort((a, b) => b - a);
  const ranks = new Map<string, number>();
  for (const [id, value] of points) {
    ranks.set(id, ordered.indexOf(Math.round(value * 100)) + 1);
  }
  return ranks;
}

export function seasonActualsRecords(): SeasonActualsRecord[] {
  const board = rosTierRecords().filter((record) => record.league_preset_id === "redraft-12");
  const records: SeasonActualsRecord[] = [];
  for (const scoring of SCORING) {
    const rows = new Map<string, { name: string; position: Position; games: number; points: number }>();
    for (const record of board.filter((row) => row.scoring_preset === scoring)) {
      rows.set(record.player_id, {
        name: record.display_name,
        position: record.position,
        games: record.games_played_to_date,
        points: round(record.points_to_date, 2),
      });
    }
    const tieWith = [...rows.values()].find((row) => row.position === "WR");
    for (const extra of offBoardActuals()) {
      const status = offRosterStatusRecords().find((row) => row.player_id === extra.id);
      rows.set(extra.id, {
        name: extra.name === "" ? (status?.display_name ?? extra.id) : extra.name,
        position: extra.position,
        games: extra.games,
        points: extra.points === "tie" ? (tieWith?.points ?? 0) : extra.points[scoring],
      });
    }
    const ranks = new Map<string, number>();
    for (const position of ["QB", "RB", "WR", "TE"] as const) {
      const members = new Map(
        [...rows].filter(([, row]) => row.position === position).map(([id, row]) => [id, row.points]),
      );
      for (const [id, rank] of competitionRanks(members)) ranks.set(id, rank);
    }
    for (const [id, row] of rows) {
      records.push({
        schema_version: "1.0",
        build_id: FIXTURE_BUILD_ID,
        season: 2026,
        through_week: FIXTURE_THROUGH_WEEK,
        scoring_preset: scoring,
        player_id: id,
        display_name: row.name,
        position: row.position,
        games_played: row.games,
        points: row.points,
        points_per_game: round(row.points / row.games, 2),
        season_position_rank: ranks.get(id) ?? null,
      });
    }
    // A board player with no appearance: a known zero, never a missing record.
    records.push({
      schema_version: "1.0",
      build_id: FIXTURE_BUILD_ID,
      season: 2026,
      through_week: FIXTURE_THROUGH_WEEK,
      scoring_preset: scoring,
      player_id: FIXTURE_UNSIGNED_ID,
      display_name: offRosterStatusRecords().find((row) => row.player_id === FIXTURE_UNSIGNED_ID)?.display_name ?? FIXTURE_UNSIGNED_ID,
      position: "WR",
      games_played: 0,
      points: 0,
      points_per_game: null,
      season_position_rank: null,
    });
  }
  return records;
}

export function seasonActualsEnvelope(): ArtifactEnvelope<SeasonActualsRecord> {
  return envelope("season_actuals", "season_actuals_record", seasonActualsRecords());
}

export function seasonActualsMetadata(
  overrides: Partial<SeasonActualsMetadata> = {},
): SeasonActualsMetadata {
  const ppr = seasonActualsRecords().filter(
    (record) => record.scoring_preset === "PPR" && record.games_played > 0,
  );
  const count = (position: Position): number => ppr.filter((row) => row.position === position).length;
  return {
    rule: {
      version: "season_actuals_v1",
      points_decimals: 2,
      rank_method: "competition",
      scoring_engine_version: "scoring_v1",
    },
    status: "published",
    withheld_reason: null,
    season: 2026,
    through_week: FIXTURE_THROUGH_WEEK,
    weeks: Array.from({ length: FIXTURE_THROUGH_WEEK }, (_, index) => index + 1),
    horizon: "weeks 1-17 (excluding NFL week 18)",
    scoring_presets: ["HALF", "PPR", "STD"],
    definitions: {
      appearance:
        "A game played is a regular-season week with a weekly stats row or at least one offensive snap. Byes and weeks he did not appear are not games.",
      points: "Total fantasy points scored in weeks 1 through the cutoff, in the selected scoring preset.",
      points_per_game: "Total points divided by games played. Blank for a player with no appearances.",
      season_rank:
        "Rank by total points among every player at the position who has appeared this season, whatever board publishes him. Ties share a rank (1, 2, 2, 4).",
      comparison:
        "Season rank measures points already scored. Rest-of-season rank orders the model's value from here on.",
      model_difference:
        "The rest-of-season model counts appearances by weekly stats rows only. A week with snaps and no statistic counts as a game here and not in the model's own inputs.",
    },
    records: seasonActualsRecords().length,
    population: { QB: count("QB"), RB: count("RB"), WR: count("WR"), TE: count("TE") },
    coverage: {
      weeks_checked: FIXTURE_THROUGH_WEEK,
      scheduled_team_weeks: 240,
      weekly_stats_missing_team_weeks: 0,
      snap_counts_missing_team_weeks: 0,
      snap_only_appearances: 0,
      unbridged_snap_rows: 0,
    },
    ...overrides,
  };
}

/**
 * The three-week shares the Opportunity Board publishes, read off the same weekly rows the
 * usage fixture draws — so a card's "last 3 games" tile and its role rails describe one
 * player. Mean of the played weeks' values in weeks 6–8, as `ros_core_v1` defines them.
 */
function lastThree(playerId: string): { snap: number | null; target: number | null } {
  const record = usageRecords().find((row) => row.player_id === playerId);
  const recent = (record?.weeks ?? []).filter((week) => week.status === "played" && week.week >= 6);
  const mean = (values: readonly (number | null)[]): number | null => {
    const present = values.filter((value): value is number => value !== null);
    return present.length === 0 ? null : round(present.reduce((a, b) => a + b, 0) / present.length);
  };
  return {
    snap: mean(recent.map((week) => week.snap_share)),
    target: mean(recent.map((week) => week.target_share)),
  };
}

export function opportunityRecords(behaviorAvailable = true): OpportunityRecord[] {
  const shares = new Map(SEEDS.map((seed) => [seed.id, lastThree(seed.id)]));
  const base: OpportunityRecord[] = rosTierRecords().map((record, index) => {
    // Decayed by the player's rank **within his block**, not by his index across every block.
    // Indexing globally put every count at zero from the third block onwards, so the preset a
    // reader actually opens — PPR, twelve teams — had a moves track of nothing but its one
    // surfaced row, and both the board and the card's strip were empty pictures over a real
    // axis. A count is a state, and a fixture that only produces it for the first block is a
    // fixture that expresses the field and not the state (ADR-086).
    const depth = record.ros_fair_rank - 1;
    // ADR-114: rank 16 is in the add feed and outside the drop feed's top 100 (the 2026-10-17
    // shape), and rank 18 is in neither — the ordinary state for most of a real board.
    const adds = record.ros_fair_rank === 18 ? 0 : Math.max(0, 900 - depth * 37);
    const drops = record.ros_fair_rank === 16 || record.ros_fair_rank === 18 ? 0 : Math.max(0, 120 - depth * 5);
    return {
      schema_version: "1.3",
      build_id: FIXTURE_BUILD_ID,
      season: record.season,
      through_week: record.through_week,
      league_preset_id: record.league_preset_id,
      scoring_preset: record.scoring_preset,
      player_id: record.player_id,
      display_name: record.display_name,
      team: record.team,
      position: record.position,
      // Copied, never recomputed — the property the firewall test asserts.
      ros_fair_rank: record.ros_fair_rank,
      ros_position_rank: record.ros_position_rank,
      ros_expected_vorp: record.ros_expected_vorp,
      ros_vorp_p50: record.ros_vorp_p50,
      ros_expected_points: record.ros_expected_points,
      ros_expected_games: record.ros_expected_games,
      ros_uncertainty: record.ros_uncertainty,
      ros_tier: record.ros_tier,
      behavior_source_id: behaviorAvailable ? "sleeper" : null,
      behavior_available: behaviorAvailable,
      behavior_snapshot_at_utc: behaviorAvailable ? FIXTURE_GENERATED_AT : null,
      behavior_lookback_hours: behaviorAvailable ? FIXTURE_BEHAVIOR_LOOKBACK_HOURS : null,
      behavior_request_limit: behaviorAvailable ? 100 : null,
      ...(behaviorAvailable
        ? fixtureBehaviorColumns(adds, drops, index + 1, index + 1)
        : UNAVAILABLE_BEHAVIOR),
      long_absence: record.long_absence,
      weeks_since_last_game: record.weeks_since_last_game,
      games_played_to_date: record.games_played_to_date,
      // Varied across the board on purpose. A constant share is a cohort with no spread, so
      // every reading over it comes out "1st of N" and nothing that orders a population is
      // exercised at all. Every sixth row publishes neither, because the feed not reporting a
      // share and the feed reporting zero are different facts and the card draws them apart.
      // Read off the usage fixture's own weeks (ADR-091), so the tile and the rails beside it
      // describe one player; a player absent through weeks 6–8 has no three-week share at all.
      snap_share_last3: index % 6 === 5 ? null : (shares.get(record.player_id)?.snap ?? null),
      target_share_last3: index % 6 === 5 ? null : (shares.get(record.player_id)?.target ?? null),
      current_status: record.current_status,
      outside_tier_board: false,
      surface_reasons: ["intrinsic_top_tier_depth"],
      quality_flags: record.quality_flags,
    };
  });

  // One surfaced player **per block**, exactly as the production build produces one per
  // block: a single row anchored on the first record would land in whichever league and
  // scoring preset happened to sort first, and the default board would show none.
  const blocks = new Map<string, OpportunityRecord>();
  for (const record of base) {
    const key = `${record.league_preset_id}|${record.scoring_preset}`;
    if (!blocks.has(key)) blocks.set(key, record);
  }
  for (const anchor of blocks.values()) {
    // His own weeks, not the anchor's: spreading the anchor carried a starter's three-week
    // shares onto a player with one appearance, and the card drew a 55% tile beside a
    // single 45% rail.
    const surfacedId = `${anchor.player_id}-surfaced`;
    const own = lastThree(surfacedId);
    const appearances =
      usageRecords()
        .find((row) => row.player_id === surfacedId)
        ?.weeks.filter((week) => week.status === "played").length ?? 0;
    // His own simulated values, below every published row in his block — the shape the
    // production copy rule now publishes (ADR-097). This row used to carry 0.0 for his value
    // and his uncertainty, the same invention production made, and 0.0 VORP outranked every
    // negative-VORP row the board did publish.
    const block = base.filter(
      (row) =>
        row.league_preset_id === anchor.league_preset_id &&
        row.scoring_preset === anchor.scoring_preset,
    );
    const floorVorp = Math.min(...block.map((row) => row.ros_expected_vorp));
    const floorMedian = Math.min(...block.map((row) => row.ros_vorp_p50 ?? row.ros_expected_vorp));
    base.push({
      ...anchor,
      player_id: surfacedId,
      display_name: `${anchor.display_name} (surfaced)`,
      ros_fair_rank: 900,
      ros_position_rank: 90,
      ros_expected_vorp: round(floorVorp - 6.25),
      ros_vorp_p50: round(floorMedian - 6),
      ros_expected_points: 31.5,
      ros_expected_games: 4.25,
      ros_uncertainty: anchor.ros_uncertainty,
      // No tier. The segmentation never saw him, and inventing one is what ADR-063 forbids.
      ros_tier: null,
      ...(behaviorAvailable ? fixtureBehaviorColumns(1450, 20, 1, 90) : UNAVAILABLE_BEHAVIOR),
      long_absence: false,
      weeks_since_last_game: 0,
      games_played_to_date: appearances,
      snap_share_last3: own.snap,
      target_share_last3: own.target,
      outside_tier_board: true,
      surface_reasons: ["sleeper_trending_add"],
      quality_flags: [],
    });
  }
  return base;
}

// --------------------------------------------------------------------------- signal layer

/**
 * How each player's role moves across the eight fixture weeks (ADR-091).
 *
 * Built against the states a card has to draw differently, not against a happy path:
 * a role that **rises** before the points do, one that **declines**, a latest game with **no
 * snap row** (the change is withheld, never reached back for), a latest week of **snaps and no
 * statistic**, a **bye**, **absences**, a surfaced player with **one appearance**, and a
 * player with **no usage record at all**. Everything else is steady with a little texture.
 */
type RoleProfile =
  | "steady"
  | "rising"
  | "declining"
  | "missing_snap"
  | "snaps_only"
  /** Snap share dead level, targets and air yards climbing: the board's lead reads flat (ADR-092). */
  | "targets_up";

const ROLE_PROFILES: Readonly<Record<string, RoleProfile>> = {
  // Each on a player the default block has playing through the cutoff, so the state is the
  // one his latest game actually shows — a decline assigned to a player absent since week 5
  // would never reach his card.
  "gsis:00-0000011": "rising",
  "gsis:00-0000012": "rising",
  "gsis:00-0000006": "declining",
  "gsis:00-0000005": "missing_snap",
  "gsis:00-0000015": "snaps_only",
  // ADR-092: the two states the Opportunity Board needed and no fixture held. A quarterback
  // whose pass attempts rise — the board's QB lead, in attempts rather than a share — and a
  // receiver whose snap share is flat while his targets and air yards climb, so the board's
  // one-metric reading ("no change") and the card's three rails visibly say different things.
  "gsis:00-0000018": "rising",
  "gsis:00-0000017": "targets_up",
};

/** No usage record is published for him: the card must say so rather than draw zeros. */
export const FIXTURE_NO_USAGE_PLAYER_ID = "gsis:00-0000010";

/** Base snap share per position, before a profile bends it. */
const BASE_SNAP: Readonly<Record<Position, number>> = {
  QB: 1,
  RB: 0.56,
  WR: 0.84,
  TE: 0.72,
  K: 0,
  DST: 0,
};

function roleCurve(profile: RoleProfile, week: number): number {
  // A multiplier on the base share. The rise and the decline both begin in week 6, so the
  // latest-vs-earlier reading has five quiet weeks to be measured against.
  if (profile === "rising" || profile === "targets_up") {
    return week < 6 ? 0.7 : week === 6 ? 1.1 : week === 7 ? 1.3 : 1.45;
  }
  if (profile === "declining") return week < 6 ? 1.1 : week === 6 ? 0.95 : week === 7 ? 0.85 : 0.7;
  return 1 - 0.02 * (week % 3);
}

/** The curve one metric follows. `targets_up` holds the snap share exactly level. */
function metricCurve(profile: RoleProfile, metric: RoleMetric, week: number): number {
  if (profile === "targets_up" && metric === "snap_share") return 1;
  return roleCurve(profile, week);
}

function shareValue(position: Position, metric: RoleMetric, curve: number): number | null {
  const base = BASE_SNAP[position];
  switch (metric) {
    case "snap_share":
      return round(Math.min(1, base * curve), 3);
    case "target_share":
      return position === "QB"
        ? 0
        : round(Math.min(0.45, (position === "RB" ? 0.09 : position === "TE" ? 0.15 : 0.21) * curve), 3);
    case "carry_share":
      return position === "RB" ? round(Math.min(0.9, 0.42 * curve), 3) : position === "QB" ? 0.18 : 0;
    case "air_yards_share":
      return position === "WR" || position === "TE"
        ? round(Math.min(0.6, (position === "WR" ? 0.27 : 0.14) * curve), 3)
        : 0;
    case "pass_attempts":
      return position === "QB" ? Math.round(33 * curve) : 0;
    case "carries":
      return position === "QB" ? Math.round(6 * curve) : position === "RB" ? Math.round(14 * curve) : 0;
  }
}

const ROLE_METRICS: readonly RoleMetric[] = [
  "snap_share",
  "target_share",
  "carry_share",
  "air_yards_share",
  "pass_attempts",
  "carries",
];

/** `role_change_v1`, restated over fixture weeks — latest appearance against the earlier mean. */
function fixtureChange(weeks: readonly UsageWeek[], metric: RoleMetric): RoleChange | null {
  const played = weeks.filter((week) => week.status === "played");
  const latest = played.at(-1);
  if (latest === undefined) return null;
  const value = (week: UsageWeek): number | null =>
    metric === "pass_attempts" ? week.pass_attempts : metric === "carries" ? week.carries : week[metric];
  const latestValue = value(latest);
  if (latestValue === null) return null;
  const earlier = played.slice(0, -1).map(value).filter((v): v is number => v !== null);
  const digits = metric.endsWith("_share") ? 3 : 2;
  const earlierValue = earlier.length === 0 ? null : round(earlier.reduce((a, b) => a + b, 0) / earlier.length, digits);
  const latestRounded = round(latestValue, digits);
  return {
    latest_week: latest.week,
    latest: latestRounded,
    earlier: earlierValue,
    earlier_games: earlier.length,
    change: earlierValue === null ? null : round(latestRounded - earlierValue, digits),
  };
}

/**
 * One usage record per published player, coherent with the default block's rest-of-season
 * row: the same appearances, and weekly PPR points that sum to its `points_to_date`.
 */
export function usageRecords(): PlayerUsageRecord[] {
  const defaults = new Map(
    rosTierRecords()
      .filter((row) => row.league_preset_id === "redraft-12" && row.scoring_preset === "PPR")
      .map((row) => [row.player_id, row]),
  );
  const players: { id: string; name: string; position: Position; team: string }[] = SEEDS.map(
    (seed) => ({ id: seed.id, name: seed.name, position: seed.position, team: seed.team }),
  );
  const anchor = [...defaults.values()].sort((a, b) => a.ros_fair_rank - b.ros_fair_rank)[0];
  if (anchor !== undefined) {
    players.push({
      id: `${anchor.player_id}-surfaced`,
      name: `${anchor.display_name} (surfaced)`,
      position: anchor.position,
      team: anchor.team ?? "ATL",
    });
  }

  const records: PlayerUsageRecord[] = [];
  for (const player of players) {
    if (player.id === FIXTURE_NO_USAGE_PLAYER_ID) continue;
    const ros = defaults.get(player.id) ?? null;
    const surfaced = player.id.endsWith("-surfaced");
    const absent = ros?.long_absence ?? false;
    const breakout = ros !== null && !ros.in_preseason_universe;
    const profile = ROLE_PROFILES[player.id] ?? "steady";
    const status = (week: number): UsageWeek["status"] => {
      if (surfaced) return week === 8 ? "played" : week === 4 ? "bye" : "did_not_play";
      if (breakout) return week >= 5 ? "played" : week === 4 ? "bye" : "did_not_play";
      if (absent) return week <= 5 ? "played" : "did_not_play";
      return "played";
    };
    const playedWeeks = [1, 2, 3, 4, 5, 6, 7, 8].filter((week) => status(week) === "played");
    const total = surfaced ? 11.4 : (ros?.points_to_date ?? 0);
    // Points follow the role with a lag of a week, which is the picture the rails exist for.
    const weights = playedWeeks.map((week) => Math.max(0.3, roleCurve(profile, week - 1)));
    const weightSum = weights.reduce((a, b) => a + b, 0) || 1;
    let assigned = 0;
    const weeks: UsageWeek[] = [1, 2, 3, 4, 5, 6, 7, 8].map((week) => {
      const state = status(week);
      if (state !== "played") {
        return {
          week,
          status: state,
          team: state === "bye" ? player.team : null,
          opponent: null,
          snap_share: null,
          target_share: null,
          carry_share: null,
          air_yards_share: null,
          targets: null,
          carries: null,
          pass_attempts: null,
          fantasy_points: null,
        };
      }
      const index = playedWeeks.indexOf(week);
      const last = index === playedWeeks.length - 1;
      const ppr = last ? round(total - assigned, 2) : round((total * (weights[index] ?? 1)) / weightSum, 2);
      assigned = round(assigned + ppr, 2);
      const snapsOnly = profile === "snaps_only" && week === 8;
      const noSnap = profile === "missing_snap" && week === 8;
      const shares = Object.fromEntries(
        ROLE_METRICS.map((metric) => [
          metric,
          shareValue(player.position, metric, surfaced ? 0.8 : metricCurve(profile, metric, week)),
        ]),
      ) as Record<RoleMetric, number | null>;
      return {
        week,
        status: "played",
        team: player.team,
        opponent: TEAM_OPPONENTS[player.team] ?? null,
        snap_share: noSnap ? null : shares.snap_share,
        target_share: snapsOnly ? 0 : shares.target_share,
        carry_share: snapsOnly ? 0 : shares.carry_share,
        air_yards_share: snapsOnly ? 0 : shares.air_yards_share,
        targets: snapsOnly ? 0 : Math.round((shares.target_share ?? 0) * 34),
        carries: snapsOnly ? 0 : shares.carries,
        pass_attempts: snapsOnly ? 0 : shares.pass_attempts,
        fantasy_points: snapsOnly
          ? { STD: 0, HALF: 0, PPR: 0 }
          : { STD: round(ppr * 0.86, 2), HALF: round(ppr * 0.93, 2), PPR: ppr },
      };
    });
    const sum = (preset: ScoringPreset): number =>
      round(weeks.reduce((acc, week) => acc + (week.fantasy_points?.[preset] ?? 0), 0), 2);
    const tdShare = (preset: ScoringPreset): number | null =>
      sum(preset) < 10 ? null : round(Math.min(0.62, 0.14 + (player.name.length % 7) * 0.05), 4);
    const dropbacks = player.position === "QB" ? playedWeeks.length * 35 : 0;
    records.push({
      schema_version: "1.1",
      build_id: FIXTURE_BUILD_ID,
      season: 2026,
      through_week: FIXTURE_THROUGH_WEEK,
      player_id: player.id,
      display_name: player.name,
      position: player.position,
      team: player.team,
      usage_rule_version: "usage_signals_v1",
      appearances: playedWeeks.length,
      weeks,
      role_changes: Object.fromEntries(
        ROLE_METRICS.map((metric) => [metric, fixtureChange(weeks, metric)]),
      ) as Record<RoleMetric, RoleChange | null>,
      fantasy_points_to_date: { STD: sum("STD"), HALF: sum("HALF"), PPR: sum("PPR") },
      touchdown_points_share: { STD: tdShare("STD"), HALF: tdShare("HALF"), PPR: tdShare("PPR") },
      dropbacks,
      pass_epa_per_dropback:
        dropbacks >= 20 ? round(player.team === "BUF" ? 0.21 : player.team === "CIN" ? -0.06 : 0.08, 3) : null,
    });
  }
  // ADR-103/104: a drive-breadth block per record, arithmetically consistent (the validator and
  // `verify:board` recompute it from the counts). Most clear the display minimums; the
  // surfaced row's single game does not, so the card's "too few" wording is drawn too.
  return records.map((record, index) => ({ ...record, drive_breadth: fixtureBreadth(record, index) }));
}

const BREADTH_METRIC: Readonly<Record<string, DriveBreadth["metric"]>> = {
  QB: "designed_runs",
  RB: "backfield",
  WR: "targets",
  TE: "open_field_targets",
};

const FIXTURE_DRIVES_PER_GAME = 11;

/**
 * ADR-104's block for one record: a rail entry per played week and the window over the latest
 * four, every number consistent with its own counts the way the build's are (the validator and
 * `verify:board` recompute them). Shares vary by player and week so the rail has a shape.
 */
export function fixtureBreadth(record: PlayerUsageRecord, index: number): DriveBreadth | null {
  const metric = BREADTH_METRIC[record.position];
  if (metric === undefined) return null;
  const perGame = record.position === "QB" ? 3 : record.position === "TE" ? 4 : 6;
  const games = record.weeks
    .filter((week) => week.status === "played")
    .map((week) => {
      const reached = Math.min(perGame, FIXTURE_DRIVES_PER_GAME, perGame - ((index + week.week) % 3));
      const expected = Math.max(
        1,
        Math.min(perGame, Math.round((perGame * 0.9 - ((index % 5) - 2) * 0.4) * 1000) / 1000),
      );
      return { week: week.week, reached, expected };
    });
  const share = (numerator: number, denominator: number): number | null =>
    denominator === 0 ? null : Math.round((1000 * numerator) / denominator) / 1000;
  const window = games.slice(-4);
  const appearances = window.length;
  const drives = appearances * FIXTURE_DRIVES_PER_GAME;
  const opportunities = appearances * perGame;
  const reached = window.reduce((sum, game) => sum + game.reached, 0);
  const expected = Math.round(window.reduce((sum, game) => sum + game.expected, 0) * 1000) / 1000;
  const displayable = appearances >= 3 && drives >= 20 && opportunities >= 6;
  const latest = games.at(-1);
  const earlier = games.slice(0, -1);
  const latestShare = latest === undefined ? null : share(latest.reached, FIXTURE_DRIVES_PER_GAME);
  const earlierShare =
    earlier.length === 0
      ? null
      : share(
          earlier.reduce((sum, game) => sum + game.reached, 0),
          earlier.length * FIXTURE_DRIVES_PER_GAME,
        );
  return {
    method_version: "drive_breadth_v2",
    metric,
    window_rule: 4,
    appearances,
    first_week: window[0]?.week ?? null,
    last_week: window.at(-1)?.week ?? null,
    eligible_drives: drives,
    reached_drives: reached,
    expected_drives: expected,
    opportunities,
    breadth_gap_pp: drives === 0 ? null : Math.round((1000 * (reached - expected)) / drives) / 10,
    displayable,
    withheld_reason: displayable
      ? null
      : appearances < 3
        ? "too_few_appearances"
        : drives < 20
          ? "too_few_eligible_drives"
          : "too_few_opportunities",
    compares_with_random: record.position !== "QB",
    weeks: games.map((game) => ({
      week: game.week,
      eligible_drives: FIXTURE_DRIVES_PER_GAME,
      reached_drives: game.reached,
      drive_share: share(game.reached, FIXTURE_DRIVES_PER_GAME),
      expected_share: share(game.expected, FIXTURE_DRIVES_PER_GAME),
    })),
    change:
      latest === undefined || latestShare === null
        ? null
        : {
            latest_week: latest.week,
            latest: latestShare,
            earlier: earlierShare,
            earlier_games: earlier.length,
            change: earlierShare === null ? null : Math.round(1000 * (latestShare - earlierShare)) / 1000,
          },
  };
}

/** Each position's displayed quartiles in the fixture, as the build publishes them. */
export function fixtureBreadthReference(): NonNullable<NonNullable<RosSignalMetadata["drive_breadth"]>["position_reference"]> {
  const byPosition = new Map<string, number[]>();
  for (const record of usageRecords()) {
    const block = record.drive_breadth;
    if (block?.displayable === true && block.breadth_gap_pp !== null) {
      byPosition.set(record.position, [...(byPosition.get(record.position) ?? []), block.breadth_gap_pp]);
    }
  }
  const at = (values: number[], q: number): number => {
    const sorted = [...values].sort((a, b) => a - b);
    return Math.round(10 * (sorted[Math.min(sorted.length - 1, Math.floor(q * (sorted.length - 1) + 0.5))] ?? 0)) / 10;
  };
  const reference: Record<string, { players: number; p25: number; p50: number; p75: number } | null> = {};
  for (const position of ["QB", "RB", "WR", "TE"]) {
    const values = byPosition.get(position) ?? [];
    reference[position] = values.length < 2 ? null : { players: values.length, p25: at(values, 0.25), p50: at(values, 0.5), p75: at(values, 0.75) };
  }
  return reference;

}

/** Week-9 opponents, so each usage week names someone and the next game agrees. */
const TEAM_OPPONENTS: Readonly<Record<string, string>> = {
  ATL: "DET",
  DET: "ATL",
  CIN: "BUF",
  BUF: "CIN",
  LAR: "BAL",
  BAL: "LAR",
  LAC: "KC",
  KC: "LAC",
  PHI: "SF",
  SF: "PHI",
  ARI: "WAS",
  WAS: "ARI",
};

/**
 * Each team's next game (ADR-091), with every state the matchup block draws: a favourite and
 * its underdog, a pick'em, a neutral site, an unposted line, and two teams on bye next week
 * whose next game is further out. WAS publishes no record at all: a team whose next game the
 * build could not name is a sentence on the card, never an empty panel.
 */
export function teamMatchupRecords(): TeamMatchupRecord[] {
  const games: {
    home: string;
    away: string;
    week: number;
    kickoff: string;
    spread: number | null;
    total: number | null;
    neutral?: boolean;
  }[] = [
    { home: "DET", away: "ATL", week: 9, kickoff: "2026-11-08T18:00:00Z", spread: 3.5, total: 51.5 },
    { home: "BUF", away: "CIN", week: 9, kickoff: "2026-11-08T21:25:00Z", spread: -2.5, total: 48.5 },
    { home: "BAL", away: "LAR", week: 9, kickoff: "2026-11-08T18:00:00Z", spread: 0, total: 44.5, neutral: true },
    { home: "KC", away: "LAC", week: 9, kickoff: "2026-11-09T01:20:00Z", spread: 6, total: 45.5 },
    { home: "PHI", away: "SF", week: 10, kickoff: "2026-11-15T18:00:00Z", spread: null, total: null },
    { home: "ARI", away: "WAS", week: 9, kickoff: "2026-11-08T21:05:00Z", spread: null, total: null },
  ];
  const records: TeamMatchupRecord[] = [];
  for (const game of games) {
    for (const side of ["home", "away"] as const) {
      const team = side === "home" ? game.home : game.away;
      if (team === "WAS") continue;
      const margin = game.spread === null ? null : side === "home" ? game.spread : -game.spread + 0;
      const lined = game.total !== null && margin !== null;
      records.push({
        schema_version: "1.0",
        build_id: FIXTURE_BUILD_ID,
        season: 2026,
        through_week: FIXTURE_THROUGH_WEEK,
        team,
        matchup_rule_version: "next_game_v1",
        game_id: `2026_${String(game.week).padStart(2, "0")}_${game.away}_${game.home}`,
        week: game.week,
        kickoff_utc: game.kickoff,
        opponent: side === "home" ? game.away : game.home,
        home_away: side,
        neutral_site: game.neutral === true,
        team_rest_days: game.week === 10 ? 14 : 7,
        opponent_rest_days: game.week === 10 ? 14 : 7,
        roof: team === "DET" || team === "ATL" ? "dome" : "outdoors",
        total_line: game.total,
        team_expected_margin: margin === 0 ? 0 : margin,
        implied_team_points:
          lined && game.total !== null && margin !== null ? round((game.total + margin) / 2, 2) : null,
        implied_opponent_points:
          lined && game.total !== null && margin !== null ? round((game.total - margin) / 2, 2) : null,
        upcoming_bye_weeks: game.week === 10 ? [9] : team === "BUF" ? [12] : [],
        lines_source_id: lined ? "nflreadpy" : null,
        lines_retrieved_at_utc: lined ? "2026-11-03T12:00:00Z" : null,
      });
    }
  }
  return records.sort((a, b) => a.team.localeCompare(b.team));
}

// ------------------------------------------------------------------ the weekly layer (ADR-096)

/**
 * Week 9 as the start/sit tab sees it. Built to carry every case the tab must get right:
 *
 * | player            | case                                                                |
 * |-------------------|---------------------------------------------------------------------|
 * | Jahmyr Cook (RB)  | the steady back: a higher median and a **narrow** range             |
 * | Puka Nightingale  | the boom-bust receiver: a lower median and a **wide** range — so    |
 * |                   | against Cook there is a flip point, which is the tab's whole point  |
 * | Joe Burrow + Ja'Marr Swift | CIN teammates, QB and WR: the measured same-game correlation |
 * | Amon-Ra Bright    | Questionable on the week-9 report, with a practice line             |
 * | James Cook III    | Doubtful                                                            |
 * | Rashee Kirk       | Out: listed, and left out of any verdict                            |
 * | Jalen Marsh, Deebo Gray | PHI and SF are on bye in week 9                               |
 * | Zach Ertz, Jaylin Lane  | WAS plays, no line is posted: `lines_pending`, no distribution  |
 */
const WEEKLY_TARGET_WEEK = FIXTURE_THROUGH_WEEK + 1;

const WEEKLY_SHAPES: Readonly<Record<string, readonly number[]>> = {
  standard: [0.25, 0.38, 0.65, 1, 1.42, 1.85, 2.15],
  qb: [0.45, 0.56, 0.77, 1, 1.24, 1.48, 1.64],
  steady: [0.52, 0.62, 0.8, 1, 1.2, 1.4, 1.52],
  boom: [0.08, 0.18, 0.48, 1, 1.62, 2.25, 2.7],
};

const WEEKLY_PLAN: Readonly<
  Record<string, { readonly median: number; readonly shape: keyof typeof WEEKLY_SHAPES }>
> = {
  "gsis:00-0000001": { median: 17.8, shape: "standard" },
  "gsis:00-0000002": { median: 16.4, shape: "standard" },
  "gsis:00-0000003": { median: 15.1, shape: "standard" },
  "gsis:00-0000011": { median: 13.6, shape: "steady" },
  "gsis:00-0000012": { median: 12.9, shape: "boom" },
  "gsis:00-0000013": { median: 11.2, shape: "standard" },
  "gsis:00-0000004": { median: 9.4, shape: "standard" },
  "gsis:00-0000005": { median: 10.8, shape: "standard" },
  "gsis:00-0000014": { median: 9.9, shape: "standard" },
  "gsis:00-0000015": { median: 8.6, shape: "boom" },
  "gsis:00-0000006": { median: 8.2, shape: "standard" },
  "gsis:00-0000016": { median: 7.1, shape: "standard" },
  "gsis:00-0000007": { median: 6.3, shape: "standard" },
  "gsis:00-0000017": { median: 7.7, shape: "standard" },
  "gsis:00-0000008": { median: 22.6, shape: "qb" },
  "gsis:00-0000018": { median: 15.8, shape: "qb" },
  "gsis:00-0000009": { median: 18.1, shape: "qb" },
  "gsis:00-0000010": { median: 3.4, shape: "boom" },
};

const WEEKLY_INJURIES: Readonly<Record<string, WeeklyProjectionRecord["injury"]>> = {
  "gsis:00-0000002": {
    week: WEEKLY_TARGET_WEEK,
    designation: "Questionable",
    practice_status: "Limited Participation in Practice",
    primary_injury: "Hamstring",
  },
  "gsis:00-0000013": {
    week: WEEKLY_TARGET_WEEK,
    designation: "Doubtful",
    practice_status: "Did Not Participate In Practice",
    primary_injury: "Ankle",
  },
  "gsis:00-0000017": {
    week: WEEKLY_TARGET_WEEK,
    designation: "Out",
    practice_status: "Did Not Participate In Practice",
    primary_injury: "Knee",
  },
};

const WEEKLY_BASELINES: Readonly<Record<string, number>> = { QB: 13.2, RB: 7.1, WR: 6.8, TE: 4.3 };
const WEEKLY_PRESET_FACTOR: Readonly<Record<ScoringPreset, number>> = { STD: 0.78, HALF: 0.89, PPR: 1 };
const WEEKLY_OPPONENT_RANK: Readonly<Record<string, number>> = {
  ATL: 7,
  DET: 22,
  CIN: 3,
  BUF: 18,
  LAR: 12,
  BAL: 25,
  LAC: 30,
  KC: 9,
  ARI: 1,
  WAS: 15,
};

/**
 * The weekly layer's shapes. `normal`: every lined game from the schedule except LAC @ KC, whose
 * lines the build retained from an earlier pregame reading (weekly contract 1.2), and WAS @ ARI
 * with none. `friday`: a healthy build read on Friday after a Thursday game (LAR @ BAL, kicked off
 * with its lines and pregame distribution); every other game from the schedule. `outage`: the
 * 2026-11-06 failure — the same Friday build from a schedule whose every unplayed game had lost
 * its lines, with nothing retained: every upcoming game is `lines_pending`.
 */
export type WeeklyFixtureMode = "normal" | "friday" | "outage";

/** When the fixture build read the schedule's lines, and when LAC @ KC's retained lines were seen. */
const WEEKLY_SCHEDULE_READ = "2026-11-03T12:00:00Z";
const WEEKLY_RETAINED_AT = "2026-11-02T22:53:00Z";
/** The outage's Thursday kickoff (Thu 8:15 PM ET). */
export const WEEKLY_THURSDAY_KICKOFF = "2026-11-06T01:15:00Z";

/** The week-9 game each team plays, from the same list `teamMatchupRecords` draws. */
function weeklyGame(team: string, mode: WeeklyFixtureMode = "normal"): WeeklyProjectionRecord["game"] {
  const games: Readonly<Record<string, { home: string; away: string; kickoff: string; spread: number | null; total: number | null; neutral?: boolean }>> = {
    ATL: { home: "DET", away: "ATL", kickoff: "2026-11-08T18:00:00Z", spread: 3.5, total: 51.5 },
    DET: { home: "DET", away: "ATL", kickoff: "2026-11-08T18:00:00Z", spread: 3.5, total: 51.5 },
    CIN: { home: "BUF", away: "CIN", kickoff: "2026-11-08T21:25:00Z", spread: -2.5, total: 48.5 },
    BUF: { home: "BUF", away: "CIN", kickoff: "2026-11-08T21:25:00Z", spread: -2.5, total: 48.5 },
    LAR: { home: "BAL", away: "LAR", kickoff: "2026-11-08T18:00:00Z", spread: 0, total: 44.5, neutral: true },
    BAL: { home: "BAL", away: "LAR", kickoff: "2026-11-08T18:00:00Z", spread: 0, total: 44.5, neutral: true },
    KC: { home: "KC", away: "LAC", kickoff: "2026-11-09T01:20:00Z", spread: 6, total: 45.5 },
    LAC: { home: "KC", away: "LAC", kickoff: "2026-11-09T01:20:00Z", spread: 6, total: 45.5 },
    ARI: { home: "ARI", away: "WAS", kickoff: "2026-11-08T21:05:00Z", spread: null, total: null },
    WAS: { home: "ARI", away: "WAS", kickoff: "2026-11-08T21:05:00Z", spread: null, total: null },
  };
  const listed = games[team];
  if (listed === undefined) return null;
  const thursday = listed.home === "BAL";
  // On Friday LAR @ BAL is Thursday's game; in the outage only it kept its lines.
  const game =
    mode === "normal"
      ? listed
      : thursday
        ? { ...listed, kickoff: WEEKLY_THURSDAY_KICKOFF }
        : mode === "outage"
          ? { ...listed, spread: null, total: null }
          : listed;
  const home = game.home === team;
  const margin = game.spread === null ? null : home ? game.spread : -game.spread + 0;
  const points = margin === null || game.total === null ? null : round((game.total + margin) / 2, 2);
  const lined = game.total !== null && margin !== null;
  const retained = lined && mode === "normal" && game.home === "KC";
  return {
    game_id: `2026_${String(WEEKLY_TARGET_WEEK).padStart(2, "0")}_${game.away}_${game.home}`,
    opponent: home ? game.away : game.home,
    home_away: home ? "home" : "away",
    neutral_site: game.neutral === true,
    kickoff_utc: game.kickoff,
    roof: team === "DET" || team === "ATL" ? "dome" : "outdoors",
    total_line: game.total,
    team_margin: margin,
    team_points: points,
    line_source: lined ? (retained ? "retained" : "schedule") : null,
    lines_observed_at_utc: lined ? (retained ? WEEKLY_RETAINED_AT : WEEKLY_SCHEDULE_READ) : null,
  };
}

export function weeklyProjectionRecords(mode: WeeklyFixtureMode = "normal"): WeeklyProjectionRecord[] {
  const records: WeeklyProjectionRecord[] = [];
  for (const scoring of SCORING) {
    for (const seed of SEEDS) {
      const plan = WEEKLY_PLAN[seed.id];
      if (plan === undefined) continue;
      const game = weeklyGame(seed.team, mode);
      const bye = game === null;
      const pending = game !== null && (game.total_line === null || game.team_margin === null);
      const kicked = game?.kickoff_utc === WEEKLY_THURSDAY_KICKOFF;
      const factor = WEEKLY_PRESET_FACTOR[scoring];
      const median = round(plan.median * (seed.position === "QB" ? 1 : factor), 2);
      const shape = WEEKLY_SHAPES[plan.shape] ?? [];
      const values = shape.map((multiple) => round(median * multiple, 2));
      const keys = ["q05", "q10", "q25", "q50", "q75", "q90", "q95"] as const;
      const quantiles = Object.fromEntries(keys.map((key, index) => [key, values[index] ?? 0])) as Record<
        (typeof keys)[number],
        number
      >;
      // An additive account of the median, the way the model publishes one: a position
      // baseline, seven family contributions, a calibration shift, and whatever rounding moved.
      const baseline = round(WEEKLY_BASELINES[seed.position] ?? 6, 2);
      const calibration = -0.18;
      const rest = median - baseline - calibration;
      const weights =
        seed.id === "gsis:00-0000012"
          ? { form: 0.15, role: 0.35, availability: 0.02, offense: 0.08, game: 0.3, opponent: 0.18, prior: -0.08 }
          : seed.id === "gsis:00-0000011"
            ? { form: 0.3, role: 0.42, availability: 0.05, offense: 0.06, game: 0.05, opponent: -0.03, prior: 0.15 }
            : { form: 0.28, role: 0.32, availability: 0.04, offense: 0.08, game: 0.12, opponent: 0.06, prior: 0.1 };
      const families = {
        form: round(rest * weights.form, 2),
        role: round(rest * weights.role, 2),
        availability: round(rest * weights.availability, 2),
        offense: round(rest * weights.offense, 2),
        game: round(rest * weights.game, 2),
        opponent: round(rest * weights.opponent, 2),
        prior: round(rest * weights.prior, 2),
      };
      const sum = baseline + calibration + Object.values(families).reduce((a, b) => a + b, 0);
      const opponent = game === null ? null : game.opponent;
      const rank = opponent === null ? null : (WEEKLY_OPPONENT_RANK[opponent] ?? 16);
      records.push({
        schema_version: "1.2",
        build_id: FIXTURE_BUILD_ID,
        season: 2026,
        through_week: FIXTURE_THROUGH_WEEK,
        target_week: WEEKLY_TARGET_WEEK,
        player_id: seed.id,
        display_name: seed.name,
        position: seed.position,
        team: seed.team,
        scoring_preset: scoring,
        model_version: "weekly-startsit-v1",
        // A game with no posted line is stated, not projected (ADR-096): the WAS-ARI game.
        game_state: bye ? "bye" : pending ? "lines_pending" : kicked ? "kicked_off" : "upcoming",
        game,
        quantiles: bye || pending ? null : quantiles,
        drivers:
          bye || pending
            ? null
            : { baseline, ...families, calibration, rearrangement: round(median - sum, 2) },
        opponent:
          opponent === null
            ? null
            : {
                defense: opponent,
                allowed_ppg: round(20 + (33 - (rank ?? 16)) * 0.4, 2),
                league_ppg: 26.6,
                index: round((20 + (33 - (rank ?? 16)) * 0.4) / 26.6, 3),
                rank,
                defenses: 32,
                games: 8,
              },
        explanation: bye || pending ? null : weeklyExplanation(seed.id, seed.team, quantiles),
        injury: WEEKLY_INJURIES[seed.id] ?? null,
      });
    }
  }
  return records;
}

/**
 * Typical-week accounts (ADR-099) that close exactly on the published quantiles, as the
 * build's do: the terms are a deterministic split, `typical` is the quantile minus them, and
 * `rearrangement` absorbs rounding. Two seeds carry a boom story — a weak, depleted defence
 * at the ceiling — and the BUF players a windy, wet week the model does not read.
 */
function weeklyExplanation(
  playerId: string,
  team: string,
  quantiles: Readonly<Record<"q05" | "q10" | "q25" | "q50" | "q75" | "q90" | "q95", number>>,
): WeeklyProjectionRecord["explanation"] {
  const boom = playerId === "gsis:00-0000012" || playerId === "gsis:00-0000015";
  const game = weeklyGame(team);
  const home = game?.home_away === "home" ? 0.18 : -0.16;
  const scale = { q10: 0.45, q50: 1, q90: 1.9 } as const;
  const account = (key: "q10" | "q50" | "q90"): WeeklyAccount => {
    const k = scale[key];
    const terms = {
      lines: round((boom ? 0.9 : team === "KC" ? -0.7 : 0.35) * k, 2),
      home: round(home * k, 2),
      rest: round((team === "CIN" ? -0.12 : 0) * k, 2),
      roof: round((team === "DET" || team === "ATL" ? 0.31 : 0) * k, 2),
      opponent: round((boom ? 1.4 : team === "LAC" ? -0.9 : 0.25) * k, 2),
    };
    const sum = Object.values(terms).reduce((a, b) => a + b, 0);
    const typical = round(quantiles[key] - sum - (key === "q90" && boom ? 0.04 : 0), 2);
    return {
      typical,
      terms,
      calibration: 0,
      rearrangement: round(quantiles[key] - typical - sum, 2),
    };
  };
  return { q10: account("q10"), q50: account("q50"), q90: account("q90") };
}

const CONTEXT_VENUES: Readonly<Record<string, WeeklyGameContextRecord["venue"]>> = {
  DET: { venue_id: "det-ford-field", name: "Ford Field", country: "US", roof_type: "dome", latitude: 42.34, longitude: -83.0456 },
  BUF: { venue_id: "buf-highmark-2026", name: "Highmark Stadium", country: "US", roof_type: "open", latitude: 42.7738, longitude: -78.787 },
  BAL: { venue_id: "lon-tottenham", name: "Tottenham Hotspur Stadium", country: "GB", roof_type: "open", latitude: 51.6043, longitude: -0.0665 },
  KC: { venue_id: "kc-arrowhead", name: "GEHA Field at Arrowhead Stadium", country: "US", roof_type: "open", latitude: 39.0489, longitude: -94.4839 },
  ARI: { venue_id: "ari-state-farm", name: "State Farm Stadium", country: "US", roof_type: "retractable", latitude: 33.5276, longitude: -112.2626 },
};

function contextListed(team: string): WeeklyGameContextRecord["lineup"]["listed"] {
  const entry = (
    slot: string,
    name: string,
    position: string,
    group: "OL" | "QB" | "CB" | "S" | "DL" | "SKILL",
    rank: number | null,
    designation: "Out" | "Doubtful" | "Questionable",
    targets: number | null = null,
  ): WeeklyGameContextRecord["lineup"]["listed"][number] => ({
    player_id: `gsis:fx-${team}-${slot}`,
    name,
    position,
    role: rank === null ? "skill" : `${group}${String(rank)}`,
    group,
    starter_rank: rank,
    snap_share: rank === null ? null : 0.97,
    target_share: targets,
    carry_share: targets === null ? null : 0,
    designation,
    practice_status: "Did Not Participate In Practice",
    primary_injury: "Ankle",
  });
  switch (team) {
    case "BUF":
      return [entry("OL2", "Ross Fixture", "G", "OL", 2, "Out"), entry("OL4", "Dane Fixture", "T", "OL", 4, "Questionable")];
    case "CIN":
      return [entry("CB1", "Cam Fixture", "CB", "CB", 1, "Out"), entry("S2", "Sal Fixture", "S", "S", 2, "Questionable")];
    case "KC":
      return [entry("WR9", "Rex Fixture", "WR", "SKILL", null, "Out", 0.21)];
    default:
      return [];
  }
}

export function weeklyContextRecords(mode: WeeklyFixtureMode = "normal"): WeeklyGameContextRecord[] {
  const teams = ["ATL", "DET", "CIN", "BUF", "LAR", "BAL", "KC", "LAC", "ARI", "WAS"];
  const records: WeeklyGameContextRecord[] = [];
  for (const team of teams) {
    const game = weeklyGame(team, mode);
    if (game === null) continue;
    const host = game.home_away === "home" ? team : game.opponent;
    const venue = CONTEXT_VENUES[host] ?? null;
    const roofType = venue?.roof_type ?? null;
    const windy = host === "BUF";
    const status: WeeklyGameContextRecord["weather"]["status"] =
      roofType === "dome" ? "indoors" : roofType === "retractable" ? "roof_unknown" : venue === null ? "no_venue" : "ok";
    const numbers = status === "ok" || status === "roof_unknown";
    const provider = venue === null ? null : venue.country === "US" ? "nws" : "open_meteo";
    const listed = contextListed(team);
    records.push({
      schema_version: "1.1",
      build_id: FIXTURE_BUILD_ID,
      season: 2026,
      through_week: FIXTURE_THROUGH_WEEK,
      target_week: WEEKLY_TARGET_WEEK,
      team,
      game_id: game.game_id,
      opponent: game.opponent,
      home_away: game.home_away,
      neutral_site: game.neutral_site,
      kickoff_utc: game.kickoff_utc,
      context_rule_version: "weekly_gameday_context_v1",
      venue,
      roof: { recorded: game.roof, model_indoors: game.roof === "dome" ? 1 : 0, assumed_from_last_home_game: false },
      weather: {
        status,
        provider: numbers ? provider : null,
        wind_mph: numbers ? (windy ? 18 : 7) : null,
        gust_mph: numbers ? (windy ? 29 : 11) : null,
        temp_f: numbers ? (windy ? 37 : 63) : null,
        precip_probability: numbers ? (windy ? 70 : 10) : null,
        precip_in: numbers ? (windy ? 0.12 : 0) : null,
        short_forecast: numbers && provider === "nws" ? (windy ? "Rain And Breezy" : "Mostly Sunny") : null,
        valid_from_utc: numbers ? game.kickoff_utc : null,
        valid_to_utc: numbers && game.kickoff_utc !== null ? new Date(Date.parse(game.kickoff_utc) + 3600_000).toISOString().replace(".000Z", "Z") : null,
        provider_updated_utc: numbers ? "2026-11-03T10:14:00+00:00" : null,
        retrieved_at_utc: venue === null ? null : "2026-11-03T11:00:00Z",
      },
      lineup: { report_available: true, report_final: listed.length > 0 || team !== "WAS", listed },
      typical: {
        games: 8,
        total_line: 46.2,
        team_margin: team === "KC" ? 3.1 : 0.4,
        team_points: team === "KC" ? 24.65 : 23.3,
        home_share: 0.5,
        indoors_share: team === "DET" || team === "ATL" ? 0.625 : 0.25,
      },
      this_week: {
        total_line: game.total_line,
        team_margin: game.team_margin,
        team_points: game.team_points,
        is_home: game.neutral_site ? 0 : game.home_away === "home" ? 1 : 0,
        rest_advantage: team === "CIN" ? -3 : team === "BUF" ? 3 : 0,
        indoors: game.roof === "dome" ? 1 : 0,
        line_source: game.line_source ?? null,
        lines_observed_at_utc: game.lines_observed_at_utc ?? null,
      },
    });
  }
  return records;
}

export function weeklyContextEnvelope(mode: WeeklyFixtureMode = "normal"): ArtifactEnvelope<WeeklyGameContextRecord> {
  return envelope("weekly_context", "weekly_game_context", weeklyContextRecords(mode));
}

export function weeklyProjectionEnvelope(mode: WeeklyFixtureMode = "normal"): ArtifactEnvelope<WeeklyProjectionRecord> {
  return envelope("weekly_projections", "weekly_projection", weeklyProjectionRecords(mode));
}

/**
 * `ros_build_metadata.weekly` for a mode: the counts its records carry and its line provenance
 * (`pregame_line_reuse_v1`, weekly contract 1.2).
 */
export function weeklyMetadata(mode: WeeklyFixtureMode = "normal"): RosWeeklyMetadata {
  const records = weeklyProjectionRecords(mode);
  const count = (state: WeeklyProjectionRecord["game_state"]): number => records.filter((record) => record.game_state === state).length;
  const games = new Map<string, WeeklyProjectionRecord["game"]>();
  for (const record of records) if (record.game !== null) games.set(record.game.game_id, record.game);
  const lined = [...games.values()].filter((game) => game?.line_source != null);
  const retained = lined.filter((game) => game?.line_source === "retained");
  return {
    ...FIXTURE_WEEKLY,
    records: records.length,
    upcoming: count("upcoming"),
    kicked_off: count("kicked_off"),
    bye: count("bye"),
    lines_pending: count("lines_pending"),
    unmodelled: count("unmodelled"),
    lines: {
      rule_version: "pregame_line_reuse_v1",
      max_age_hours: 48,
      target_games: games.size,
      from_schedule: lined.length - retained.length,
      from_retained: retained.length,
      unlined: games.size - lined.length,
      unlined_game_ids: [...games.keys()].filter((id) => games.get(id)?.line_source == null).sort(),
      retained: retained.map((game) => ({ game_id: game?.game_id ?? "", observed_at_utc: game?.lines_observed_at_utc ?? "" })),
      schedule_retrieved_at_utc: WEEKLY_SCHEDULE_READ,
    },
  };
}

/** The metadata block, with the measurements production published for 2017-2025. */
export const FIXTURE_WEEKLY: RosWeeklyMetadata = {
  model_version: "weekly-startsit-v1",
  candidate_version: "wc1_quantile_gbm_conformal_v1",
  configuration_hash: "692c1886548cde7f",
  training_seasons: [2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025],
  fitted_at_utc: FIXTURE_GENERATED_AT,
  through_week: FIXTURE_THROUGH_WEEK,
  target_week: WEEKLY_TARGET_WEEK,
  records: 54,
  upcoming: 39,
  kicked_off: 0,
  bye: 6,
  lines_pending: 9,
  unmodelled: 0,
  // Weekly contract 1.2's provenance, as `weeklyMetadata("normal")` derives it from the records.
  lines: {
    rule_version: "pregame_line_reuse_v1",
    max_age_hours: 48,
    target_games: 5,
    from_schedule: 3,
    from_retained: 1,
    unlined: 1,
    unlined_game_ids: ["2026_09_WAS_ARI"],
    retained: [{ game_id: "2026_09_LAC_KC", observed_at_utc: "2026-11-02T22:53:00Z" }],
    schedule_retrieved_at_utc: "2026-11-03T12:00:00Z",
  },
  quantile_levels: [0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95],
  distribution_rule: {
    version: "quantile_distribution_v1",
    tail_lower_factor: 1,
    tail_upper_factor: 2,
    grid_points: 200,
  },
  families: {
    form: "Recent production",
    role: "Role and volume",
    availability: "Availability",
    offense: "His offence",
    game: "Game environment",
    opponent: "Opponent",
    prior: "Track record",
  },
  margin: {
    STD: { position_variance: { QB: 48.6, RB: 47.1, WR: 52.2, TE: 38.0 }, lineup_variance: 373.7, margin_sd_by_slot: { QB: 26.7, RB: 26.92, WR: 27.1, TE: 27.35 }, starter_rows: 7980 },
    HALF: { position_variance: { QB: 55.8, RB: 55.4, WR: 61.9, TE: 45.3 }, lineup_variance: 448.9, margin_sd_by_slot: { QB: 29.0, RB: 29.1, WR: 28.9, TE: 29.2 }, starter_rows: 7980 },
    PPR: { position_variance: { QB: 63.68, RB: 64.51, WR: 72.66, TE: 52.9 }, lineup_variance: 528.1, margin_sd_by_slot: { QB: 31.5, RB: 31.49, WR: 31.36, TE: 31.67 }, starter_rows: 7980 },
  },
  correlation: {
    method: "spearman of PIT values -> 2 sin(pi r / 6)",
    pairs: {
      "opponents:any": { pairs: 11017, spearman: 0.0273, rho: 0.0286 },
      "teammates:QB-RB": { pairs: 1214, spearman: 0.0048, rho: 0.005 },
      "teammates:QB-TE": { pairs: 564, spearman: 0.2554, rho: 0.2667 },
      "teammates:QB-WR": { pairs: 1337, spearman: 0.306, rho: 0.3191 },
      "teammates:RB-RB": { pairs: 417, spearman: -0.0936, rho: -0.098 },
      "teammates:RB-WR": { pairs: 2940, spearman: -0.0208, rho: -0.0218 },
      "teammates:WR-WR": { pairs: 819, spearman: 0.0386, rho: 0.0405 },
    },
  },
  startable: {
    "redraft-10": { STD: { QB: 16.9, RB: 9.1, WR: 8.2, TE: 7.9 }, HALF: { QB: 18.3, RB: 10.3, WR: 9.8, TE: 9.5 }, PPR: { QB: 19.74, RB: 11.54, WR: 11.44, TE: 11.17 } },
    "redraft-12": { STD: { QB: 15.6, RB: 7.6, WR: 7.0, TE: 6.6 }, HALF: { QB: 17.0, RB: 8.7, WR: 8.4, TE: 8.2 }, PPR: { QB: 18.36, RB: 9.88, WR: 9.87, TE: 9.79 } },
    "redraft-14": { STD: { QB: 14.4, RB: 6.4, WR: 5.9, TE: 5.6 }, HALF: { QB: 15.7, RB: 7.5, WR: 7.1, TE: 7.0 }, PPR: { QB: 17.05, RB: 8.54, WR: 8.43, TE: 8.55 } },
  },
  injury_base_rates: {
    Questionable: { reports: 3350, appeared: 2512, appearance_rate: 0.75 },
    Doubtful: { reports: 420, appeared: 13, appearance_rate: 0.031 },
    Out: { reports: 2700, appeared: 2, appearance_rate: 0.0007 },
    _rule: {
      version: "designation_appearance_rate_v1",
      seasons: [2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025],
      definition: "Among QB/RB/WR/TE players the official report designated for a regular-season game, the share who then appeared in it.",
    },
  },
  evaluation: {
    development_verdict: true,
    holdout_verdict: true,
    holdout_season: 2025,
    holdout_pairs: 165600,
    holdout_pair_accuracy: 0.6656,
    holdout_pair_brier: 0.2072,
    holdout_coverage_80: 0.8037,
    holdout_coverage_50: 0.5134,
    best_baseline_pair_accuracy: 0.6454,
    calibration: [
      { low: 0.5, high: 0.55, pairs: 30146, predicted: 0.525, observed: 0.524 },
      { low: 0.55, high: 0.6, pairs: 29192, predicted: 0.575, observed: 0.575 },
      { low: 0.6, high: 0.65, pairs: 26338, predicted: 0.624, observed: 0.625 },
      { low: 0.65, high: 0.7, pairs: 22656, predicted: 0.674, observed: 0.675 },
      { low: 0.7, high: 0.75, pairs: 19207, predicted: 0.724, observed: 0.728 },
      { low: 0.75, high: 0.8, pairs: 14704, predicted: 0.774, observed: 0.782 },
      { low: 0.8, high: 0.85, pairs: 11146, predicted: 0.824, observed: 0.843 },
      { low: 0.85, high: 0.9, pairs: 7434, predicted: 0.873, observed: 0.888 },
      { low: 0.9, high: 0.95, pairs: 3976, predicted: 0.921, observed: 0.937 },
      { low: 0.95, high: 1, pairs: 801, predicted: 0.964, observed: 0.95 },
    ],
  },
  injuries_retrieved_at_utc: "2026-11-06T12:00:00Z",
  statement:
    "Next-game fantasy points given that he plays, from weekly-startsit-v1: his role, form and track record through the cutoff, his offence, the opposing defence's allowed points, and the game's sportsbook total and spread. It reads no injury report; the league's report is printed beside it instead. No draft or rest-of-season number reads this model.",
};

export function usageEnvelope(): ArtifactEnvelope<PlayerUsageRecord> {
  return envelope("player_usage", "player_usage", usageRecords());
}

export function teamMatchupEnvelope(): ArtifactEnvelope<TeamMatchupRecord> {
  return envelope("team_matchups", "team_matchup", teamMatchupRecords());
}

export const FIXTURE_SIGNALS: RosSignalMetadata = {
  usage_rule: {
    version: "usage_signals_v1",
    change_rule_version: "role_change_v1",
    min_earlier_games: 1,
    min_touchdown_share_points: 10,
    min_epa_dropbacks: 20,
  },
  usage_records: 18,
  matchup_rule_version: "next_game_v1",
  matchup_records: 11,
  lines_source_id: "nflreadpy",
  lines_retrieved_at_utc: "2026-11-03T12:00:00Z",
  lines_posted_teams: 8,
  sportsbook_context_statement:
    "The spread, total and implied points are sportsbook numbers read from nflverse's schedule. The draft and rest-of-season models never read them: they move no draft or rest-of-season projection, VORP, rank, tier or Pick of the Week selection. The weekly start/sit projection does read them, for the one game it projects (ADR-096).",
  expected_points_statement:
    "No expected-fantasy-points reading is published. ffopportunity's expected points are licensed CC-BY-SA 4.0, and whether this site may publish a per-player figure derived from them is an open decision (ADR-086). The rest-of-season model reads them as an input; the card does not print them.",
  get drive_breadth() {
    return {
      method_version: "drive_breadth_v2",
      status: "published" as const,
      statement:
        "Descriptive context only. Over 2020-2024 development seasons, adding the four-game gap to volume and share did not measurably improve anticipating a next-game opportunity drought at any position (ADR-103, ADR-104). No model, ranking or pick reads it.",
      window_appearances: 4,
      display_minimums: { appearances: 3, eligible_drives: 20, opportunities: 6 },
      position_reference: fixtureBreadthReference(),
    };
  },
};

export function rosBuildMetadata(
  overrides: Partial<RosBuildMetadata> = {},
  behaviorAvailable = true,
): RosBuildMetadata {
  return {
    schema_version: "1.0",
    build_id: FIXTURE_BUILD_ID,
    generated_at_utc: FIXTURE_GENERATED_AT,
    git_sha: "0000000",
    season: 2026,
    through_week: FIXTURE_THROUGH_WEEK,
    season_state: {
      rule_version: "season_state_v1",
      season_state: "regular_season",
      product_mode: "in_season",
      completed_week: FIXTURE_THROUGH_WEEK,
      latest_snapshot_week: FIXTURE_THROUGH_WEEK,
      next_transition_utc: null,
    },
    ros_model_version: "intrinsic-ros-v1",
    ros_model_configuration_hash: "d79133847436f04f",
    production_fit_rule_version: "ros_production_fit_v1",
    model_fitted_at_utc: FIXTURE_GENERATED_AT,
    model_training_seasons: [2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025],
    model_refit_reason: "initial_production_fit",
    cutoff_rule_version: "ros_cutoff_v1",
    feature_set_version: "ros_core_v1",
    feature_set_hash: "f5ad9df207795351",
    methodology_version: "phase12_ros_v1",
    simulation: {
      draws: 10000,
      draws_status: "declared fallback",
      seed: 20260903,
      ranking_statistic: "median_vorp",
      replacement_rule: "rostered_depth",
      replacement_rule_description: "the best player nobody rosters",
      tier_algorithm: "pelt_rbf",
      tier_penalty: 3,
      tier_depth: 500,
      convergence_gate: "fail",
      tier_stability_gate: "fail",
    },
    source_freshness: {
      rule_version: "ros_source_freshness_v1",
      available_through_week: FIXTURE_THROUGH_WEEK,
      schedule_completed_week: FIXTURE_THROUGH_WEEK,
      blocking_week: null,
      buildable: true,
    },
    behavior: {
      source_id: behaviorAvailable ? "sleeper" : null,
      available: behaviorAvailable,
      snapshot_at_utc: behaviorAvailable ? FIXTURE_GENERATED_AT : null,
      lookback_hours: behaviorAvailable ? FIXTURE_BEHAVIOR_LOOKBACK_HOURS : null,
      request_limit: behaviorAvailable ? 100 : null,
      matched_players: behaviorAvailable ? 18 : 0,
      degraded_reason: behaviorAvailable ? null : "no retained behaviour capture",
      // ADR-114: both feeds retrieved, each capped at 100 rows, with the floors the rows bound to.
      feed_ceiling: 100,
      add_available: behaviorAvailable,
      drop_available: behaviorAvailable,
      add_feed_floor: behaviorAvailable ? FIXTURE_ADD_FEED_FLOOR : null,
      drop_feed_floor: behaviorAvailable ? FIXTURE_DROP_FEED_FLOOR : null,
    },
    disclosures: {
      uses_injury_information: false,
      long_absence_definition:
        "has played at least once this season and has not appeared for 3 or more consecutive weeks ending at the cutoff",
      long_absence_statement:
        "This estimate uses no injury or practice-report information of any kind. The model infers absence from appearances alone.",
      long_absence_ordering_weakness:
        "Ranking quality inside this group is weak: Spearman 0.311 against 0.797 on the full universe.",
      status_is_annotation_only: true,
      long_absence_players: rosTierRecords().filter((record) => record.long_absence).length,
      tier_boundary_statement: "Rest-of-season tiers are bands, not lines.",
    },
    limitations: [
      "Overconfident on high-draft-capital rookies.",
      "Close to unable to order players returning from a long absence.",
    ],
    supported_presets: ["redraft-10", "redraft-12", "redraft-14"],
    sources: [],
    signals: FIXTURE_SIGNALS,
    weekly: FIXTURE_WEEKLY,
    season_actuals: seasonActualsMetadata(),
    recent_form: recentFormMetadata(),
    skill_tree: skillTreeMetadata(),
    quality_gate: { status: "pass", critical_failures: 0, warnings: 0 },
    warnings: [],
    ...overrides,
  };
}

export function rosTierEnvelope(schemaVersion?: string): ArtifactEnvelope<RosTierRecord> {
  return envelope("ros_tiers", "ros_tier_record", rosTierRecords(), schemaVersion);
}

export function opportunityEnvelope(
  behaviorAvailable = true,
): ArtifactEnvelope<OpportunityRecord | UnprojectedRecord> {
  return envelope("inseason_opportunity", "inseason_opportunity_record", [
    ...opportunityRecords(behaviorAvailable),
    ...unprojectedRecords(behaviorAvailable),
  ]);
}

export function playerStatusEnvelope(): ArtifactEnvelope<PlayerStatusRecord> {
  return envelope("player_status", "player_status", playerStatusRecords());
}

/**
 * Hours before the anchor at which the mature fixture window retained a snapshot, oldest
 * first. `daily-refresh`'s own run history for the week ending 2026-09-19, rounded to the
 * hour, and the same cadence `fixture_pipeline.py` builds the Python goldens from.
 *
 * **A snapshot is a run, not a day** (ADR-090). Fifteen of them across eight calendar dates,
 * five of them inside one afternoon. The window was seven evenly spaced days until this file
 * was corrected, and that tidiness is what let a twelve-bar cap look generous.
 */
export const FIXTURE_BEHAVIOR_SNAPSHOT_HOURS = [
  167, 151, 127, 100, 99, 97, 95, 89, 79, 73, 55, 31, 26, 7, 0,
] as const;

/** A window two snapshots deep because the season is two days old, not because of a gap. */
export const FIXTURE_BEHAVIOR_YOUNG_HOURS = [24, 0] as const;

/** How many retained snapshots the mature fixture window holds. Read off the cadence. */
export const FIXTURE_BEHAVIOR_SNAPSHOTS = FIXTURE_BEHAVIOR_SNAPSHOT_HOURS.length;

/**
 * The retained add/drop window, as a fixture that carries its **states** (ADR-089).
 *
 * Six instances of one species are recorded in `SESSION_STATE.md`: a fixture that expressed
 * the shape of a feature and not its states, so a gate passed against a condition production
 * reached weeks later. Every case below is one a real window produces on an ordinary day, and
 * none of them is "the normal one":
 *
 * | seed | what it is | what it must render as |
 * |---|---|---|
 * | 0 | a full rising window | fifteen bars climbing, a positive direction, a multi-day span |
 * | 1 | **exactly two observations** | a direction, and a span that says *seven hours* |
 * | 2 | **one observation** | one bar, no direction, "one observation" beside it |
 * | 3 | a gap inside the window | a gap mark, and a caption naming the missing snapshots |
 * | 4 | a falling window | a negative direction, and never a colour alone |
 * | 15 | a rising window that **ended four days before the latest snapshot** | the slope and span, the day it ended, and no place in "Momentum rising" (ADR-092) |
 * | last | **no series at all** | the card's own absence sentence, not a blank panel |
 *
 * `young` builds the other case a single bundle cannot hold: a window that is genuinely only
 * two snapshots deep because the season is two days old. That is different from seed 1, whose
 * two points sit in a fifteen-snapshot window and therefore carry `sparse_feed_coverage`;
 * here nothing is missing and the reading is simply short. It is the exact state the site is
 * in the week a season opens, and the reason `behavior_trend_v1` states a direction at all.
 *
 * **The window's length is the seventh state** (ADR-090). Seed 0 carries fifteen points
 * because production's week holds fifteen `daily-refresh` runs, not seven days; the strip
 * drew the newest twelve and dropped the rest until that count reached a fixture. Seed 1's
 * two observations now sit seven hours apart rather than a day, which is what two runs on one
 * afternoon actually look like and the only case that exercises the hours branch of
 * `spanLabel` in a rendered card.
 */
export function behaviorSeriesRecords(
  options: { readonly young?: boolean } = {},
): BehaviorTrendSeriesRecord[] {
  const young = options.young ?? false;
  const hours = young ? FIXTURE_BEHAVIOR_YOUNG_HOURS : FIXTURE_BEHAVIOR_SNAPSHOT_HOURS;
  const snapshots = hours.length;
  const anchor = Date.parse(FIXTURE_GENERATED_AT);
  const day = 86_400_000;
  const stampAt = (index: number): string =>
    new Date(anchor - (hours[index] ?? 0) * 3_600_000).toISOString().replace(".000Z", "Z");
  const daysBetween = (from: number, to: number): number =>
    ((hours[from] ?? 0) - (hours[to] ?? 0)) / 24;

  const rows = opportunityRecords();
  const byPlayer = new Map<string, OpportunityRecord>();
  for (const row of rows) if (!byPlayer.has(row.player_id)) byPlayer.set(row.player_id, row);
  const players = [...byPlayer.keys()].sort();

  // Seed 15 (ADR-092): a rising window the feed stopped carrying four days before the latest
  // snapshot. The slope is real and published; it is not a current reading, and the board
  // must say so rather than let "Momentum rising" admit it.
  const carried: Record<number, readonly number[]> = young
    ? {}
    : { 1: [13, 14], 2: [14], 3: [0, 1, 2, 12, 13, 14], 15: [0, 1, 2, 3, 4] };
  const falling = new Set([4]);
  // ADR-114: outside the *add* list on the five oldest snapshots and inside the drop list
  // throughout, so his add trend is fitted over a shorter span than the series' — the
  // production shape the 2026-10-22 refresh's `verify:board` met and no fixture carried.
  const addLate = young ? new Set<number>() : new Set([5]);
  const absent = new Set(players.slice(-1));

  const records: BehaviorTrendSeriesRecord[] = [];
  players.forEach((playerId, seed) => {
    if (absent.has(playerId)) return;
    const row = byPlayer.get(playerId);
    if (row === undefined) return;
    // ADR-114: a side the board did not observe is unobserved on every point, and a player in
    // neither feed has no series at all.
    const addSeen = row.add_count != null;
    const dropSeen = row.drop_count != null;
    if (!addSeen && !dropSeen) return;
    const finalAdds = row.add_count ?? 0;
    const finalDrops = row.drop_count ?? 0;
    const indices = carried[seed] ?? [...Array(snapshots).keys()];
    const newest = Math.max(...indices);
    const rate = 40 + (seed % 5) * 15;

    const points = indices.map((index) => {
      // Per day elapsed, never per snapshot: five captures inside one afternoon have to read
      // as one afternoon's drift. Walking per index would make the slope a function of how
      // often we sampled, which is the confusion ADR-090 exists to keep out of the fixture.
      const elapsed = daysBetween(index, newest);
      const drift = Math.round(elapsed * rate);
      const adds = falling.has(seed) ? finalAdds + drift : finalAdds - drift;
      const drops = finalDrops + Math.round(elapsed * 3);
      const addCount = addSeen && !(addLate.has(seed) && index < 5) ? Math.max(0, adds) : null;
      const dropCount = dropSeen ? Math.max(0, drops) : null;
      return {
        observed_at: stampAt(index),
        add_count: addCount,
        drop_count: dropCount,
        net_add_count: addCount === null || dropCount === null ? null : addCount - dropCount,
      };
    });

    const spanOf = (side: readonly (typeof points)[number][]): number => {
      const head = side[0];
      const tail = side[side.length - 1];
      return head === undefined || tail === undefined
        ? 0
        : (Date.parse(tail.observed_at) - Date.parse(head.observed_at)) / day;
    };
    // The same statistic the Python side computes, over each side's own points. These counts
    // are a straight line in elapsed time by construction, and an OLS slope through collinear
    // points is exactly the difference over the elapsed days however unevenly they are
    // spaced — so this shortcut is the rule rather than an approximation of it, up to the
    // integer rounding each count carries. A point missing a side is a gap in that side's
    // series, never a zero (behavior_trend_v2).
    const slopeOf = (side: readonly (typeof points)[number][], value: (p: (typeof points)[number]) => number): number | null => {
      const head = side[0];
      const tail = side[side.length - 1];
      const span = spanOf(side);
      return side.length < 2 || span <= 0 || head === undefined || tail === undefined
        ? null
        : Number(((value(tail) - value(head)) / span).toFixed(4));
    };
    const spanDays = spanOf(points);
    const addPoints = points.filter((point) => point.add_count !== null);
    const netPoints = points.filter((point) => point.net_add_count !== null);
    const addObservations = addPoints.length;
    const netObservations = netPoints.length;
    const addTrend = slopeOf(addPoints, (point) => point.add_count ?? 0);
    const netTrend = slopeOf(netPoints, (point) => point.net_add_count ?? 0);
    const flags: string[] = [];
    if (addObservations < 2) flags.push("single_observation");
    if (points.length < snapshots) flags.push("sparse_feed_coverage");
    if (netObservations < points.length) flags.push("one_sided_points");

    records.push({
      schema_version: "2.0",
      build_id: FIXTURE_BUILD_ID,
      season: 2026,
      through_week: FIXTURE_THROUGH_WEEK,
      behavior_source_id: "sleeper",
      player_id: playerId,
      lookback_hours: FIXTURE_BEHAVIOR_LOOKBACK_HOURS,
      request_limit: 100,
      window_days: 7,
      snapshots_in_window: snapshots,
      observations: points.length,
      observation_days: new Set(points.map((point) => point.observed_at.slice(0, 10))).size,
      span_days: Number(spanDays.toFixed(4)),
      add_trend: addTrend,
      net_trend: netTrend,
      add_observations: addObservations,
      add_span_days: Number(spanOf(addPoints).toFixed(4)),
      net_observations: netObservations,
      net_span_days: Number(spanOf(netPoints).toFixed(4)),
      quality_flags: flags,
      points,
    });
  });
  return records.sort((a, b) => a.player_id.localeCompare(b.player_id));
}

export function behaviorSeriesEnvelope(options: {
  readonly young?: boolean;
} = {}): ArtifactEnvelope<BehaviorTrendSeriesRecord> {
  return envelope(
    "behavior_trend_series",
    "behavior_trend_series",
    behaviorSeriesRecords(options),
  );
}

/**
 * The portrait crosswalk, with a hole in it on purpose.
 *
 * Deebo Gray gets no portrait, the same seed that gets no status record — a player the
 * annotation and decoration layers both fail to reach is the case both fall-back paths exist
 * for, and giving every fixture row a picture would mean the card's monogram was rendered by
 * nothing but a unit test. The production fixture build has the same hole, for an unrelated
 * and load-bearing reason: its one player with a null `espn_id` on both id bridges is
 * ADR-054's, so the case cannot quietly disappear from either side.
 */
export function playerHeadshotRecords(): PlayerHeadshotRecord[] {
  return SEEDS.filter((seed) => seed.name !== "Deebo Gray").map((seed, index) => {
    const providerPlayerId = String(4_000_001 + index);
    return {
      schema_version: "1.0",
      build_id: FIXTURE_BUILD_ID,
      player_id: seed.id,
      provider: "espn",
      provider_player_id: providerPlayerId,
      image_url: `https://a.espncdn.com/i/headshots/nfl/players/full/${providerPlayerId}.png`,
    };
  });
}

export function playerHeadshotEnvelope(): ArtifactEnvelope<PlayerHeadshotRecord> {
  return envelope("player_headshots", "player_headshot_record", playerHeadshotRecords());
}

export function projectionEnvelope(): ArtifactEnvelope<PlayerProjectionRecord> {
  return envelope("projections", "player_projection", projectionRecords());
}

/** Everything a page load needs, keyed by the filename the loader will ask for. */
export function fixtureFiles(condition: MarketCondition = "launch"): Record<string, unknown> {
  return {
    "build_metadata.json": buildMetadata({}, condition),
    "tiers.json": tierEnvelope(),
    "arbitrage.json": arbitrageEnvelope(condition),
    // Two markets' retained histories, which is the shape production has and no fixture
    // here carried until it turned out to matter (ADR-081).
    "market_trend_series.json": marketTrendSeriesEnvelope(condition),
    "player_status.json": playerStatusEnvelope(),
    "player_headshots.json": playerHeadshotEnvelope(),
    "projections.json": projectionEnvelope(),
  };
}

/** Everything a page load needs **in season**, on top of the draft bundle. */
export function inSeasonFixtureFiles(
  behaviorAvailable = true,
  options: {
    readonly behaviorSeries?: "mature" | "young" | "absent";
    /** `absent` publishes neither signal artifact: a build whose signal layer failed. */
    readonly signals?: "present" | "absent";
    /** ADR-107. `absent`: a build (or an older deploy) with no Skill Tree at all. */
    readonly skillTree?: "present" | "absent";
    /**
     * ADR-112. `absent`: an older deploy with no ESPN block at all; `unavailable`: the step ran
     * and published nothing; `stale`: published, but past the freshness bound.
     */
    readonly espn?: EspnFixtureMode;
    /**
     * ADR-113. `absent`: an older deploy with no recent-form artifact or block; `withheld`: the
     * build withheld it (season actuals incomplete) and says so in its metadata.
     */
    readonly recent?: "present" | "absent" | "withheld";
    /**
     * ADR-116. `absent`: an older deploy with no Insights at all; `withheld`: the build withheld
     * them and says why; `empty`: published, no story qualified; `degraded`: the upside family
     * could not be built (ESPN readings unavailable) and every other family published.
     */
    readonly insights?: InsightsFixtureMode;
    /** ADR-118. `absent`: no week graded yet, or the build withheld the Scorecard. */
    readonly scorecard?: "present" | "absent";
    /** The weekly layer's shape (`WeeklyFixtureMode`): `friday` after a Thursday game, `outage` the 2026-11-06 build. */
    readonly weekly?: WeeklyFixtureMode;
  } = {},
): Record<string, unknown> {
  const weeklyMode = options.weekly ?? "normal";
  const espn = options.espn ?? "present";
  const espnMeta = espnOwnershipMetadata(espn);
  const series = options.behaviorSeries ?? "mature";
  const signals = options.signals ?? "present";
  const skillTree = options.skillTree ?? "present";
  const recent = options.recent ?? "present";
  const insights = options.insights ?? "present";
  const insightRecords = insightRecordsFor(insights);
  return {
    // The draft build's own record of the season, replaced because in season it says
    // something different — and the page reads it whether or not a ROS bundle is beside it.
    "build_metadata.json": buildMetadata({
      season_state: {
        rule_version: "season_state_v1",
        state: "regular_season",
        product_mode: "in_season",
        completed_week: FIXTURE_THROUGH_WEEK,
        latest_snapshot_week: FIXTURE_THROUGH_WEEK,
        ros_board_expected: true,
        note: `the rest-of-season board is current through week ${String(FIXTURE_THROUGH_WEEK)}`,
      },
    }),
    "ros_build_metadata.json": rosBuildMetadata(
      {
        ...(signals === "present" ? (weeklyMode === "normal" ? {} : { weekly: weeklyMetadata(weeklyMode) }) : { weekly: null }),
        ...(skillTree === "present" ? {} : { skill_tree: null }),
        ...(espnMeta === null ? {} : { espn_ownership: espnMeta }),
        ...(recent === "absent"
          ? { recent_form: null }
          : recent === "withheld"
            ? {
                recent_form: recentFormMetadata({
                  status: "withheld",
                  withheld_reason:
                    "season actuals are withheld for this build, and recent windows are slices of the same population",
                  records: 0,
                }),
              }
            : {}),
        insights: insights === "absent" ? null : insightsMetadata(insights),
      },
      behaviorAvailable,
    ),
    // ADR-116: the Insights stories, read by the Insights tab only.
    ...(insightRecords === null
      ? {}
      : { "insights.json": envelope("insights", "insight_story", insightRecords) }),
    // ADR-118: the models' grades, read by the Scorecard tab only.
    ...(options.scorecard === "absent"
      ? {}
      : { "scorecard.json": envelope("scorecard", "scorecard_record", scorecardRecords(FIXTURE_THROUGH_WEEK)) }),
    // ADR-112: ESPN's latest readings and the lazily fetched series.
    ...espnFixtureFiles(espn),
    "ros_tiers.json": rosTierEnvelope(),
    // ADR-105: season actuals, published with every in-season bundle.
    "season_actuals.json": seasonActualsEnvelope(),
    // ADR-113: recent windows and breakout categories, read by the Opportunity Board only.
    ...(recent === "present"
      ? { "recent_form.json": envelope("recent_form", "recent_form_record", recentFormRecords()) }
      : {}),
    // ADR-107: the Skill Tree, fetched only when a reader opens it.
    ...(skillTree === "present"
      ? {
          "player_skill_tree.json": skillTreeEnvelope(),
          "skill_tree_definitions.json": skillTreeDefinitionsEnvelope(),
        }
      : {}),
    "inseason_opportunity.json": opportunityEnvelope(behaviorAvailable),
    // ADR-101: in season the status artifact carries the reserve, week and season-ending
    // shapes the availability policy reads.
    "player_status.json": inSeasonPlayerStatusEnvelope(),
    // The retained window, and its absence is a real published state rather than a fixture
    // convenience: a build whose behaviour feed is down publishes no series at all, and the
    // card has to say which of the three absences it is in (ADR-089).
    ...(behaviorAvailable && series !== "absent"
      ? {
          "behavior_trend_series.json": behaviorSeriesEnvelope({ young: series === "young" }),
        }
      : {}),
    // The signal layer (ADR-091). Its absence is a real published state: the ROS build
    // withholds both artifacts when either builder fails, and the boards are unaffected.
    ...(signals === "present"
      ? {
          "player_usage.json": usageEnvelope(),
          "team_matchups.json": teamMatchupEnvelope(),
          // The weekly layer (ADR-096) is withheld with the signal layer in this scenario, so
          // the Start/Sit tab's "nothing published" state has a build that draws it.
          "weekly_projections.json": weeklyProjectionEnvelope(weeklyMode),
          // ADR-099: the game-day context is written and withheld with the weekly layer.
          "weekly_context.json": weeklyContextEnvelope(weeklyMode),
        }
      : {}),
  };
}

/**
 * The two lifecycle windows in which the season has started and **no** rest-of-season board
 * exists: opening week, before the first completed week is published, and after the last
 * scored week. Both publish the draft bundle alone, and both must say so rather than letting
 * the page imply the season has not begun (ADR-079).
 */
export function lifecycleFixtureFiles(
  phase: "awaiting_first_week" | "season_complete",
): Record<string, unknown> {
  const awaiting = phase === "awaiting_first_week";
  return {
    ...fixtureFiles(),
    "build_metadata.json": buildMetadata({
      season_state: {
        rule_version: "season_state_v1",
        state: awaiting ? "regular_season" : "season_complete",
        product_mode: "in_season",
        completed_week: awaiting ? 0 : 17,
        latest_snapshot_week: null,
        ros_board_expected: false,
        note: awaiting
          ? "the season is under way; the first rest-of-season board is published once week 1 is complete and its upstream data has been released"
          : "every scored week has been played; no rest-of-season horizon remains, so no new rest-of-season board is produced",
      },
    }),
    // ADR-118: the final grades outlive the in-season bundle.
    ...(awaiting ? {} : { "scorecard.json": envelope("scorecard", "scorecard_record", scorecardRecords(17)) }),
  };
}

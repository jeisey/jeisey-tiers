/**
 * Cross-language contract test.
 *
 * The Python serializers and these TypeScript types are two independent descriptions of the
 * same public contract, and two descriptions drift. This test pins both to the JSON Schemas
 * and to the committed golden artifacts, so a field added, renamed or reordered on either
 * side fails here rather than showing up as an empty table column.
 */

import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";

import { describe, expect, it } from "vitest";

import {
  ARTIFACT_FIELDS,
  ARTIFACT_FILENAMES,
  ARTIFACT_SCHEMA_VERSION,
  BUILD_METADATA_FILENAME,
  RECORD_SCHEMA_VERSIONS,
  type ArtifactName,
} from "../src/data/contracts";

const REPO_ROOT = resolve(__dirname, "../..");
const SCHEMA_DIR = resolve(REPO_ROOT, "schemas");
const GOLDEN_DIR = resolve(REPO_ROOT, "tests/fixtures/artifacts");

const SCHEMA_BY_ARTIFACT: Readonly<Record<ArtifactName, string>> = {
  tiers: "tier_record",
  arbitrage: "arbitrage_record",
  market_trend_series: "market_trend_series",
  projections: "player_projection",
  market_snapshot: "market_snapshot",
  player_status: "player_status",
  ros_tiers: "ros_tier_record",
  inseason_opportunity: "inseason_opportunity_record",
  player_headshots: "player_headshot_record",
  behavior_trend_series: "behavior_trend_series",
  player_usage: "player_usage",
  team_matchups: "team_matchup",
  weekly_projections: "weekly_projection",
  weekly_context: "weekly_game_context",
  season_actuals: "season_actuals_record",
  player_skill_tree: "player_skill_metric",
  skill_tree_definitions: "skill_tree_definition",
  espn_ownership: "espn_ownership_record",
  espn_ownership_series: "espn_ownership_series",
  recent_form: "recent_form_record",
  insights: "insight_story",
  scorecard: "scorecard_record",
};

function readJson(path: string): Record<string, unknown> {
  return JSON.parse(readFileSync(path, "utf-8")) as Record<string, unknown>;
}

function schemaProperties(name: string): string[] {
  const schema = readJson(resolve(SCHEMA_DIR, `${name}.schema.json`));
  return Object.keys(schema.properties as Record<string, unknown>);
}

const ARTIFACTS = Object.keys(ARTIFACT_FIELDS) as ArtifactName[];

/**
 * Artifacts with a committed golden. ADR-116's `insights.json` golden is written by the Python
 * builder (`src/ffdraft/insights/`); until it lands, the schema checks above still pin the
 * field list, and the golden checks run the moment the file exists.
 */
const WITH_GOLDEN = ARTIFACTS.filter(
  (artifact) => artifact !== "insights" || existsSync(resolve(GOLDEN_DIR, ARTIFACT_FILENAMES[artifact])),
);

describe("TypeScript record types match the JSON Schemas", () => {
  it.each(ARTIFACTS)("%s field list equals the schema property order", (artifact) => {
    expect([...ARTIFACT_FIELDS[artifact]]).toEqual(
      schemaProperties(SCHEMA_BY_ARTIFACT[artifact]),
    );
  });

  it.each(WITH_GOLDEN)("%s golden records carry exactly the declared fields", (artifact) => {
    const envelope = readJson(resolve(GOLDEN_DIR, ARTIFACT_FILENAMES[artifact]));
    const records = envelope.records as Record<string, unknown>[];
    expect(records.length).toBeGreaterThan(0);
    for (const record of records) {
      expect(Object.keys(record)).toEqual([...ARTIFACT_FIELDS[artifact]]);
    }
  });

  it.each(WITH_GOLDEN)("%s golden envelope declares the supported version", (artifact) => {
    const envelope = readJson(resolve(GOLDEN_DIR, ARTIFACT_FILENAMES[artifact]));
    expect(envelope.schema_version).toBe(ARTIFACT_SCHEMA_VERSION);
    expect(envelope.artifact).toBe(artifact);
  });

  // A record contract versions independently of the envelope bundle (Phase 5 moved
  // arbitrage_record to 1.1). Three descriptions of that number now exist — the schema
  // file, the Python map and this one — so all three are pinned to each other.
  it.each(ARTIFACTS)("%s records declare their own contract version", (artifact) => {
    const schema = readJson(resolve(SCHEMA_DIR, `${SCHEMA_BY_ARTIFACT[artifact]}.schema.json`));
    const properties = schema.properties as Record<string, { const?: string } | undefined>;
    const declared = RECORD_SCHEMA_VERSIONS[artifact];
    expect(properties.schema_version?.const).toBe(declared);

    if (!WITH_GOLDEN.includes(artifact)) return;
    const envelope = readJson(resolve(GOLDEN_DIR, ARTIFACT_FILENAMES[artifact]));
    for (const record of envelope.records as Record<string, unknown>[]) {
      expect(record.schema_version).toBe(declared);
    }
  });
});

describe("build metadata", () => {
  it("declares the supported version and the fields the shell reads", () => {
    const metadata = readJson(resolve(GOLDEN_DIR, BUILD_METADATA_FILENAME));
    expect(metadata.schema_version).toBe(ARTIFACT_SCHEMA_VERSION);
    for (const field of [
      "build_id",
      "generated_at_utc",
      "season",
      "intrinsic_model_version",
      "arbitrage_mode",
      "supported_presets",
      "sources",
      "quality_gate",
      "warnings",
    ]) {
      expect(metadata).toHaveProperty(field);
    }
  });

  it("matches the build_metadata schema's property set", () => {
    const metadata = readJson(resolve(GOLDEN_DIR, BUILD_METADATA_FILENAME));
    const declared = new Set(schemaProperties("build_metadata"));
    for (const key of Object.keys(metadata)) {
      expect(declared.has(key)).toBe(true);
    }
  });
});

/**
 * The Scorecard tab (ADR-118) as a reader meets it: what it says, what it says when a model has
 * no grade, and that both of its charts state their numbers without a pointer.
 */

import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "../src/app/App";
import type { ScorecardRecord } from "../src/data/contracts";
import { along, formatGap, formatRate, gapWords, gradesAt, rateScale, readScorecard, summaryLine } from "../src/data/scorecard";
import { fixtureFiles, inSeasonFixtureFiles, lifecycleFixtureFiles } from "./fixtures/artifacts";
import { scorecardRecord, scorecardRecords } from "./fixtures/scorecard";
import { required } from "./required";
import { stubSite } from "./site";

const rowsOf = (records: readonly ScorecardRecord[]): readonly Record<string, unknown>[] =>
  records as unknown as readonly Record<string, unknown>[];

describe("reading the artifact", () => {
  const source = (rows: readonly Record<string, unknown>[], published = true, compatible = true) => ({
    published,
    compatible,
    rows,
  });

  it("accepts the grades and takes the through week from them", () => {
    const card = readScorecard(source(rowsOf(scorecardRecords(8))));
    expect(card).toMatchObject({ kind: "published", throughWeek: 8 });
  });

  it("an absent, empty or incompatible card is a state, never a zero", () => {
    expect(readScorecard(source([], false, false)).kind).toBe("absent");
    expect(readScorecard(source([])).kind).toBe("absent");
    expect(readScorecard(source([], true, false)).kind).toBe("incompatible");
  });

  it.each([
    ["an unknown model", { model: "weekly_v2" }],
    ["another model's simple rule", { yardstick: "season_average" }],
    ["a rate above one", { right_rate: 1.2 }],
    ["no graded week", { weeks: [] }],
    ["a missing verdict", { verdict: null }],
  ])("one row with %s refuses the whole card", (_, change) => {
    const [first, ...rest] = rowsOf(scorecardRecords(8));
    expect(readScorecard(source([{ ...first, ...change }, ...rest])).kind).toBe("incompatible");
  });
});

describe("the words", () => {
  it("prints a gap with its sign, and never a range that clears zero as zero", () => {
    expect([0.0765, -0.0244, 0, 0.0003, -0.0003].map(formatGap)).toEqual(["+7.7", "−2.4", "0.0", "+0.03", "−0.03"]);
    expect(formatRate(0.6761)).toBe("67.6%");
    expect(gapWords(0.0271)).toBe("2.7 more right calls per 100");
    expect(gapWords(-0.0244)).toBe("2.4 fewer right calls per 100");
    expect(gapWords(0)).toBe("The same number of right calls");
  });

  it("says who is ahead from the verdicts alone, and says it when the draft board trails", () => {
    const at = (scoring: "PPR" | "STD"): string =>
      summaryLine((["draft", "ros", "start_sit"] as const).map((model) => scorecardRecord(model, "ALL", scoring)));
    expect(at("PPR")).toBe(
      "Rest of season and Start/Sit are ahead of the simple rule. The draft board is slightly behind it, too close to call.",
    );
    expect(at("STD")).toBe("Rest of season and Start/Sit are ahead of the simple rule. The draft board is behind it.");
    expect(summaryLine([scorecardRecord("draft", "ALL")])).toBe(
      "The draft board is slightly behind the simple rule, too close to call.",
    );
  });

  it("keeps a model with no grade at a position in its place", () => {
    const rows = gradesAt(scorecardRecords(8).filter((record) => record.scoring_preset === "STD"), "TE");
    expect(rows.map(({ model, record }) => [model, record !== null])).toEqual([
      ["draft", false],
      ["ros", true],
      ["start_sit", true],
    ]);
  });
});

describe("the axis", () => {
  it("starts at the coin flip, and below it only when something did worse", () => {
    expect(rateScale([0.65, 0.68]).low).toBe(0.5);
    const low = rateScale([0.44, 0.68], 0.1);
    expect(low.low).toBeCloseTo(0.4);
    expect(low.ticks).toContain(0.5);
  });

  it("holds every mark inside it", () => {
    for (const rates of [[0.5, 0.5], [0.65, 0.7], [0, 1], [0.31, 0.93], [0.8]]) {
      const scale = rateScale(rates);
      for (const rate of rates) {
        expect(along(scale, rate)).toBeGreaterThanOrEqual(0);
        expect(along(scale, rate)).toBeLessThanOrEqual(1);
      }
      expect(scale.ticks.at(-1)).toBeCloseTo(scale.high);
    }
  });
});

describe("the tab", () => {
  const open = async (query: string): Promise<void> => {
    window.history.replaceState(null, "", `/${query}`);
    render(<App />);
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Scorecard", level: 2 })).toBeDefined();
    });
  };

  beforeEach(() => {
    stubSite({ ...fixtureFiles(), ...inSeasonFixtureFiles() });
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    cleanup();
    window.history.replaceState(null, "", "/");
  });

  it("puts each model beside its simple rule, with a verdict in words", async () => {
    await open("?view=scorecard");
    expect(screen.getByRole("tab", { name: "Scorecard" }).getAttribute("aria-selected")).toBe("true");
    expect(screen.getByText("Through week 8")).toBeDefined();
    const chart = screen.getByRole("group", { name: "Right calls, all positions" });
    expect(within(chart).getAllByRole("img").map((node) => node.getAttribute("aria-label"))).toEqual([
      "Our model 65.0% right calls. Drafting by ADP 68.0%.",
      expect.stringMatching(/^Our model 7\d\.\d% right calls\. Ranking by points so far 6\d\.\d%\.$/),
      expect.stringMatching(/^Our model 6\d\.\d% right calls\. Starting the higher season average 6\d\.\d%\.$/),
    ]);
    expect(within(chart).getByText("Too close to call")).toBeDefined();
    expect(within(chart).getAllByText("Ahead")).toHaveLength(2);
  });

  it("the table holds every model at every position", async () => {
    await open("?view=scorecard");
    const table = screen.getByRole("table", { name: /Right calls out of 100/ });
    expect(within(table).getAllByRole("rowheader").map((node) => node.textContent)).toEqual([
      "Draft board beside drafting by ADP",
      ...["All", "QB", "RB", "WR", "TE"],
      "Rest of season beside ranking by points so far",
      ...["All", "QB", "RB", "WR", "TE"],
      "Start/Sit beside starting the higher season average",
      ...["All", "QB", "RB", "WR", "TE"],
    ]);
  });

  it("each weekly panel is a slider that starts on the latest week and speaks both numbers", async () => {
    await open("?view=scorecard");
    const slider = screen.getByRole("slider", { name: "Start/Sit, right calls by week" });
    expect(slider.getAttribute("aria-valuemin")).toBe("4");
    expect(slider.getAttribute("aria-valuenow")).toBe("8");
    expect(slider.getAttribute("aria-valuetext")).toBe("Week 8: ours 68.0%, season average 65.0%");
    fireEvent.keyDown(slider, { key: "ArrowRight" });
    expect(slider.getAttribute("aria-valuenow")).toBe("8");
    fireEvent.keyDown(slider, { key: "ArrowLeft" });
    expect(slider.getAttribute("aria-valuenow")).toBe("7");
    fireEvent.keyDown(slider, { key: "Home" });
    expect(slider.getAttribute("aria-valuenow")).toBe("4");
    // The rest-of-season board made after the last week has nothing to be graded on yet.
    expect(screen.getByRole("slider", { name: /^Rest of season/ }).getAttribute("aria-valuenow")).toBe("7");
  });

  it("follows Scoring and Position, and says when a model has no grade there", async () => {
    await open("?view=scorecard&scoring=std&position=te");
    expect(screen.getByText("Standard scoring")).toBeDefined();
    const chart = screen.getByRole("group", { name: "Right calls, tight ends" });
    expect(within(chart).getByText("Not graded here yet.")).toBeDefined();
    expect(within(chart).getAllByRole("img")).toHaveLength(2);
    expect(screen.getAllByRole("slider")).toHaveLength(2);
  });

  it("has a state of its own when the build graded nothing", async () => {
    stubSite({ ...fixtureFiles(), ...inSeasonFixtureFiles(true, { scorecard: "absent" }) });
    await open("?view=scorecard");
    expect(screen.getByText("No grades yet.")).toBeDefined();
    expect(screen.queryByRole("table")).toBeNull();
  });

  it("is not a draft tab before the season, and is one once the final grades are in", async () => {
    stubSite(fixtureFiles());
    render(<App />);
    const names = async (): Promise<string[]> => {
      const tabs = await screen.findByRole("tablist", { name: "Board" });
      return within(tabs).getAllByRole("tab").map((tab) => required(tab.id.split("-")[1], "id"));
    };
    expect(await names()).toEqual(["tiers", "arbitrage", "data"]);
    cleanup();

    stubSite(lifecycleFixtureFiles("season_complete"));
    await open("?view=scorecard");
    expect(await names()).toEqual(["tiers", "arbitrage", "scorecard", "data"]);
    expect(screen.getByText("Through week 17")).toBeDefined();
  });
});

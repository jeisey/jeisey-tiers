/**
 * Accessibility.
 *
 * Two halves, and the second is the one that matters.
 *
 * **Automated.** axe-core over every surface at desktop and phone width, with the dialog open,
 * at WCAG 2.0/2.1/2.2 level A and AA. It is cheap, it never sleeps, and it catches the class
 * of regression a redesign actually produces: a contrast ratio that slipped under 4.5, a
 * heading level skipped, a control that lost its name.
 *
 * **What it does not catch, and is therefore asserted separately here.** Automated tooling is
 * commonly reckoned to find something like a third to a half of real barriers, and every one
 * of this product's genuinely hard cases is in the other half — whether the tab order is
 * *sensible* rather than merely present, whether a composite widget is one stop or three
 * hundred, whether meaning survives without colour, whether focus goes somewhere useful when a
 * dialog closes, whether a touch target is big enough for a thumb. Zero axe violations is a
 * floor, not a result, and this file says so in code rather than in a comment.
 *
 * Target: WCAG 2.2 AA on the primary flows (`docs/UX_SPEC.md` section 12).
 */

import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

import { stubPortraits } from "./boundary";
import { IN_SEASON, MATCH, OFFICE, matchOpponent, seed, seedMatchups } from "./leagues-seed";

/*
 * No test in this repository reaches a third party. The player card fetches its portrait from
 * one declared host; this serves it locally instead, so the suite neither depends on a
 * provider's uptime nor makes a request on a reader's behalf every time CI runs (ADR-087).
 */
test.beforeEach(async ({ page }) => {
  await stubPortraits(page);
});


const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

async function scan(page: Page): Promise<Awaited<ReturnType<AxeBuilder["analyze"]>>> {
  return new AxeBuilder({ page }).withTags(TAGS).analyze();
}

/** A readable failure: axe's own rule id and the elements it landed on. */
function describe(results: Awaited<ReturnType<AxeBuilder["analyze"]>>): string[] {
  return results.violations.map(
    (violation) =>
      `${violation.id} (${violation.impact ?? "unknown"}): ${violation.help} — ` +
      violation.nodes.map((node) => node.target.join(" ")).join(", "),
  );
}

test.describe("automated scan", () => {
  // Each surface is paired with something only *that* surface renders, because a page that
  // failed to load has no violations either. An earlier draft of this file scanned eight
  // surfaces against a stale server holding a build with no `data/` directory and passed all
  // eight: axe found nothing wrong with the empty document it was handed. Assert the surface
  // under test actually rendered before scanning it.
  for (const [name, path, landmark] of [
    ["tiers", "/", ".board-row"],
    ["tiers, every tier open", "/?tiers=0.1.2", ".board-row"],
    ["tiers, every tier closed", "/?tiers=none", ".tier-head"],
    ["arbitrage", "/?view=arbitrage", ".rail-row"],
    ["arbitrage premiums", "/?view=arbitrage&rail=premiums", ".rail-row"],
    ["data", "/?view=data", "h2#definitions-heading"],
    // The in-season build's Data page: more sources, more sections. Its narrow-width failure is
    // covered by the phone scan below, since a table only overflows (and only then needs to be
    // focusable) when the page is narrow.
    ["data, in season", "/scenario/in-season/?view=data", "h2#definitions-heading"],
    ["a degraded market", "/scenario/no-market/?view=arbitrage", '.notice[data-severity="warning"]'],
    ["a refused contract", "/scenario/bad-schema/", '.notice[data-severity="error"]'],
    // The in-season product, on its own builds. Both boards are charts this suite had never
    // seen: the rest-of-season board did not exist before ADR-085 and the opportunity board
    // was a bare table, so neither had ever been scanned.
    ["the rest-of-season board", "/scenario/in-season/?view=ros", ".board-row"],
    ["the rest-of-season board, disclosure open", "/scenario/in-season/?view=ros", ".board-row"],
    ["the opportunity board", "/scenario/in-season/?view=opportunity", ".opp-row"],
    [
      "the opportunity board with no behaviour feed",
      "/scenario/in-season-no-behavior/?view=opportunity",
      ".opp-track-empty",
    ],
    // ADR-092: three toggle chips, two new orderings and three signal columns, including the
    // state where a shared link names a filter the build cannot apply.
    [
      "the opportunity board, filtered and ordered by role",
      "/scenario/in-season/?view=opportunity&only=role.momentum&opportunity=role",
      ".opp-filters",
    ],
    [
      "the opportunity board, a filter the build cannot apply",
      "/scenario/in-season-no-signals/?view=opportunity&only=role",
      ".notice",
    ],
    // ADR-112: the ESPN ceiling, the discovery rule, and a link naming the ceiling on a build
    // without ESPN readings.
    [
      "the opportunity board, role rising and an ESPN ceiling",
      "/scenario/in-season/?view=opportunity&only=role&espn=lt50",
      ".opp-discovery",
    ],
    [
      "the opportunity board, an ESPN ceiling the build cannot apply",
      "/scenario/in-season-no-espn/?view=opportunity&espn=lt25",
      ".notice",
    ],
    // Pick of the Week (ADR-088). A different construction again — cards rather than rows,
    // four portraits, and a set switcher — so neither board's scan says anything about it.
    ["pick of the week", "/scenario/in-season/?view=potw", ".potw-card"],
    ["pick of the week, one position", "/scenario/in-season/?view=potw&position=rb", ".potw-card"],
    [
      "pick of the week with no behaviour feed",
      "/scenario/in-season-no-behavior/?view=potw",
      ".notice",
    ],
    // A set deep enough that a position has run out of candidates. The absence list is its own
    // DOM and it is the state a quiet week actually produces.
    ["pick of the week, a position with no pick", "/scenario/in-season/?view=potw&set=2", ".potw-absence"],
    // Start/Sit (ADR-096): meters, a ridge chart, a matrix and a board of bars — every one a
    // drawing that has to carry its number in text as well.
    ["start/sit, empty", "/scenario/in-season/?view=startsit", ".deck"],
    ["start/sit, a pair", "/scenario/in-season/?view=startsit&duel=00-0000011.00-0000012", ".verdict-head"],
    [
      "start/sit, four players and a margin",
      "/scenario/in-season/?view=startsit&duel=00-0000011.00-0000012.00-0000003.00-0000002&margin=-10",
      ".h2h",
    ],
    ["start/sit with no projections", "/scenario/in-season-no-signals/?view=startsit", ".notice"],
    // Trade (ADR-100): a combobox, segmented controls, readout grids and a kept shelf.
    ["trade, empty", "/scenario/in-season/?view=trade", ".trade-picker"],
    ["trade, give one receive two", "/scenario/in-season/?view=trade&give=00-0000001&get=2&range=35", ".trade-results"],
    [
      "trade, a kept package that no longer fits",
      "/scenario/in-season/?view=trade&give=00-0000001&get=3&range=50&keep=00-0000012.00-0000013",
      ".trade-kept",
    ],
    ["trade, nothing qualifies", "/scenario/in-season/?view=trade&give=00-0000001&get=3&range=10&comp=qb.qb.qb", ".trade-none"],
    // Insights (ADR-116): the feed, a linked story from an older edition with its evidence open,
    // the upside family under the tightest ceiling, a family the build could not make, and the
    // share view with its preview drawn.
    ["insights", "/scenario/in-season/?view=insights", ".ins-story"],
    ["insights, an older edition's link, evidence open", "/scenario/in-season/?view=insights&story=role-buf-backfield&ed=2026w07", ".ins-link-notice"],
    ["insights, upside under a 10% ceiling", "/scenario/in-season/?view=insights&ins=week&ceil=10", ".ins-story"],
    ["insights, a family not built", "/scenario/in-season-insights-degraded/?view=insights", ".ins-degraded"],
    // Scorecard (ADR-118): two marks on an axis, three sliders and a grouped table.
    ["the scorecard", "/scenario/in-season/?view=scorecard", ".sc-panel"],
    ["the scorecard, a position with a model missing", "/scenario/in-season/?view=scorecard&scoring=std&position=te", ".sc-none"],
    ["the scorecard before anything is graded", "/?view=scorecard", ".scorecard .notice"],
    ["insights, the share view", "/scenario/in-season/?view=insights&story=pace-00-0000009&ed=2026w08&share=land", ".ins-share-preview[data-ready]"],
  ] as const) {
    test(`${name} has no WCAG A or AA violations`, async ({ page }) => {
      await page.goto(path);
      await page.waitForLoadState("networkidle");
      await expect(page.locator(landmark).first()).toBeVisible();
      // A collapsed `details` hides its contents from axe as well as from the reader, so the
      // disclosure is scanned open too — the sentences inside it are a contract (ADR-076) and
      // an unreachable contract is not met.
      if (name.endsWith("disclosure open")) {
        await page.locator("details.disclosure summary").click();
        await expect(page.getByText(/Ranking quality inside this group is weak/i)).toBeVisible();
      }
      expect(describe(await scan(page))).toEqual([]);
    });
  }

  /*
   * The phone's folded controls (ADR-093). A different DOM state from every scan above, which
   * run at desktop width where the summary rows are not rendered: here they are the only
   * controls on screen when folded, and the whole control strip is inside a scroll box when
   * open. Both states are scanned, on the draft board and on the board with two folds.
   */
  for (const [name, path, landmark] of [
    ["the tier board", "/", ".board-row"],
    ["the opportunity board", "/scenario/in-season/?view=opportunity&only=role", ".opp-row"],
  ] as const) {
    test(`${name} on a phone scans clean folded and open`, async ({ page }) => {
      await page.setViewportSize({ width: 390, height: 844 });
      await page.goto(path);
      await page.waitForLoadState("networkidle");
      await expect(page.locator(landmark).first()).toBeVisible();
      const settings = page.getByRole("button", { name: /^Settings/ });
      await expect(settings).toBeVisible();
      expect(describe(await scan(page)), "folded").toEqual([]);

      await settings.click();
      const options = page.getByRole("button", { name: /^Options/ });
      if ((await options.count()) > 0) await options.click();
      await expect(page.getByRole("radiogroup", { name: "Scoring" })).toBeVisible();
      expect(describe(await scan(page)), "open").toEqual([]);
    });
  }

  /*
   * The Data page at phone widths. Its build and freshness tables contain no control, so when
   * they overflow their scroll box is the only way a keyboard can reach the hidden columns:
   * axe's scrollable-region-focusable found the in-season freshness table unreachable at 320px
   * before the box became a tab stop. At desktop width nothing overflows and the rule is silent,
   * which is why the desktop scan above could not see it.
   */
  for (const path of ["/?view=data", "/scenario/in-season/?view=data"]) {
    test(`the Data page on a phone scans clean (${path})`, async ({ page }) => {
      for (const width of [390, 320]) {
        await page.setViewportSize({ width, height: 844 });
        await page.goto(path);
        await page.waitForLoadState("networkidle");
        await expect(page.locator("h2#freshness-heading")).toBeVisible();
        expect(describe(await scan(page)), `${String(width)}px`).toEqual([]);
      }
    });
  }

  test("the player card has no violations while it is open", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: "Amon-Ra Bright", exact: true }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    expect(describe(await scan(page))).toEqual([]);
  });

  test("the in-season player card has no violations either", async ({ page }) => {
    // A different set of sections and a different rail (ADR-085), so scanning the draft card
    // says nothing about this one.
    await page.goto("/scenario/in-season/?view=ros");
    await page.locator("table.sheet .player-name").first().click();
    const card = page.getByRole("dialog");
    await expect(card).toBeVisible();
    await expect(card.getByRole("heading", { name: "In-season usage" })).toBeVisible();
    // The three micro-charts are on this card (ADR-086); the scan covers them here.
    await expect(card.locator(".shift-track")).toHaveCount(1);
    await expect(card.locator(".pace")).toHaveCount(1);
    await expect(card.locator(".cohort")).toHaveCount(2);
    expect(describe(await scan(page))).toEqual([]);
  });

  test("the in-season card scans clean with the ESPN trend open (ADR-112)", async ({ page }) => {
    await page.goto("/scenario/in-season/?view=opportunity");
    await page.getByRole("button", { name: "Jahmyr Cook", exact: true }).first().click();
    const card = page.getByRole("dialog");
    await card.getByRole("button", { name: "Show ESPN trend" }).click();
    await expect(card.getByTestId("espn-ownership-chart")).toBeVisible();
    await card.getByText(/^Exact readings/).click();
    expect(describe(await scan(page))).toEqual([]);
  });

  test("the in-season card scans clean for a player with no rank move to draw", async ({
    page,
  }) => {
    // A different DOM, not a different style: the rail is replaced by a sentence and two of
    // its three readouts are em dashes. A scan of the card that *has* a move says nothing
    // about the card that does not, which is the same reasoning as the test above it.
    await page.goto("/scenario/in-season/?view=ros");
    await page.getByRole("button", { name: "Amon-Ra Bright", exact: true }).first().click();
    const card = page.getByRole("dialog");
    await expect(card).toBeVisible();
    await expect(card.locator(".shift-track")).toHaveCount(0);
    expect(describe(await scan(page))).toEqual([]);
  });
});

test.describe("keyboard and semantics, which a scanner cannot judge", () => {
  test("landmarks and heading order are a document, not a soup of divs", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator(".board-row").first()).toBeVisible();
    await expect(page.locator("header.masthead")).toHaveCount(1);
    await expect(page.locator("main#board")).toHaveCount(1);
    await expect(page.locator("footer.footer")).toHaveCount(1);

    // No level is skipped: h2 sections, h3 inside them, and exactly one dialog h2 when open.
    const levels = await page.$$eval("h1, h2, h3, h4", (nodes) =>
      nodes.map((node) => Number(node.tagName.slice(1))),
    );
    expect(levels.length).toBeGreaterThan(0);
    levels.reduce((previous, level) => {
      expect(level - previous, `heading jumped from h${String(previous)} to h${String(level)}`)
        .toBeLessThanOrEqual(1);
      return level;
    }, levels[0] ?? 2);
  });

  test("the board is one tab stop, and arrow keys move inside it", async ({ page }) => {
    await page.goto("/?tiers=0.1.2");
    await expect(page.locator(".board-row").first()).toBeVisible();
    // Three hundred tab stops is technically accessible and practically a trap; the composite
    // widget pattern is one stop with arrow-key movement inside.
    const stops = await page.$$eval(".board-row", (rows) =>
      rows.filter((row) => row.getAttribute("tabindex") === "0").length,
    );
    expect(stops).toBe(1);

    const first = page.locator(".board-row").first();
    await first.focus();
    await page.keyboard.press("ArrowDown");
    await expect(page.locator(".board-row").nth(1)).toBeFocused();
    await page.keyboard.press("Home");
    await expect(first).toBeFocused();
  });

  test("every tier toggle is a real button with its state in the accessibility tree", async ({
    page,
  }) => {
    await page.goto("/");
    const heads = page.locator(".tier-head");
    await expect(heads.first()).toBeVisible();
    const count = await heads.count();
    expect(count).toBeGreaterThan(0);
    for (let i = 0; i < count; i += 1) {
      const head = heads.nth(i);
      await expect(head).toHaveAttribute("aria-expanded", /true|false/);
      await expect(head).toHaveAttribute("aria-controls", /tier-rows-/);
    }
    // Operable from the keyboard, not only from a pointer.
    await heads.first().focus();
    await page.keyboard.press("Enter");
    await expect(heads.first()).toHaveAttribute("aria-expanded", "false");
  });

  test("direction and status survive without colour", async ({ page }) => {
    await page.goto("/?view=arbitrage");
    // The rail says which way, in words, on the row and in its accessible name.
    await expect(page.locator(".rail-gap-word").first()).toHaveText(/later|earlier|even/);
    await expect(page.locator(".rail-row").first()).toHaveAttribute(
      "aria-label",
      /picks (later|earlier) than his fair rank/,
    );
    // An injury badge carries its designation as text, not as a red dot.
    await page.goto("/");
    const badge = page.locator(".status-badge").first();
    await expect(badge).toBeVisible();
    await expect(badge).toContainText(/\w/);
    await expect(badge.locator(".visually-hidden")).toContainText(/Annotation only/);
  });

  test("interactive targets meet the 24px minimum", async ({ page }) => {
    await page.goto("/?tiers=0.1.2");
    for (const selector of [".board-row", ".tier-head", ".rail-row"]) {
      if (selector === ".rail-row") await page.goto("/?view=arbitrage");
      await expect(page.locator(selector).first()).toBeVisible();
      const boxes = await page.locator(selector).evaluateAll((nodes) =>
        nodes.slice(0, 5).map((node) => node.getBoundingClientRect().height),
      );
      for (const height of boxes) {
        expect(height, `${selector} is only ${String(height)}px tall`).toBeGreaterThanOrEqual(24);
      }
    }
  });

  test("a visible focus indicator exists on every custom control", async ({ page }) => {
    await page.goto("/?tiers=0.1.2");
    for (const selector of [".board-row", ".tier-head", ".player-name", ".masthead-home"]) {
      const node = page.locator(selector).first();
      await expect(node).toBeVisible();
      await node.focus();
      // Either channel counts. The dense board rows take an inset outline; everything else
      // takes the stylesheet's shared focus ring, which is a two-step box-shadow so it stays
      // visible against both the row surface and the page.
      const visible = await node.evaluate((element) => {
        const style = getComputedStyle(element);
        const outline =
          style.outlineStyle !== "none" && Number.parseFloat(style.outlineWidth) > 0;
        const shadow = style.boxShadow !== "none" && style.boxShadow !== "";
        return outline || shadow;
      });
      expect(visible, `${selector} has no visible focus indicator`).toBe(true);
    }
  });

  test("the opportunity board's rows are one tab stop with a visible focus ring", async ({
    page,
  }) => {
    // The same composite-widget pattern the Tier Board uses, on a board the check predates.
    await page.goto("/scenario/in-season/?view=opportunity");
    const rows = page.locator(".opp-board .opp-row");
    await expect(rows.first()).toBeVisible();
    const stops = await rows.evaluateAll((nodes) =>
      nodes.filter((node) => node.getAttribute("tabindex") === "0").length,
    );
    expect(stops, "the opportunity board is not one tab stop").toBe(1);

    await rows.first().focus();
    const visible = await rows.first().evaluate((element) => {
      const style = getComputedStyle(element);
      return style.outlineStyle !== "none" && Number.parseFloat(style.outlineWidth) > 0;
    });
    expect(visible, "an opportunity row has no visible focus indicator").toBe(true);

    // Arrow keys walk the board rather than leaving it.
    await page.keyboard.press("ArrowDown");
    const active = await page.evaluate(() => document.activeElement?.className ?? "");
    expect(active).toContain("opp-row");
  });

  test("a folded panel is a disclosure a keyboard can drive, one tab stop from the tabs", async ({
    page,
  }) => {
    // ADR-093. The row names what it controls, says whether it is open, and a closed panel's
    // controls are out of the tab order rather than focusable while invisible.
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/scenario/in-season/?view=ros");
    await expect(page.locator(".board-row").first()).toBeVisible();
    const settings = page.getByRole("button", { name: /^Settings/ });
    const controls = await settings.getAttribute("aria-controls");
    expect(controls).toBe("board-settings");
    await expect(page.locator(`#${controls ?? ""}`)).toHaveCount(1);

    await settings.focus();
    await page.keyboard.press("Tab");
    // Folded, the next stop after the row is the tab strip — no invisible radio in between.
    await expect(page.getByRole("tab", { name: "ROS tiers" })).toBeFocused();

    await settings.focus();
    await page.keyboard.press("Enter");
    await expect(settings).toHaveAttribute("aria-expanded", "true");
    await page.keyboard.press("Tab");
    await expect(page.getByRole("radiogroup", { name: "Season mode" }).getByRole("radio", { checked: true })).toBeFocused();
    await page.keyboard.press("Escape");
    await expect(settings).toBeFocused();
    await expect(settings).toHaveAttribute("aria-expanded", "false");

    // The row is a real touch target, not a line of text.
    const box = await settings.boundingBox();
    expect(box?.height ?? 0).toBeGreaterThanOrEqual(24);
  });

  test("every How it works board scans clean and reflows at 320 pixels", async ({ page }) => {
    // The Data page renders one board at a time, so the scan above only ever sees the first.
    // This walks all of them with the Next button, on the in-season build (the start/sit board
    // prints its measured accuracy there), at desktop width and at the 320px Reflow width. The
    // scan is scoped to the carousel: the rest of this page is covered by the "data" scan.
    for (const width of [1280, 320]) {
      await page.setViewportSize({ width, height: 900 });
      await page.goto("/scenario/in-season/?view=data");
      await page.waitForLoadState("networkidle");
      const carousel = page.getByRole("region", { name: "How the models work" });
      await expect(carousel).toBeVisible();
      // Read from the slide's "n of N" label: below 380px the per-board buttons are hidden.
      const label = (await carousel.locator("article").getAttribute("aria-label")) ?? "";
      const boards = Number(/ of (\d+):/.exec(label)?.[1] ?? 0);
      expect(boards).toBeGreaterThan(1);
      for (let board = 0; board < boards; board += 1) {
        await expect(carousel.locator("article")).toHaveAttribute(
          "aria-label",
          new RegExp(`^${String(board + 1)} of `),
        );
        const results = await new AxeBuilder({ page }).include(".hiw").withTags(TAGS).analyze();
        expect(describe(results), `board ${String(board + 1)} at ${String(width)}px`).toEqual([]);
        const overflow = await page.evaluate(
          () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
        );
        expect(overflow, `board ${String(board + 1)} reflows badly at ${String(width)}px`).toBeLessThanOrEqual(1);
        await carousel.getByRole("button", { name: "Next board" }).click();
      }
    }
  });

  test("the page reflows at 320 CSS pixels without a horizontal scrollbar", async ({ page }) => {
    // WCAG 2.1 "Reflow": 320 CSS pixels wide is what 400% zoom of a 1280px viewport reduces
    // to, and it is the width the spec actually names.
    await page.setViewportSize({ width: 320, height: 800 });
    for (const path of [
      "/",
      "/?view=arbitrage",
      "/?view=data",
      // The in-season boards, which are two charts built after this check existed.
      "/scenario/in-season/?view=ros",
      "/scenario/in-season/?view=opportunity",
      // Five orderings and three chips have to wrap, not clip (ADR-092).
      "/scenario/in-season/?view=opportunity&only=role.momentum.surfaced&opportunity=momentum",
      // Pick of the Week is the widest thing this product draws per unit of content — a
      // portrait column beside a tile grid — so it is the surface most likely to push a
      // number off the edge rather than wrap it (ADR-088).
      "/scenario/in-season/?view=potw",
      "/scenario/in-season/?view=potw&position=te",
      // Start/Sit four deep: four cards, a four-by-four matrix and the ridge chart (ADR-096).
      "/scenario/in-season/?view=startsit&duel=00-0000011.00-0000012.00-0000003.00-0000002",
    ]) {
      await page.goto(path);
      await page.waitForLoadState("networkidle");
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(overflow, `${path} reflows badly at 320px`).toBeLessThanOrEqual(1);

      // …and with every folded panel open (ADR-093). The folded summary rows ellipsise, and
      // the first draft of them pushed this page 164px sideways from inside a clipped row.
      await page.getByRole("button", { name: /^Settings/ }).click();
      const options = page.getByRole("button", { name: /^Options/ });
      if ((await options.count()) > 0) await options.click();
      const open = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(open, `${path} reflows badly at 320px with its panels open`).toBeLessThanOrEqual(1);
    }
  });

  test("the in-season card's micro-charts reflow at 320 pixels too", async ({ page }) => {
    // The card is a `<dialog>` over the page, so the check above never opens one and a
    // three-column meter row inside it could overflow with the page behind it reflowing
    // perfectly. Each meter stacks at the sheet breakpoint; this is the width that proves it.
    await page.setViewportSize({ width: 320, height: 800 });
    await page.goto("/scenario/in-season/?view=ros");
    await page.waitForLoadState("networkidle");
    await page.locator("table.sheet .player-name").first().click();
    const card = page.getByRole("dialog");
    await expect(card).toBeVisible();
    for (const tab of ["Rest of season", "In-season usage"]) {
      await card.getByRole("tab", { name: tab }).click();
      const body = card.locator(".detail-body");
      await expect(body).toBeVisible();
      const overflow = await body.evaluate((node) => node.scrollWidth - node.clientWidth);
      expect(overflow, `${tab} overflows its pane at 320px`).toBeLessThanOrEqual(1);
      const page_ = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(page_, `${tab} reflows badly at 320px`).toBeLessThanOrEqual(1);
    }
  });
});

/*
 * My Leagues (ADR-106): a radio-group league switcher, a roster of slot rows with disclosure
 * buttons, two native dialogs (settings with steppers and radios; the slot picker's combobox),
 * Rising Stars asides and Improve's results — each scanned with the state that renders it,
 * at desktop and phone width.
 */
test.describe("My Leagues", () => {
  test("the empty workspace has no WCAG A or AA violations", async ({ page }) => {
    await page.goto(`${IN_SEASON}?view=myleagues`);
    await expect(page.getByRole("button", { name: "Create a league" })).toBeVisible();
    expect(describe(await scan(page))).toEqual([]);
  });

  for (const width of [1280, 390]) {
    test(`a full workspace — Rising Stars, Improve and an open week — has none at ${String(width)}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await seed(page, [OFFICE, { id: "lg-family01", name: "Family", scoring: "half", roster: {}, rising: true }]);
      await page.goto(`${IN_SEASON}?view=myleagues`);
      await page.getByRole("checkbox", { name: "Rising Stars" }).check();
      await expect(page.locator(".lg-rising-list").first()).toBeVisible();
      await page.getByRole("button", { name: "Find upgrades" }).click();
      await expect(page.getByRole("region", { name: "Upgrade ideas" })).toBeVisible();
      await page.getByRole("button", { name: "Show Bijan Robinson's week" }).click();
      await expect(page.locator(".lg-detail").first()).toBeVisible();
      await page.waitForLoadState("networkidle");
      expect(describe(await scan(page))).toEqual([]);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow).toBeLessThanOrEqual(1);
    });
  }

  test("the settings dialog and the slot picker have none", async ({ page }) => {
    await seed(page, [OFFICE]);
    await page.goto(`${IN_SEASON}?view=myleagues`);
    await page.getByRole("button", { name: "League settings" }).click();
    const settings = page.getByRole("dialog", { name: /Edit Office/ });
    await expect(settings).toBeVisible();
    await expect(settings.getByLabel("League name")).toBeFocused();
    await settings.getByRole("button", { name: "Fewer RB slots" }).click();
    await expect(settings.getByRole("alert")).toBeVisible();
    expect(describe(await scan(page))).toEqual([]);
    await page.keyboard.press("Escape");
    await expect(page.getByRole("button", { name: "League settings" })).toBeFocused();

    await page.getByRole("button", { name: "Add a player to Bench 3" }).click();
    const picker = page.getByRole("dialog");
    await page.keyboard.type("cook");
    await expect(picker.getByRole("option").first()).toBeVisible();
    // The combobox points at the option the arrow keys reached.
    await page.keyboard.press("ArrowDown");
    const active = await picker.getByRole("combobox").getAttribute("aria-activedescendant");
    expect(active).not.toBeNull();
    await expect(picker.locator(`#${active ?? ""}`)).toHaveAttribute("aria-selected", "true");
    expect(describe(await scan(page))).toEqual([]);
  });

  test("the league switcher is one tab stop, arrow keys move between leagues, and every slot action is reachable", async ({
    page,
  }) => {
    await seed(page, [OFFICE, { id: "lg-family01", name: "Family", roster: {} }]);
    await page.goto(`${IN_SEASON}?view=myleagues`);
    const office = page.getByRole("radio", { name: /Office/ });
    await office.focus();
    await page.keyboard.press("ArrowRight");
    const family = page.getByRole("radio", { name: /Family/ });
    await expect(family).toBeFocused();
    await expect(family).toHaveAttribute("aria-checked", "true");
    await expect(office).toHaveAttribute("tabindex", "-1");
    await page.keyboard.press("ArrowLeft");
    await expect(office).toHaveAttribute("aria-checked", "true");
    // Every slot's Edit control is a real button with a name that says which slot it edits.
    const edits = page.getByRole("button", { name: /^(Edit|Add a player to) / });
    expect(await edits.count()).toBeGreaterThanOrEqual(14);
    for (const button of await edits.all()) {
      expect((await button.boundingBox())?.height ?? 0).toBeGreaterThanOrEqual(24);
    }
  });

  test("honours reduced motion", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await seed(page, [OFFICE]);
    await page.goto(`${IN_SEASON}?view=myleagues`);
    await expect(page.locator(".lg-slot").first()).toBeVisible();
    const durations = await page
      .locator(".lg-switch-option, .lg-slot-actions .button, .lg-stepper button")
      .evaluateAll((nodes) => nodes.map((node) => Number.parseFloat(getComputedStyle(node).transitionDuration) || 0));
    expect(Math.max(0, ...durations)).toBeLessThanOrEqual(0.01);
  });
});

/*
 * Win My Matchup (ADR-110): the league's tool tabs, two lineups of slot rows with fix buttons,
 * a result with a chart, a table and a scrollable group table, YOLO's cards, the opponent picker
 * and the pickup confirmation — scanned with each state rendered, at desktop and phone width.
 */
test.describe("Win My Matchup", () => {
  for (const width of [1280, 390]) {
    test(`a simulated matchup with YOLO and a preview has no violations at ${String(width)}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.clock.setFixedTime(new Date("2026-08-22T12:00:00Z"));
      await seed(page, [MATCH]);
      await seedMatchups(page, matchOpponent());
      await page.goto(`${IN_SEASON}?view=myleagues&panel=wmm`);
      await page.getByRole("button", { name: "Simulate" }).click();
      await expect(page.locator(".wmm-headline")).toBeVisible();
      await page.getByRole("checkbox", { name: "YOLO" }).check();
      await page.getByRole("button", { name: "Evaluate changes and pickups" }).click();
      const card = page.getByRole("list", { name: "Potential pickups" }).locator("li").first();
      await card.getByRole("button", { name: "Preview" }).click();
      await expect(page.locator(".wmm-legend[data-side=overlay]")).toBeVisible();
      await page.getByText("Margins as a table").click();
      await page.waitForLoadState("networkidle");
      expect(describe(await scan(page))).toEqual([]);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow).toBeLessThanOrEqual(1);
    });
  }

  test("the opponent picker and the pickup confirmation have none, and the tool tabs follow the arrow keys", async ({ page }) => {
    await page.clock.setFixedTime(new Date("2026-08-22T12:00:00Z"));
    await seed(page, [MATCH]);
    await seedMatchups(page, matchOpponent());
    await page.goto(`${IN_SEASON}?view=myleagues`);
    const lineup = page.getByRole("tab", { name: "Lineup" });
    await lineup.focus();
    await page.keyboard.press("ArrowRight");
    const wmm = page.getByRole("tab", { name: "Win My Matchup" });
    await expect(wmm).toBeFocused();
    await expect(wmm).toHaveAttribute("aria-selected", "true");
    await expect(lineup).toHaveAttribute("tabindex", "-1");
    await expect(page.getByRole("tabpanel", { name: "Win My Matchup" })).toBeVisible();

    await page.getByRole("button", { name: /^Change the opponent's WR 1/ }).click();
    const picker = page.getByRole("dialog");
    await expect(picker.getByRole("combobox")).toBeFocused();
    // Zay Meadows is already their WR 2: offered, and named as a move.
    await page.keyboard.type("zay");
    await expect(picker.getByRole("option", { name: /Zay Meadows.*already entered for the opponent at WR 2/ })).toBeVisible();
    expect(describe(await scan(page))).toEqual([]);
    await page.keyboard.press("Escape");
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toHaveCount(0);

    await page.getByRole("checkbox", { name: "YOLO" }).check();
    await page.getByRole("list", { name: "Potential pickups" }).getByRole("button", { name: "Add to my roster…" }).first().click();
    const confirm = page.getByRole("dialog", { name: /^Add / });
    await expect(confirm.getByRole("checkbox")).toBeFocused();
    expect(describe(await scan(page))).toEqual([]);
    // Every slot action names its slot, and is a usable target.
    await page.keyboard.press("Escape");
    for (const button of await page.locator(".wmm-slot .lg-slot-actions button").all()) {
      expect(((await button.getAttribute("aria-label")) ?? (await button.textContent()) ?? "").length).toBeGreaterThan(3);
      expect((await button.boundingBox())?.height ?? 0).toBeGreaterThanOrEqual(24);
    }
  });

  test("honours reduced motion", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await seed(page, [MATCH]);
    await seedMatchups(page, matchOpponent());
    await page.goto(`${IN_SEASON}?view=myleagues&panel=wmm`);
    await page.getByRole("button", { name: "Simulate" }).click();
    await expect(page.locator(".wmm-headline")).toBeVisible();
    const durations = await page
      .locator(".wmm *")
      .evaluateAll((nodes) => nodes.map((node) => Math.max(Number.parseFloat(getComputedStyle(node).transitionDuration) || 0, Number.parseFloat(getComputedStyle(node).animationDuration) || 0)));
    expect(Math.max(0, ...durations)).toBeLessThanOrEqual(0.01);
  });
});

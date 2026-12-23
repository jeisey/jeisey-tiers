/**
 * The Scorecard in a real browser (ADR-118): what only layout and a pointer can prove. The
 * words, the arithmetic and the states are covered by `web/tests/scorecard.test.tsx`.
 */

import { expect, test } from "@playwright/test";

const SITE = "/scenario/in-season/";

test("opens from its tab, fetching one slice and nothing else", async ({ page }) => {
  await page.goto(SITE);
  await expect(page.locator("table.sheet").first()).toBeVisible();
  const requested: string[] = [];
  page.on("request", (request) => requested.push(new URL(request.url()).pathname));
  await page.getByRole("tab", { name: "Scorecard" }).click();
  await expect(page).toHaveURL(`${SITE}?view=scorecard`);
  await expect(page.locator(".sc-panel")).toHaveCount(3);
  const data = requested.filter((path) => path.includes("/data/"));
  expect(data).toHaveLength(1);
  expect(data[0]).toContain("/serve/scorecard/PPR.");
});

test("a pointer moves a panel's reading to the week under it", async ({ page }) => {
  await page.goto(`${SITE}?view=scorecard`);
  const panel = page.getByRole("slider", { name: "Draft board, right calls by week" });
  await expect(panel).toHaveAttribute("aria-valuenow", "8");
  await panel.scrollIntoViewIfNeeded();
  const box = await panel.boundingBox();
  if (box === null) throw new Error("the panel is not on screen");
  await page.mouse.move(box.x + 40, box.y + 40);
  await expect(panel).toHaveAttribute("aria-valuenow", "1");
  await page.mouse.move(box.x + box.width - 4, box.y + 40);
  await expect(panel).toHaveAttribute("aria-valuenow", "8");
});

test("each mark sits where its number says, and every label stays inside the chart", async ({ page }) => {
  for (const [width, height] of [
    [1440, 900],
    [820, 1000],
    [390, 844],
    [320, 700],
  ] as const) {
    await page.setViewportSize({ width, height });
    await page.goto(`${SITE}?view=scorecard`);
    await expect(page.locator(".sc-panel")).toHaveCount(3);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow, `${String(width)}px`).toBeLessThanOrEqual(0);
    const chart = await page.locator(".sc-rows").boundingBox();
    for (const label of await page.locator(".sc-label").all()) {
      const box = await label.boundingBox();
      expect(box?.x ?? 0).toBeGreaterThanOrEqual(chart?.x ?? 0);
      expect((box?.x ?? 0) + (box?.width ?? 0)).toBeLessThanOrEqual((chart?.x ?? 0) + (chart?.width ?? 0));
    }
    // The draft row: ours at 65%, ADP at 68%, on an axis whose ticks are on the page.
    const at = async (locator: string): Promise<number> => {
      const box = await page.locator(locator).first().boundingBox();
      if (box === null) throw new Error(`${locator} is not on screen`);
      return box.x + box.width / 2;
    };
    const [low, high] = [await at('.sc-tick:text-is("50%")'), await at('.sc-tick:text-is("70%")')];
    expect(await at('.sc-row[data-model="draft"] .sc-mark[data-kind="ours"]')).toBeCloseTo(low + (high - low) * 0.75, -0.5);
    expect(await at('.sc-row[data-model="draft"] .sc-mark[data-kind="rule"]')).toBeCloseTo(low + (high - low) * 0.9, -0.5);
  }
});

test("the final grades are still up once the season is over", async ({ page }) => {
  await page.goto("/scenario/season-complete/");
  await page.getByRole("tab", { name: "Scorecard" }).click();
  await expect(page.getByText("Through week 17")).toBeVisible();
  await expect(page.locator(".sc-panel")).toHaveCount(3);
});

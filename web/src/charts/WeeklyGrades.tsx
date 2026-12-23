/**
 * Right calls week by week: one small panel per model, on one shared pair of axes (ADR-118).
 *
 * Panels rather than one busy plot, because each model answers a different question over
 * different weeks and only the shape of each pair of lines is worth comparing. Ours is the solid
 * line and the simple rule the dashed one, so the pair reads without colour.
 *
 * Each panel is a slider over its graded weeks: pointer, touch or arrow keys move it, and its
 * line of text always states both numbers, so nothing is only in a hover.
 */

import { useMemo, useRef, useState } from "react";

import { useElementWidth } from "../components/useElementWidth";
import type { ScorecardRecord, ScorecardWeek } from "../data/contracts";
import { MODEL_WORDS, YARDSTICK_WORDS, along, formatRate, rateScale, type RateScale } from "../data/scorecard";

const HEIGHT = 132;
const TOP = 8;
const BOTTOM = 20;
const LEFT = 34;
const RIGHT = 10;

export function WeeklyGrades({
  records,
  throughWeek,
}: {
  readonly records: readonly ScorecardRecord[];
  readonly throughWeek: number;
}): React.JSX.Element {
  const scale = useMemo(
    () => rateScale(records.flatMap((record) => record.weeks.flatMap((week) => [week.right_rate, week.yardstick_rate])), 0.1),
    [records],
  );
  return (
    <div className="sc-panels">
      {records.map((record) => (
        // Keyed by its weeks too, so a new preset or position starts on its latest week.
        <Panel
          key={`${record.model}-${record.position}-${String(record.weeks.length)}`}
          record={record}
          scale={scale}
          throughWeek={throughWeek}
        />
      ))}
    </div>
  );
}

function Panel({
  record,
  scale,
  throughWeek,
}: {
  readonly record: ScorecardRecord;
  readonly scale: RateScale;
  readonly throughWeek: number;
}): React.JSX.Element {
  const box = useRef<HTMLDivElement>(null);
  const width = useElementWidth(box, 320);
  const { weeks } = record;
  const [index, setIndex] = useState(weeks.length - 1);
  const words = MODEL_WORDS[record.model];
  const rule = YARDSTICK_WORDS[record.yardstick].short;

  const x = (week: number): number =>
    LEFT + ((width - LEFT - RIGHT) * (week - 1)) / Math.max(1, throughWeek - 1);
  const y = (rate: number): number => TOP + (HEIGHT - TOP - BOTTOM) * (1 - along(scale, rate));
  const selected = weeks[index] ?? weeks[weeks.length - 1];
  if (selected === undefined) return <></>;
  const readout = `Week ${String(selected.week)}: ours ${formatRate(selected.right_rate)}, ${rule} ${formatRate(selected.yardstick_rate)}`;

  const path = (rate: (week: ScorecardWeek) => number): string =>
    weeks.map((week, at) => `${at === 0 ? "M" : "L"}${x(week.week).toFixed(1)},${y(rate(week)).toFixed(1)}`).join("");
  const pick = (event: React.PointerEvent<HTMLDivElement>): void => {
    const at = event.clientX - event.currentTarget.getBoundingClientRect().left;
    let nearest = 0;
    weeks.forEach((week, candidate) => {
      if (Math.abs(x(week.week) - at) < Math.abs(x(weeks[nearest]?.week ?? 0) - at)) nearest = candidate;
    });
    setIndex(nearest);
  };
  const onKeyDown = (event: React.KeyboardEvent): void => {
    const last = weeks.length - 1;
    const next =
      event.key === "ArrowRight" || event.key === "ArrowUp"
        ? index + 1
        : event.key === "ArrowLeft" || event.key === "ArrowDown"
          ? index - 1
          : event.key === "Home"
            ? 0
            : event.key === "End"
              ? last
              : null;
    if (next === null) return;
    event.preventDefault();
    setIndex(Math.min(last, Math.max(0, next)));
  };

  const everyOther = throughWeek > 9;
  return (
    <figure className="sc-panel" data-model={record.model}>
      <figcaption>
        <strong>{words.name}</strong>
        <span>{words.weekly}</span>
      </figcaption>
      <p className="sc-readout">
        <span>{`Week ${String(selected.week)}`}</span>
        <span>
          <i className="sc-key" data-kind="ours" aria-hidden="true" />
          <b>{formatRate(selected.right_rate)}</b> ours
        </span>
        <span>
          <i className="sc-key" data-kind="rule" aria-hidden="true" />
          <b>{formatRate(selected.yardstick_rate)}</b> {rule}
        </span>
      </p>
      <div
        ref={box}
        className="sc-panel-plot"
        role="slider"
        tabIndex={0}
        aria-label={`${words.name}, right calls by week`}
        aria-valuemin={weeks[0]?.week ?? 1}
        aria-valuemax={weeks[weeks.length - 1]?.week ?? 1}
        aria-valuenow={selected.week}
        aria-valuetext={readout}
        onPointerMove={pick}
        onPointerDown={pick}
        onKeyDown={onKeyDown}
      >
        <svg width={width} height={HEIGHT} aria-hidden="true" focusable="false">
          {scale.ticks.map((tick) => (
            <g key={tick} data-coin={tick === 0.5 || undefined}>
              <line className="sc-gridline" x1={LEFT} x2={width - RIGHT} y1={y(tick)} y2={y(tick)} />
              <text className="sc-axis-text" x={LEFT - 6} y={y(tick)} dy="0.32em" textAnchor="end">
                {`${String(Math.round(tick * 100))}%`}
              </text>
            </g>
          ))}
          {Array.from({ length: throughWeek }, (_, at) => at + 1)
            .filter((week) => !everyOther || week % 2 === throughWeek % 2)
            .map((week) => (
              <text key={week} className="sc-axis-text" x={x(week)} y={HEIGHT - 5} textAnchor="middle">
                {week}
              </text>
            ))}
          <line className="sc-crosshair" x1={x(selected.week)} x2={x(selected.week)} y1={TOP} y2={HEIGHT - BOTTOM} />
          <path className="sc-line" data-kind="rule" d={path((week) => week.yardstick_rate)} />
          <path className="sc-line" data-kind="ours" d={path((week) => week.right_rate)} />
          <path className="sc-point" data-kind="rule" d={diamond(x(selected.week), y(selected.yardstick_rate), 5.5)} />
          <circle className="sc-point" data-kind="ours" cx={x(selected.week)} cy={y(selected.right_rate)} r={4.5} />
        </svg>
      </div>
    </figure>
  );
}

function diamond(x: number, y: number, r: number): string {
  return `M${String(x)},${String(y - r)}L${String(x + r)},${String(y)}L${String(x)},${String(y + r)}L${String(x - r)},${String(y)}Z`;
}

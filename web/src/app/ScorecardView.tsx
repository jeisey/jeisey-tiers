/**
 * The Scorecard tab (ADR-118, `docs/UX_SPEC.md` section 6A.24).
 *
 * One question: do our rankings beat what a manager would do without them? The first chart puts
 * each model beside its simple rule on one axis that starts at a coin flip, the second shows the
 * same two numbers week by week, and the table is the definitive equivalent of both.
 *
 * It follows the Scoring and Position controls. It needs no in-season bundle, because the
 * season's final grades outlive the in-season boards.
 */

import "../styles/scorecard.css";

import { useMemo } from "react";

import { WeeklyGrades } from "../charts/WeeklyGrades";
import { Notice, SectionHead } from "../components/primitives";
import type { ScorecardModel, ScorecardRecord, ScorecardVerdict } from "../data/contracts";
import { EM_DASH, formatEasternDate, formatInteger } from "../data/format";
import {
  MODEL_WORDS,
  SCORECARD_MODELS,
  SCORECARD_POSITIONS,
  VERDICT_LABELS,
  YARDSTICK_WORDS,
  along,
  formatGap,
  formatRate,
  gapWords,
  gradesAt,
  positionOf,
  rateScale,
  readScorecard,
  sentence,
  summaryLine,
  type GradedPosition,
  type RateScale,
} from "../data/scorecard";
import { SCORING_LABELS, type AppState } from "../data/state";
import type { ScorecardSource } from "../data/store";

const POSITION_NAMES: Readonly<Record<GradedPosition, string>> = {
  ALL: "All positions",
  QB: "Quarterbacks",
  RB: "Running backs",
  WR: "Wide receivers",
  TE: "Tight ends",
};

/** The verdict's shape, so it never depends on colour: up, down, level. */
const VERDICT_MARKS: Readonly<Record<ScorecardVerdict, string>> = { ahead: "▲", behind: "▼", too_close: "=" };

export function ScorecardView({
  source,
  state,
}: {
  readonly source: ScorecardSource;
  readonly state: AppState;
}): React.JSX.Element {
  const card = useMemo(() => readScorecard(source), [source]);
  const position = positionOf(state.position);
  return (
    <section className="section scorecard" aria-labelledby="scorecard-heading">
      <SectionHead index="01" id="scorecard-heading" title="Scorecard">
        <p className="sc-meta">
          {card.kind === "published" && <span>{`Through week ${String(card.throughWeek)}`}</span>}
          <span>{`${SCORING_LABELS[state.scoring]} scoring`}</span>
          {source.generatedAt !== null && <span>{`Updated ${formatEasternDate(source.generatedAt)}`}</span>}
        </p>
      </SectionHead>
      <p className="sc-define">
        Take any two players at the same position. How often did the one we ranked higher score more? That is a{" "}
        <strong>right call</strong>, and a coin flip gets 50%.
      </p>
      {card.kind === "published" ? (
        <Grades records={card.records} position={position} throughWeek={card.throughWeek} />
      ) : (
        <Notice severity={card.kind === "incompatible" ? "warning" : "info"}>
          <strong>{card.title}</strong> {card.reason}
        </Notice>
      )}
    </section>
  );
}

function Grades({
  records,
  position,
  throughWeek,
}: {
  readonly records: readonly ScorecardRecord[];
  readonly position: GradedPosition;
  readonly throughWeek: number;
}): React.JSX.Element {
  const rows = useMemo(() => gradesAt(records, position), [records, position]);
  const graded = useMemo(() => rows.flatMap(({ record }) => (record === null ? [] : [record])), [rows]);
  const scale = useMemo(
    () => rateScale(graded.flatMap((record) => [record.right_rate, record.yardstick_rate])),
    [graded],
  );
  const firstStart = records.find((record) => record.model === "start_sit")?.weeks[0]?.week ?? null;
  if (graded.length === 0) {
    return <Notice severity="info">{`No ${POSITION_NAMES[position].toLowerCase()} have been graded yet.`}</Notice>;
  }
  return (
    <>
      <p className="sc-summary">{summaryLine(graded)}</p>

      <Legend />
      <div className="sc-rows" role="group" aria-label={`Right calls, ${POSITION_NAMES[position].toLowerCase()}`}>
        <Axis scale={scale} />
        {rows.map(({ model, record }) => (
          <ModelRow key={model} model={model} record={record} scale={scale} />
        ))}
      </div>

      <h3 className="sc-heading">Week by week</h3>
      <WeeklyGrades records={graded} throughWeek={throughWeek} />

      <h3 className="sc-heading" id="scorecard-table-heading">
        Every position
      </h3>
      <GradeTable records={records} position={position} />
      <WeekTable records={graded} position={position} />

      <p className="sc-note">
        The Teams setting changes nothing here.
        {firstStart !== null && firstStart > 1 && ` Start/Sit grades begin at week ${String(firstStart)}, the first week its projections were saved.`}
        {" How each grade is worked out is on the Data tab, under Reading the boards."}
      </p>
    </>
  );
}

function Legend(): React.JSX.Element {
  return (
    <div className="legend sc-legend">
      <span className="legend-item">
        <span className="sc-mark" data-kind="ours" aria-hidden="true" />
        Our model
      </span>
      <span className="legend-item">
        <span className="sc-mark" data-kind="rule" aria-hidden="true" />
        The simple rule: what you could do without us
      </span>
    </div>
  );
}

const percent = (value: number): string => `${(value * 100).toFixed(3)}%`;

function Axis({ scale }: { readonly scale: RateScale }): React.JSX.Element {
  return (
    <div className="sc-axis" aria-hidden="true">
      <div className="sc-plot">
        {scale.ticks.map((tick) => (
          <span key={tick} className="sc-tick" data-coin={tick === 0.5 || undefined} style={{ left: percent(along(scale, tick)) }}>
            {`${String(Math.round(tick * 100))}%`}
          </span>
        ))}
      </div>
    </div>
  );
}

function ModelRow({
  model,
  record,
  scale,
}: {
  readonly model: ScorecardModel;
  readonly record: ScorecardRecord | null;
  readonly scale: RateScale;
}): React.JSX.Element {
  const words = MODEL_WORDS[model];
  return (
    <div className="sc-row" data-model={model}>
      <div className="sc-name">
        <strong>{words.name}</strong>
        <span>{words.against}</span>
      </div>
      {record === null ? (
        <p className="sc-none">Not graded here yet.</p>
      ) : (
        <>
          <Dumbbell record={record} scale={scale} />
          <div className="sc-verdict" data-verdict={record.verdict}>
            <strong>
              <span className="sc-verdict-mark" aria-hidden="true">
                {VERDICT_MARKS[record.verdict]}
              </span>
              {VERDICT_LABELS[record.verdict]}
            </strong>
            <span>{gapWords(record.gap)}</span>
          </div>
        </>
      )}
    </div>
  );
}

/** Two marks on one line. The label above is ours, the one below is the simple rule's. */
function Dumbbell({ record, scale }: { readonly record: ScorecardRecord; readonly scale: RateScale }): React.JSX.Element {
  const ours = along(scale, record.right_rate);
  const rule = along(scale, record.yardstick_rate);
  const { rule: name, short } = YARDSTICK_WORDS[record.yardstick];
  return (
    <div
      className="sc-plot sc-dumbbell"
      role="img"
      aria-label={`Our model ${formatRate(record.right_rate)} right calls. ${sentence(name)} ${formatRate(record.yardstick_rate)}.`}
    >
      {scale.ticks.map((tick) => (
        <span key={tick} className="sc-grid" data-coin={tick === 0.5 || undefined} style={{ left: percent(along(scale, tick)) }} />
      ))}
      <span
        className="sc-link"
        style={{ left: percent(Math.min(ours, rule)), width: percent(Math.abs(ours - rule)) }}
      />
      <span className="sc-mark" data-kind="rule" style={{ left: percent(rule) }} />
      <span className="sc-mark" data-kind="ours" style={{ left: percent(ours) }} />
      <span className="sc-label" data-kind="ours" data-side={ours > 0.5 ? "end" : "start"} style={anchor(ours)}>
        <b>{formatRate(record.right_rate)}</b> ours
      </span>
      <span className="sc-label" data-kind="rule" data-side={rule > 0.5 ? "end" : "start"} style={anchor(rule)}>
        <b>{formatRate(record.yardstick_rate)}</b> <span className="sc-long">{name}</span>
        <span className="sc-short">{short}</span>
      </span>
    </div>
  );
}

/** A label hangs from its mark towards the roomier side, so neither end of the axis clips it. */
function anchor(at: number): React.CSSProperties {
  return at > 0.5 ? { right: percent(1 - at) } : { left: percent(at) };
}

function GradeTable({
  records,
  position,
}: {
  readonly records: readonly ScorecardRecord[];
  readonly position: GradedPosition;
}): React.JSX.Element {
  return (
    <div className="table-scroll" role="region" aria-labelledby="scorecard-table-heading" tabIndex={0}>
      <table className="sheet sc-table">
        <caption>
          Right calls out of 100, on the same pairs of players for both. &ldquo;Likely range&rdquo; is where the
          difference would land 95 times in 100 with a different draw of players; a range that includes zero is too
          close to call.
        </caption>
        <thead>
          <tr>
            <th className="plain" scope="col">Position</th>
            <th className="plain num" scope="col">Ours</th>
            <th className="plain num" scope="col">Simple rule</th>
            <th className="plain num" scope="col">Difference</th>
            <th className="plain num" scope="col">Likely range</th>
            <th className="plain" scope="col">Verdict</th>
            <th className="plain num" scope="col">Pairs graded</th>
          </tr>
        </thead>
        {SCORECARD_MODELS.map((model) => {
          const rows = SCORECARD_POSITIONS.flatMap((at) =>
            records.filter((record) => record.model === model && record.position === at),
          );
          const first = rows[0];
          return first === undefined ? null : (
            <tbody key={model}>
              <tr className="sc-group">
                <th scope="rowgroup" colSpan={7}>
                  {MODEL_WORDS[model].name}
                  <span>{` beside ${YARDSTICK_WORDS[first.yardstick].rule}`}</span>
                </th>
              </tr>
              {rows.map((record) => (
                <tr key={record.position} data-selected={record.position === position}>
                  <th scope="row">{record.position === "ALL" ? "All" : record.position}</th>
                  <td className="num">{formatRate(record.right_rate)}</td>
                  <td className="num">{formatRate(record.yardstick_rate)}</td>
                  <td className="num">{formatGap(record.gap)}</td>
                  <td className="num">{`${formatGap(record.gap_low)} to ${formatGap(record.gap_high)}`}</td>
                  <td className="sc-verdict-cell" data-verdict={record.verdict}>
                    <span className="sc-verdict-mark" aria-hidden="true">
                      {VERDICT_MARKS[record.verdict]}
                    </span>
                    {VERDICT_LABELS[record.verdict]}
                  </td>
                  <td className="num">{formatInteger(record.calls)}</td>
                </tr>
              ))}
            </tbody>
          );
        })}
      </table>
    </div>
  );
}

/** The week-by-week chart as numbers, for the position on screen. */
function WeekTable({
  records,
  position,
}: {
  readonly records: readonly ScorecardRecord[];
  readonly position: GradedPosition;
}): React.JSX.Element {
  const weeks = [...new Set(records.flatMap((record) => record.weeks.map((entry) => entry.week)))].sort((a, b) => a - b);
  return (
    <details className="notice disclosure sc-weeks">
      <summary>{`Week by week, in numbers: ${POSITION_NAMES[position].toLowerCase()}`}</summary>
      <div className="table-scroll" role="region" aria-label="Right calls by week" tabIndex={0}>
        <table className="sheet sc-table">
          <thead>
            <tr>
              <th className="plain" scope="col" rowSpan={2}>Week</th>
              {records.map((record) => (
                <th key={record.model} className="plain" scope="colgroup" colSpan={2}>
                  {MODEL_WORDS[record.model].name}
                </th>
              ))}
            </tr>
            <tr>
              {records.flatMap((record) => [
                <th key={`${record.model}-ours`} className="plain num" scope="col">Ours</th>,
                <th key={`${record.model}-rule`} className="plain num" scope="col">
                  {sentence(YARDSTICK_WORDS[record.yardstick].short)}
                </th>,
              ])}
            </tr>
          </thead>
          <tbody>
            {weeks.map((week) => (
              <tr key={week}>
                <th scope="row">{week}</th>
                {records.flatMap((record) => {
                  const entry = record.weeks.find((candidate) => candidate.week === week);
                  return [
                    <td key={`${record.model}-ours`} className="num">
                      {entry === undefined ? EM_DASH : formatRate(entry.right_rate)}
                    </td>,
                    <td key={`${record.model}-rule`} className="num">
                      {entry === undefined ? EM_DASH : formatRate(entry.yardstick_rate)}
                    </td>,
                  ];
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

/**
 * The application shell.
 *
 * One page, three tabs, state in the URL. The load path splits critical from degradable: a
 * bad `build_metadata.json` or `tiers.json` produces a refusal, while a missing arbitrage,
 * status or projections artifact degrades a feature and leaves every intrinsic number exactly
 * as the build produced it (`docs/DATA_CONTRACTS.md` section 13, `docs/UX_SPEC.md` section 10).
 */

import {
  Suspense,
  lazy,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
} from "react";

import { AvailabilityContext, PanelToggle } from "../components/primitives";
import { PlayerPickerDialog } from "../components/PlayerPickerDialog";
import { boardName, boardSearchPool, chooseSearchPlayer, searchApplies } from "../data/boardSearch";
import { CriticalArtifactError, openSite, type Degradation } from "../data/bundle";
import { selectOpportunityCandidates, signalTeam } from "../data/candidates";
import { easternIsoDate } from "../data/format";
import { cohortAssignment } from "../data/market";
import { selectArbitrageRows, selectTierRows, type ArtifactIndex } from "../data/model";
import { selectPotwBoard, visiblePicks, clampSet } from "../data/potw";
import {
  behaviorMomentum,
  buildRosCohortContext,
  selectRosRows,
  splitActionable,
  type InSeasonBundle,
} from "../data/ros";
import { buildUsageCohort } from "../data/signals";
import {
  matchupYoloKeys,
  requiredKeys,
  risingKeys,
  type DataStore,
  type InsightsSource,
  type OwnershipHistorySource,
  type ScorecardSource,
  type SkillTreeSource,
} from "../data/store";
import { activeLeagueSnapshot, subscribeActiveLeague, subscribeYoloFiles, yoloFilesSnapshot } from "../data/leagueSignal";
import { addToDuel, selectWeekBoard, startableFor } from "../data/duel";
import {
  IN_SEASON_VIEWS,
  SCORING_LABELS,
  SCORING_TO_PRESET,
  leaguePresetId,
  resolveMode,
  resolveView,
  type ResolvedViewId,
  type ScoringValue,
  type TeamCount,
} from "../data/state";
import { TEAM_COUNTS, SCORING_VALUES } from "../data/state";
import { ArbitrageView } from "./ArbitrageView";
import { Controls, SeasonMode, ViewTabs, settingsSummary, type ByeFilterProps } from "./Controls";
import { DataView } from "./DataView";
import { BrandLogo, Masthead } from "./Masthead";
import { OpportunityView } from "./OpportunityView";
import { whyThisWeek } from "../data/whyweek";
import { PlayerDetail, type PlayerDetailData } from "./PlayerDetail";
import { PotwView } from "./PotwView";
import { RosView } from "./RosView";
import { TiersView } from "./TiersView";
import { useAppState } from "./useAppState";

/**
 * The Start/Sit tab and its chart, loaded when the tab is first opened (ADR-096). It is the one
 * view a draft-season reader never opens, and splitting it keeps the entry bundle under the
 * size it was before the tab existed. The arithmetic it shares with the player card
 * (`data/startsit.ts`, `data/duel.ts`) stays in the entry bundle, so the split is a view only.
 */
const StartSitView = lazy(() =>
  import("./StartSitView").then((module) => ({ default: module.StartSitView })),
);

/**
 * The Trade tab and its engine (ADR-100), loaded the same way: only a reader who opens the tab
 * downloads the search. It reads the rest-of-season block the default view already loaded.
 */
const TradeView = lazy(() => import("./TradeView").then((module) => ({ default: module.TradeView })));

/**
 * My Leagues (ADR-106): the reader's saved leagues, lineup, matchups, Improve and Rising Stars.
 * Its view, editors, optimiser and stylesheet load only when the tab is opened; Improve's search
 * loads later still, when it is run.
 */
const MyLeaguesView = lazy(() =>
  import("./MyLeaguesView").then((module) => ({ default: module.MyLeaguesView })),
);

/**
 * Insights (ADR-116): the week's findings. The view, its parser, its charts and its stylesheet
 * load when the tab is opened; its share view and PNG export load later still, when used.
 */
const InsightsView = lazy(() => import("./InsightsView").then((module) => ({ default: module.InsightsView })));

/** Scorecard (ADR-118): how the models are doing. View, parser, charts and styles load with the tab. */
const ScorecardView = lazy(() => import("./ScorecardView").then((module) => ({ default: module.ScorecardView })));

type LoadState =
  | { readonly status: "loading" }
  | { readonly status: "ready"; readonly store: DataStore }
  | { readonly status: "error"; readonly error: CriticalArtifactError };

/**
 * `now` exists for the same reason `Masthead` already accepts one: freshness is measured
 * against the clock, and a test that renders a fixed fixture board must be able to say what
 * time it is. Production never passes it, so the default is the real clock.
 */
export function App({ now }: { readonly now?: Date } = {}): React.JSX.Element {
  const [load, setLoad] = useState<LoadState>({ status: "loading" });
  const { state, setState, replaceState } = useAppState();
  const [selectedPlayerId, setSelectedPlayerId] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    openSite()
      .then((store) => {
        if (!cancelled) setLoad({ status: "ready", store });
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        setLoad({
          status: "error",
          error:
            error instanceof CriticalArtifactError
              ? error
              : new CriticalArtifactError("artifacts", error),
        });
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const onSelect = useCallback((playerId: string) => {
    setSelectedPlayerId(playerId);
  }, []);
  const onCloseDetail = useCallback(() => {
    setSelectedPlayerId(null);
  }, []);

  if (load.status === "loading") {
    return <LoadingBoard />;
  }

  if (load.status === "error") {
    return <CriticalError error={load.error} />;
  }

  return (
    <SiteBoard
      store={load.store}
      state={state}
      setState={setState}
      replaceState={replaceState}
      selectedPlayerId={selectedPlayerId}
      onSelect={onSelect}
      onCloseDetail={onCloseDetail}
      now={now}
    />
  );
}

function LoadingBoard(): React.JSX.Element {
  return (
    <main className="app">
      <p role="status" className="muted" style={{ padding: "2rem 0" }}>
        Loading the board…
      </p>
    </main>
  );
}

/**
 * The served files the open view and card need, fetched as they are needed (ADR-098).
 *
 * The view's own files gate the first paint, exactly as the whole-artifact loader's single
 * promise did; after that a switch of tab, block or card fetches only what that switch adds,
 * and the chrome stays on screen while it does.
 */
function SiteBoard({
  store,
  state,
  setState,
  replaceState,
  selectedPlayerId,
  onSelect,
  onCloseDetail,
  now,
}: {
  readonly store: DataStore;
  readonly state: ReturnType<typeof useAppState>["state"];
  readonly setState: ReturnType<typeof useAppState>["setState"];
  readonly replaceState: ReturnType<typeof useAppState>["replaceState"];
  readonly selectedPlayerId: string | null;
  readonly onSelect: (playerId: string) => void;
  readonly onCloseDetail: () => void;
  readonly now?: Date | undefined;
}): React.JSX.Element {
  // Re-render when anything arrives; what to build from it is decided below.
  useSyncExternalStore(
    useCallback((listener: () => void) => store.subscribe(listener), [store]),
    () => store.version,
  );
  const mode = resolveMode(state.mode, store.rosMetadata?.season_state.product_mode ?? null);
  const view = resolveView(state.view, mode);
  // ADR-106: on My Leagues the active league's scoring and size are the ones in force. They
  // decide which files load from the first render, and the URL is brought into step below so
  // the controls, the card and every tab link afterwards carry the league's preset.
  // The workspace publishes its active league once it has loaded (`data/leagueSignal`); until
  // then no preset-specific file is fetched for it.
  const published = useSyncExternalStore(subscribeActiveLeague, activeLeagueSnapshot, activeLeagueSnapshot);
  const league = view === "myleagues" ? (published ?? null) : null;
  const leagueKnown = view !== "myleagues" || published !== undefined;
  const teams = league?.teams ?? state.teams;
  const scoringValue = league?.scoring ?? state.scoring;
  const leaguePreset = leaguePresetId(teams);
  const scoring = SCORING_TO_PRESET[scoringValue];
  useEffect(() => {
    if (league === null) return;
    if (state.scoring !== league.scoring || state.teams !== league.teams) {
      replaceState({ scoring: league.scoring, teams: league.teams });
    }
  }, [league, state.scoring, state.teams, replaceState]);
  const leagueFiles = leagueKnown && (view !== "myleagues" || league !== null);
  const viewKeys = useMemo(
    () => requiredKeys(store.manifest, { view, leaguePreset, scoring, cardPlayerId: null, leagueFiles, hideBye: state.hideBye }),
    [store, view, leaguePreset, scoring, leagueFiles, state.hideBye],
  );
  // Rising Stars' files: fetched when the active league shows it, never gating the lineup.
  const risingOn = league?.rising === true;
  const risingExtra = useMemo(
    () => (risingOn ? risingKeys(store.manifest, leaguePreset, scoring).filter((key) => !viewKeys.includes(key)) : []),
    [store, risingOn, leaguePreset, scoring, viewKeys],
  );
  // Win My Matchup's YOLO files (ADR-110): the Opportunity rows and the role series, fetched only
  // while its panel is open with YOLO on, never gating the matchup.
  const yoloPublished = useSyncExternalStore(subscribeYoloFiles, yoloFilesSnapshot, yoloFilesSnapshot);
  const yoloOn = league !== null && yoloPublished;
  const yoloExtra = useMemo(
    () => (yoloOn ? matchupYoloKeys(store.manifest, leaguePreset, scoring).filter((key) => !viewKeys.includes(key)) : []),
    [store, yoloOn, leaguePreset, scoring, viewKeys],
  );
  const extraKeys = useMemo(() => [...new Set([...risingExtra, ...yoloExtra])], [risingExtra, yoloExtra]);
  // A failure belongs to the keys it was for, so switching leagues never shows a stale one.
  const extraId = extraKeys.join(",");
  const [extraFailure, setExtraFailure] = useState<{ readonly id: string; readonly error: Error } | null>(null);
  useEffect(() => {
    if (extraKeys.length === 0) return;
    let cancelled = false;
    store.ensure(extraKeys).catch((error: unknown) => {
      if (!cancelled) {
        setExtraFailure({ id: extraKeys.join(","), error: error instanceof Error ? error : new Error(String(error)) });
      }
    });
    return () => {
      cancelled = true;
    };
  }, [store, extraKeys]);
  const nameOf = useCallback((playerId: string) => store.nameFor(playerId), [store]);
  const risingReady = risingOn && store.isLoaded(viewKeys) && store.isLoaded(risingExtra);
  const risingBundle = risingReady ? store.inSeason([...viewKeys, ...risingExtra]) : null;
  const yoloReady = yoloOn && store.isLoaded(viewKeys) && store.isLoaded(yoloExtra);
  const yoloBundle = yoloReady ? store.inSeason([...viewKeys, ...yoloExtra]) : null;
  const cardKeys = useMemo(
    () =>
      selectedPlayerId === null
        ? []
        : requiredKeys(store.manifest, { view, leaguePreset, scoring, cardPlayerId: selectedPlayerId, leagueFiles, hideBye: state.hideBye }),
    [store, view, leaguePreset, scoring, selectedPlayerId, leagueFiles, state.hideBye],
  );
  const [failure, setFailure] = useState<Error | null>(null);
  const [firstPaint, setFirstPaint] = useState(false);
  const viewReady = store.isLoaded(viewKeys);
  const cardReady = store.isLoaded(cardKeys);
  if (viewReady && !firstPaint) setFirstPaint(true);

  useEffect(() => {
    let cancelled = false;
    store.ensure([...viewKeys, ...cardKeys]).catch((error: unknown) => {
      if (!cancelled) setFailure(error instanceof Error ? error : new Error(String(error)));
    });
    return () => {
      cancelled = true;
    };
  }, [store, viewKeys, cardKeys]);

  // Each built from exactly the keys it reads; the store hands back the same object until one
  // of those keys loads, so a card's shard arriving never gives the board a new index.
  const index = store.boardIndex(viewKeys);
  const inSeason = store.inSeason(viewKeys);
  const cohorts = store.inSeason(cardKeys);
  // ADR-107: built once per store; nothing loads until a reader opens the tree.
  const skillTree = useMemo(() => store.skillTreeSource(), [store]);
  // ADR-112: likewise, nothing loads until a reader activates a card's In-season usage.
  const ownershipHistory = useMemo(() => store.ownershipHistorySource(), [store]);
  // A shard is immutable once loaded, so the card's records are fixed by these inputs.
  const card = useMemo(
    () =>
      selectedPlayerId === null || !cardReady
        ? null
        : store.cardData(leaguePreset, scoring, selectedPlayerId),
    [store, selectedPlayerId, cardReady, leaguePreset, scoring],
  );

  if (!firstPaint && failure === null) return <LoadingBoard />;

  return (
    <Board
      leagueView={{
        name: league?.name ?? null,
        known: leagueKnown,
        loadedFor: { scoring: scoringValue, teams },
        risingBundle,
        risingRequested: risingOn,
        risingFailure: extraFailure?.id === extraId && risingOn ? extraFailure.error : null,
        yoloBundle,
        yoloRequested: yoloOn,
        yoloFailure: extraFailure?.id === extraId && yoloOn ? extraFailure.error : null,
        nameOf,
      }}
      index={index}
      inSeason={inSeason}
      degradations={store.degradations}
      state={state}
      setState={setState}
      selectedPlayerId={selectedPlayerId}
      onSelect={onSelect}
      onCloseDetail={onCloseDetail}
      now={now}
      panelReady={viewReady}
      failure={failure}
      card={card}
      cohorts={cohorts}
      skillTree={skillTree}
      ownershipHistory={ownershipHistory}
      byeFilter={byeFilterFor(view, store)}
      insights={view === "insights" ? store.insightsSource(scoring) : null}
      scorecard={store.scorecardSource(scoring)}
    />
  );
}

/** What My Leagues needs beyond an ordinary view's props (ADR-106). */
interface LeagueViewInputs {
  /** The active league's name while My Leagues is open, else null. */
  readonly name: string | null;
  /** The workspace has said which league is active (or that there is none). */
  readonly known: boolean;
  /** The bundle with Rising Stars' files, once they are loaded; null otherwise. */
  /** The scoring and size the view's files were chosen for: a league is ready only on its own. */
  readonly loadedFor: { readonly scoring: ScoringValue; readonly teams: TeamCount };
  readonly risingBundle: InSeasonBundle | null;
  readonly risingRequested: boolean;
  readonly risingFailure: Error | null;
  /** The bundle with Win My Matchup's YOLO files, once they are loaded; null otherwise. */
  readonly yoloBundle: InSeasonBundle | null;
  readonly yoloRequested: boolean;
  readonly yoloFailure: Error | null;
  readonly nameOf: (playerId: string) => string | null;
}

function Board({
  leagueView,
  index,
  inSeason,
  degradations,
  state,
  setState,
  selectedPlayerId,
  onSelect,
  onCloseDetail,
  now,
  panelReady,
  failure,
  card,
  cohorts,
  skillTree,
  ownershipHistory,
  byeFilter,
  insights,
  scorecard,
}: {
  readonly leagueView: LeagueViewInputs;
  /** The Insights feed's rows and metadata while its tab is open (ADR-116), else null. */
  readonly insights: InsightsSource | null;
  /** The models' grades (ADR-118). Independent of the in-season bundle: it outlives the season. */
  readonly scorecard: ScorecardSource;
  /** ADR-115: the bye filter's control on the two boards it applies to. */
  readonly byeFilter: ByeFilterProps | undefined;
  /** The Skill Tree's on-demand loader (ADR-107), or null when the build published none. */
  readonly skillTree: SkillTreeSource | null;
  /** The ESPN history's on-demand loader (ADR-112), or null when the build published none. */
  readonly ownershipHistory: OwnershipHistorySource | null;
  /**
   * The in-season bundle built from the card's own keys: the blocks and populations a card's
   * cohort strips place one player among (ADR-098). Null before kickoff.
   */
  readonly cohorts: InSeasonBundle | null;
  /** Every served file the open view reads is loaded (ADR-098). */
  readonly panelReady: boolean;
  /** A served file failed to load; the panel says so rather than drawing a partial board. */
  readonly failure: Error | null;
  /** The open card's records, from its shard; null until it has loaded. */
  readonly card: ReturnType<DataStore["cardData"]>;
  readonly index: ArtifactIndex;
  /** The in-season bundle, or null before kickoff. See `LoadedBundle.inSeason`. */
  readonly inSeason: InSeasonBundle | null;
  readonly degradations: readonly Degradation[];
  readonly state: ReturnType<typeof useAppState>["state"];
  readonly setState: ReturnType<typeof useAppState>["setState"];
  readonly selectedPlayerId: string | null;
  readonly onSelect: (playerId: string) => void;
  readonly onCloseDetail: () => void;
  /**
   * Injected only by tests; the masthead's freshness clock (see `App`). Spelled
   * `| undefined` because `exactOptionalPropertyTypes` distinguishes an absent
   * property from a present one holding `undefined`, and `App` forwards the latter.
   */
  readonly now?: Date | undefined;
}): React.JSX.Element {
  const metadata = index.metadata;
  const buildDate = easternIsoDate(metadata.generated_at_utc);

  // The mode in force, and the panel it resolves to. Derived from the season state the build
  // recorded — which is derived from the NFL schedule, never from a date in this file —
  // unless the reader has overridden it, in which case the override wins and is in the URL.
  const mode = resolveMode(state.mode, inSeason?.derivedMode ?? null);
  const view = resolveView(state.view, mode);
  // ADR-101: the availability policy's reader for every in-season panel's rows.
  const availabilityReader = useMemo(
    () => (inSeason === null ? null : (playerId: string) => inSeason.availabilityFor(playerId)),
    [inSeason],
  );

  // The season, as distinct from the boards this build holds. The draft build records it
  // because the draft build always runs, which is the only way the page can know the season
  // has started while no rest-of-season bundle exists (ADR-079).
  const buildSeason = metadata.season_state ?? null;
  const awaitingFirstRos =
    inSeason === null &&
    buildSeason !== null &&
    buildSeason.state !== null &&
    buildSeason.state !== "preseason_draft" &&
    !buildSeason.ros_board_expected;

  // Only offer a control value the build actually published; a preset with no rows would
  // otherwise present as an empty board rather than as an option that does not exist.
  const { availableScoring, availableTeams } = useMemo(() => {
    const scoring = new Set<ScoringValue>();
    const teams = new Set<TeamCount>();
    for (const block of index.availableBlocks()) {
      for (const value of SCORING_VALUES) {
        if (SCORING_TO_PRESET[value] === block.scoring) scoring.add(value);
      }
      for (const count of TEAM_COUNTS) {
        if (leaguePresetId(count) === block.leaguePreset) teams.add(count);
      }
    }
    return { availableScoring: scoring, availableTeams: teams };
  }, [index]);

  const openData = useCallback(() => {
    setState({ view: "data" });
  }, [setState]);

  /*
    The phone's settings panel (ADR-093). Closed by default: the sticky bar a phone carries
    while the board scrolls is one summary row and the tabs, and the controls are one tap
    away. Local state rather than URL state, because it is chrome and not board — a shared
    link names a board, and should not open someone else's panel. Above the sheet breakpoint
    the stylesheet ignores it and every control is on screen, exactly as before.
  */
  const [settingsOpen, setSettingsOpen] = useState(false);
  const settingsToggle = useRef<HTMLButtonElement>(null);
  const toggleSettings = useCallback(() => {
    setSettingsOpen((open) => !open);
  }, []);
  // Escape closes the panel and returns focus to the row that opened it — but only where
  // there is a panel to close.
  const onSettingsKeyDown = useCallback(
    (event: React.KeyboardEvent<HTMLDivElement>) => {
      if (event.key !== "Escape" || event.isDefaultPrevented() || !settingsOpen) return;
      const toggle = settingsToggle.current;
      if (toggle === null || toggle.getClientRects().length === 0) return;
      event.preventDefault();
      setSettingsOpen(false);
      toggle.focus();
    },
    [settingsOpen],
  );

  /*
    The board search (ADR-111): a dialog over the open board's rows. Whether it is open is
    chrome, not board state, so it is not in the URL; what it applies is. The note says what
    else a choice changed (a filter that would have hidden him), for as long as that search is
    the one applied — back, forward or a new search retire it.
  */
  const searchable = searchApplies(view, inSeason);
  const [searchOpen, setSearchOpen] = useState(false);
  // A view with no search (reached by Back while the dialog was open) closes it for good, so it
  // never reappears on a later return.
  if (searchOpen && !searchable) setSearchOpen(false);
  const [searchNote, setSearchNote] = useState<{ readonly search: string; readonly text: string } | null>(null);
  const searchTrigger = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const openSearch = useCallback(() => {
    setSearchOpen(true);
  }, []);
  const closeSearch = useCallback(() => {
    setSearchOpen(false);
  }, []);
  const clearSearch = useCallback(() => {
    setState({ search: "" });
    // The Clear button goes with the search; focus goes to the trigger, or — when the trigger
    // is folded away on a phone and cannot take it — to the board.
    const trigger = searchTrigger.current;
    trigger?.focus();
    if (trigger === null || document.activeElement !== trigger) panel.current?.focus({ preventScroll: true });
  }, [setState]);

  /**
   * `/` opens the search — the shortcut the trigger's key hint advertises. It is ignored
   * whenever the keystroke could be text (any modifier, any form control, any editable
   * element) and whenever a dialog is already open, so a reader typing in a card, a league
   * editor or the search itself never loses the character, and dialogs never stack.
   */
  useEffect(() => {
    if (!searchable) return;
    const onKeyDown = (event: KeyboardEvent): void => {
      if (event.key !== "/" || event.metaKey || event.ctrlKey || event.altKey || event.defaultPrevented) return;
      const active = document.activeElement;
      if (
        active instanceof HTMLInputElement ||
        active instanceof HTMLTextAreaElement ||
        active instanceof HTMLSelectElement ||
        (active instanceof HTMLElement && active.isContentEditable) ||
        document.querySelector("dialog[open]") !== null
      ) {
        return;
      }
      event.preventDefault();
      // Focus the trigger first, so the dialog hands focus back to it on close. A trigger
      // folded into the phone's settings panel cannot take focus, and focus stays where it was.
      searchTrigger.current?.focus();
      setSearchOpen(true);
    };
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [searchable]);

  /**
   * The row count beside the navigation, from the design source.
   *
   * `shown` is what the current filters select and `total` is what the build published for the
   * active preset. Both are counts of artifact rows; the Data view has no board and shows
   * none. This is a filter readout, not a derived quantity.
   */
  const rowCount = useMemo(() => {
    if (!panelReady) return undefined;
    const leaguePreset = leaguePresetId(state.teams);
    const scoring = SCORING_TO_PRESET[state.scoring];
    if (view === "tiers") {
      return {
        shown: selectTierRows(index, state).length,
        total: index.tiersFor(leaguePreset, scoring).length,
      };
    }
    if (view === "arbitrage" && index.hasArbitrage) {
      return {
        shown: selectArbitrageRows(index, state).length,
        total: index.arbitrageFor(leaguePreset, scoring).length,
      };
    }
    if (view === "ros" && inSeason !== null) {
      return {
        // The actionable board's rows (ADR-101): a held-back player is not "shown".
        shown: splitActionable(selectRosRows(inSeason, state), state.unavailable, state.search).shown.length,
        total: inSeason.rosFor(leaguePreset, scoring).length,
      };
    }
    if (view === "opportunity" && inSeason !== null) {
      return {
        shown: selectOpportunityCandidates(inSeason, state).candidates.length,
        total: inSeason.opportunityFor(leaguePreset, scoring).length,
      };
    }
    if (view === "startsit" && inSeason !== null) {
      // Board rows the filters select against the week's published projections for this
      // scoring preset: the same "shown of published" readout every other board prints.
      return {
        shown: selectWeekBoard(inSeason, state, "median").length,
        total: inSeason.weeklyFor(scoring).length,
      };
    }
    if (view === "potw" && inSeason !== null) {
      // Picks on screen against picks in the whole set. The readout is the same "what the
      // filters select of what the build produced" it is on every other board; here the
      // denominator is a set rather than a board, because a set is what the view publishes.
      const board = selectPotwBoard(inSeason, state);
      const set = board.sets[clampSet(state.set, board) - 1];
      return set === undefined
        ? { shown: 0, total: 0 }
        : { shown: visiblePicks(set, state.position).length, total: set.picks.length };
    }
    return undefined;
  }, [index, inSeason, state, view, panelReady]);

  const detail: PlayerDetailData | null = useMemo(() => {
    // The card opens once its shard is in (ADR-098): every per-player record below is read
    // from it, so the card is the same whichever board it was opened from. Flags that say what
    // the build *published*, and the cohorts a value is placed among, come from the boards.
    if (selectedPlayerId === null || card === null) return null;
    const leaguePreset = leaguePresetId(state.teams);
    const scoring = SCORING_TO_PRESET[state.scoring];
    const own = card.inSeason;
    const ros = own?.rosRecordFor(leaguePreset, scoring, selectedPlayerId) ?? null;
    const opportunity = own?.opportunityRecordFor(leaguePreset, scoring, selectedPlayerId) ?? null;
    // ADR-102: an off-roster player with no model output has an Opportunity row of his own —
    // identity, club and behaviour — and no value anywhere; the card says so rather than zero.
    const unprojected = own?.unprojectedRecordFor(leaguePreset, scoring, selectedPlayerId) ?? null;
    const usage = own?.usageFor(selectedPlayerId) ?? null;
    const weekly = own?.weeklyRecordFor(scoring, selectedPlayerId) ?? null;
    return {
      playerId: selectedPlayerId,
      tier: card.index.tierFor(leaguePreset, scoring, selectedPlayerId),
      arbitrage: card.index.arbitrageRecordFor(leaguePreset, scoring, selectedPlayerId),
      status: card.index.statusFor(selectedPlayerId),
      // Null whenever the build published no portrait for him, which is ordinary. The card
      // draws a monogram and nothing else about it changes (ADR-087).
      headshotUrl: card.index.headshotFor(selectedPlayerId)?.image_url ?? null,
      projection: card.index.projectionFor(scoring, selectedPlayerId),
      ros,
      rosDisclosures: inSeason?.metadata.disclosures ?? null,
      // ADR-105: his season to date, from the season-actuals slice the card's keys load — the
      // same records every table and the RoS chart read, so the numbers cannot differ.
      season: cohorts === null ? null : cohorts.seasonStandingFor(scoring, selectedPlayerId),
      seasonMeta:
        cohorts === null
          ? null
          : {
              scoringLabel: SCORING_LABELS[state.scoring],
              throughWeek: cohorts.metadata.season_actuals?.through_week ?? cohorts.throughWeek,
              population: cohorts.metadata.season_actuals?.population ?? null,
              comparison: cohorts.metadata.season_actuals?.definitions.comparison ?? null,
              modelDifference: cohorts.metadata.season_actuals?.definitions.model_difference ?? null,
            },
      /*
        What a published number means, against the rows it was published beside.

        Computed from the block rather than from `selectRosRows`, deliberately: the reader's
        position filter is a question about what to show, not about what a player's interval
        width compares with, and a cohort that moved when the filter did would be a reading
        about the control. Assembled in `data/ros` rather than in the card, so the card stays a
        renderer and the rule has one home and one test.
      */
      rosCohort:
        cohorts === null || ros === null
          ? null
          : buildRosCohortContext(cohorts, leaguePreset, scoring, ros, opportunity),
      // The in-season panel's own inputs.
      //
      // `inSeason` is keyed off the *view*, not the mode. The card belongs to the board the
      // row was clicked on: a row on the Tier Board is a draft-model row and its market
      // comparison is the draft market, whatever month it is. Keying it off the mode instead
      // gave the draft board an in-season card in November — which is also how ADR-079's two
      // lifecycle windows, in-season with no board at all, end up correct here for free.
      opportunity: opportunity ?? unprojected,
      behavior: inSeason?.metadata.behavior ?? null,
      // The signal layer (ADR-091). The usage record names the team whose next game is read;
      // the rest-of-season row's team is the fallback for a player with no usage record.
      usage,
      usageCohort:
        cohorts === null || usage === null
          ? null
          : buildUsageCohort(cohorts.usageCohortRecords, usage, scoring),
      usagePublished: inSeason?.hasUsage ?? false,
      matchup: cohorts?.matchupFor(signalTeam(usage, ros?.team, opportunity?.team)) ?? null,
      matchupsPublished: inSeason?.hasMatchups ?? false,
      signals: inSeason?.metadata.signals ?? null,
      momentum: own === null ? null : behaviorMomentum(own, selectedPlayerId),
      seriesPublished: inSeason?.hasBehaviorSeries ?? false,
      // ADR-112: his ESPN reading from the card shard, and the build's account of it.
      espn: own === null ? null : own.espnFor(selectedPlayerId),
      espnMeta: own?.metadata.espn_ownership ?? null,
      inSeason: IN_SEASON_VIEWS.includes(view) && inSeason !== null,
      // ADR-101: the policy's reading from the card's own shard (status, ROS row, report).
      availability: own?.availabilityFor(selectedPlayerId) ?? null,
      // The weekly start/sit layer (ADR-096): shown on an in-season card only.
      weekly,
      weeklyWhy:
        weekly === null
          ? null
          : whyThisWeek(
              weekly,
              cohorts?.weeklyContextFor(weekly.team) ?? null,
              cohorts?.weeklyContextFor(weekly.game?.opponent ?? null) ?? null,
            ),
      weeklyMeta: inSeason?.metadata.weekly ?? null,
      weeklyStartable: startableFor(weekly, inSeason?.metadata.weekly, leaguePreset, scoring),
      inDuel: state.duel.includes(selectedPlayerId),
      marketAvailable: index.hasArbitrage,
      cohortExact: cohortAssignment(metadata, scoring, state.teams)?.exact ?? null,
      // Every market's retained history for this player. The card picks which of them to
      // draw from the selection; passing the *selection* into the index is what made the
      // cross view look up a `cross` source that no capture ever produced (ADR-081).
      market: state.market,
      trendSeries: card.index.trendSeriesFor(leaguePreset, scoring, selectedPlayerId),
    };
  }, [
    index,
    inSeason,
    card,
    cohorts,
    metadata,
    view,
    selectedPlayerId,
    state.scoring,
    state.teams,
    state.market,
    state.duel,
  ]);

  // From a card to the comparison: add him (a full comparison is left as it is) and go.
  const onCompare = useCallback(
    (playerId: string) => {
      setState({
        view: "startsit",
        duel: addToDuel(state.duel, playerId),
      });
      onCloseDetail();
    },
    [setState, state.duel, onCloseDetail],
  );

  return (
    <>
      <a className="skip-link" href="#board">
        Skip to the board
      </a>
      <div className="app">
        <Masthead metadata={metadata} now={now} />

        {/*
          One sticky block. On a phone it is the summary row and the tabs, with every control
          folded between them until the row is tapped; above the sheet breakpoint the row is
          not rendered, nothing is sticky, and the season-mode band, the controls and the tabs
          stack exactly as they always have (ADR-093).
        */}
        <div className="sticky-controls">
          <PanelToggle
            className="settings-toggle"
            label="Settings"
            items={settingsSummary(state, inSeason !== null, leagueView.name, byeFilter !== undefined)}
            open={settingsOpen}
            controls="board-settings"
            onToggle={toggleSettings}
            toggleRef={settingsToggle}
          />
          <div
            id="board-settings"
            className="board-settings phone-panel"
            data-open={settingsOpen}
            onKeyDown={onSettingsKeyDown}
          >
            <SeasonMode
              mode={state.mode}
              resolved={mode}
              throughWeek={inSeason?.throughWeek ?? null}
              available={inSeason !== null}
              onChange={(next) => {
                setState({ mode: next });
              }}
            />
            <Controls
              state={state}
              onChange={setState}
              availableScoring={availableScoring}
              availableTeams={availableTeams}
              search={
                searchable
                  ? { value: state.search, onOpen: openSearch, triggerRef: searchTrigger }
                  : undefined
              }
              league={view === "myleagues" ? leagueView.name : null}
              byeFilter={byeFilter}
            />
          </div>
          <ViewTabs
            view={view}
            mode={mode}
            arbitrageAvailable={index.hasArbitrage}
            graded={scorecard.published}
            rowCount={rowCount}
            onChange={(next) => {
              // The share view belongs to the Insights tab; leaving the tab closes it.
              setState(state.share === "" || next === "insights" ? { view: next } : { view: next, share: "" });
            }}
          />
        </div>

        <main id="board">
          {awaitingFirstRos && (
            <AwaitingFirstRosBoard
              note={buildSeason?.note ?? ""}
              complete={buildSeason?.state === "season_complete"}
            />
          )}
          <div
            ref={panel}
            role="tabpanel"
            id={`panel-${view}`}
            aria-labelledby={`tab-${view}`}
            tabIndex={-1}
          >
            {searchable && panelReady && state.search !== "" && (
              <ActiveSearch
                search={state.search}
                note={searchNote?.search === state.search ? searchNote.text : null}
                onChange={openSearch}
                onClear={clearSearch}
              />
            )}
            <AvailabilityContext.Provider
              value={inSeason !== null && IN_SEASON_VIEWS.includes(view) ? availabilityReader : null}
            >
            {!panelReady && view !== "myleagues" && <PanelLoading failure={failure} />}
            {panelReady && view === "tiers" && (
              <TiersView
                index={index}
                state={state}
                onChange={setState}
                onSelect={onSelect}
                selectedPlayerId={selectedPlayerId}
                buildDate={buildDate}
              />
            )}
            {panelReady && view === "arbitrage" && (
              <ArbitrageView
                index={index}
                state={state}
                onChange={setState}
                onSelect={onSelect}
                selectedPlayerId={selectedPlayerId}
                buildDate={buildDate}
                available={index.hasArbitrage}
                onOpenData={openData}
              />
            )}
            {panelReady && view === "ros" &&
              (inSeason === null ? (
                <NoInSeasonBundle />
              ) : (
                <RosView
                  bundle={inSeason}
                  state={state}
                  onChange={setState}
                  onSelect={onSelect}
                  selectedPlayerId={selectedPlayerId}
                />
              ))}
            {panelReady && view === "opportunity" &&
              (inSeason === null ? (
                <NoInSeasonBundle />
              ) : (
                <OpportunityView
                  bundle={inSeason}
                  state={state}
                  onChange={setState}
                  onSelect={onSelect}
                  selectedPlayerId={selectedPlayerId}
                />
              ))}
            {panelReady && view === "startsit" &&
              (inSeason === null ? (
                <NoInSeasonBundle />
              ) : (
                <Suspense
                  fallback={
                    <section className="section startsit" aria-busy="true">
                      <p className="startsit-loading">Loading Start/Sit…</p>
                    </section>
                  }
                >
                  <StartSitView
                    bundle={inSeason}
                    state={state}
                    onChange={setState}
                    onSelect={onSelect}
                    now={now}
                  />
                </Suspense>
              ))}
            {panelReady && view === "trade" &&
              (inSeason === null ? (
                <NoInSeasonBundle />
              ) : (
                <Suspense
                  fallback={
                    <section className="section trade" aria-busy="true">
                      <p className="startsit-loading">Loading Trade…</p>
                    </section>
                  }
                >
                  <TradeView bundle={inSeason} state={state} onChange={setState} onSelect={onSelect} />
                </Suspense>
              ))}
            {view === "myleagues" &&
              (inSeason === null ? (
                panelReady ? <NoInSeasonBundle /> : <PanelLoading failure={failure} />
              ) : (
                <Suspense
                  fallback={
                    <section className="section leagues" aria-busy="true">
                      <p className="startsit-loading">Loading My Leagues…</p>
                    </section>
                  }
                >
                  <MyLeaguesView
                    bundle={inSeason}
                    ready={panelReady && leagueView.known}
                    loadedFor={leagueView.loadedFor}
                    failure={failure}
                    risingBundle={leagueView.risingBundle}
                    risingRequested={leagueView.risingRequested}
                    risingFailure={leagueView.risingFailure}
                    yoloBundle={leagueView.yoloBundle}
                    yoloRequested={leagueView.yoloRequested}
                    yoloFailure={leagueView.yoloFailure}
                    state={state}
                    onChange={setState}
                    onSelect={onSelect}
                    nameOf={leagueView.nameOf}
                    availableScoring={availableScoring}
                    availableTeams={availableTeams}
                    now={now}
                  />
                </Suspense>
              ))}
            {panelReady && view === "insights" &&
              (inSeason === null || insights === null ? (
                <NoInSeasonBundle />
              ) : (
                <Suspense
                  fallback={
                    <section className="section" aria-busy="true">
                      <p className="startsit-loading">Loading Insights…</p>
                    </section>
                  }
                >
                  <InsightsView
                    bundle={inSeason}
                    source={insights}
                    state={state}
                    onChange={setState}
                    onSelect={onSelect}
                    now={now}
                  />
                </Suspense>
              ))}
            {panelReady && view === "potw" &&
              (inSeason === null ? (
                <NoInSeasonBundle />
              ) : (
                <PotwView
                  bundle={inSeason}
                  state={state}
                  onChange={setState}
                  onSelect={onSelect}
                  selectedPlayerId={selectedPlayerId}
                  headshotFor={(playerId) => index.headshotFor(playerId)?.image_url ?? null}
                />
              ))}
            {panelReady && view === "scorecard" && (
              <Suspense
                fallback={
                  <section className="section" aria-busy="true">
                    <p className="startsit-loading">Loading Scorecard…</p>
                  </section>
                }
              >
                <ScorecardView source={scorecard} state={state} />
              </Suspense>
            )}
            {panelReady && view === "data" && (
              <DataView
                index={index}
                inSeason={inSeason}
                state={state}
                degradations={degradations}
                now={now}
              />
            )}
            </AvailabilityContext.Provider>
          </div>
        </main>

        <footer className="footer">
          <span>
            {/* The models actually behind what is on screen. In-season the board is served by
                a different model with a different horizon, and naming only the draft one here
                would attribute a rest-of-season number to a model that never produced it. */}
            {mode === "in_season" && inSeason !== null
              ? `${inSeason.metadata.ros_model_version} · ${inSeason.metadata.methodology_version}`
              : `${metadata.intrinsic_model_version} · ${metadata.arbitrage_method_version ?? "no arbitrage"}`}{" "}
            · build {metadata.build_id}
          </span>
          <span>
            Intrinsic tiers use no market or expert-rank input. Injury status decides what is
            recommended, never a model number.
          </span>
          <span>
            Data: nflverse, ffopportunity, MyFantasyLeague, Fantasy Football Calculator, Sleeper
            (non-commercial), NWS, Open-Meteo (CC BY 4.0). Free, no ads.
          </span>
        </footer>
      </div>

      {searchOpen && searchable && (
        <BoardSearchDialog
          view={view}
          index={index}
          inSeason={inSeason}
          state={state}
          ready={panelReady}
          onClose={closeSearch}
          onApply={(patch, note) => {
            setSearchNote(note === null || patch.search === undefined ? null : { search: patch.search, text: note });
            setState(patch);
            setSearchOpen(false);
          }}
        />
      )}

      <PlayerDetail
        data={detail}
        onClose={onCloseDetail}
        onOpenData={openData}
        onCompare={inSeason?.hasWeekly === true ? onCompare : undefined}
        skillTree={skillTree}
        ownershipHistory={ownershipHistory}
      />
    </>
  );
}

/**
 * The board search's dialog (ADR-111). Its pool is built when it opens, from the rows the open
 * board already holds; until they have loaded it says so rather than listing nothing.
 */
function BoardSearchDialog({
  view,
  index,
  inSeason,
  state,
  ready,
  onClose,
  onApply,
}: {
  readonly view: ReturnType<typeof resolveView>;
  readonly index: ArtifactIndex;
  readonly inSeason: InSeasonBundle | null;
  readonly state: ReturnType<typeof useAppState>["state"];
  readonly ready: boolean;
  readonly onClose: () => void;
  readonly onApply: (patch: Partial<ReturnType<typeof useAppState>["state"]>, note: string | null) => void;
}): React.JSX.Element {
  const { teams, scoring } = state;
  const pool = useMemo(
    () => (ready ? boardSearchPool(view, index, inSeason, { teams, scoring }) : null),
    [ready, view, index, inSeason, teams, scoring],
  );
  const board = boardName(view, inSeason);
  return (
    <PlayerPickerDialog
      title="Search players"
      label={`Search players on ${board}`}
      help={`Choose a player to show him on ${board}, or press Enter to show every match.`}
      pool={pool}
      poolName={board}
      initialQuery={state.search}
      onPick={(entry) => {
        const choice = chooseSearchPlayer(entry, state, view, inSeason);
        onApply(choice.patch, choice.note);
      }}
      onApply={(query) => {
        onApply({ search: query.slice(0, 64) }, null);
      }}
      onClose={onClose}
    />
  );
}

/**
 * The applied search, on the board it filters (ADR-111): what it is, what else choosing it
 * changed, and one action to change it and one to clear it. Outside the settings panel, so a
 * phone reader can clear a search without unfolding anything.
 */
function ActiveSearch({
  search,
  note,
  onChange,
  onClear,
}: {
  readonly search: string;
  readonly note: string | null;
  readonly onChange: () => void;
  readonly onClear: () => void;
}): React.JSX.Element {
  return (
    <div className="active-search">
      <p className="active-search-text">
        <span className="active-search-label">Search</span> <strong>{`“${search}”`}</strong>
        {note !== null && <span className="active-search-note">{` ${note}`}</span>}
      </p>
      <span className="active-search-actions">
        <button type="button" className="button-link" aria-haspopup="dialog" onClick={onChange}>
          Change
        </button>
        <button type="button" className="button-link" onClick={onClear}>
          Clear search
        </button>
      </span>
    </div>
  );
}

/**
 * What an in-season tab shows when there is no in-season bundle.
 *
 * Reachable two ways, and both are ordinary rather than broken: a link to `?view=ros` opened
 * before kickoff, and an in-season refresh that failed its gate so the previous deploy stayed.
 * Either way the draft board beside it is correct and current, which is what the message says.
 */
/**
 * The season has started and there is no rest-of-season board yet.
 *
 * Two ordinary windows produce it: the days between the first kickoff and the first published
 * week, and the weeks after the last scored one. In both the draft board on screen is the
 * only board that exists, and it is correct — what would not be correct is letting the page
 * imply the season has not begun. The build's own sentence is rendered rather than a sentence
 * written here, so the page cannot describe a state the build did not report (ADR-079).
 */
function AwaitingFirstRosBoard({
  note,
  complete,
}: {
  readonly note: string;
  readonly complete: boolean;
}): React.JSX.Element {
  return (
    <div className="notice season-notice" data-severity="info" role="note">
      <strong>
        {complete ? "The fantasy season is over." : "The regular season has started."}
      </strong>{" "}
      {note === ""
        ? "The first rest-of-season board is published once a completed week's upstream data is available."
        : `${note.charAt(0).toUpperCase()}${note.slice(1)}.`}{" "}
      The draft board below is unaffected and current.
    </div>
  );
}

/**
 * The open view's files are on their way, or one of them could not be read.
 *
 * A failure here is almost always a deploy that landed while the page was open: the manifest
 * this page read names files the new deploy replaced. Reloading reads the new manifest, and
 * nothing from either deploy is ever mixed into one board.
 */
function PanelLoading({ failure }: { readonly failure: Error | null }): React.JSX.Element {
  if (failure === null) {
    return (
      <section className="section" aria-busy="true">
        <p role="status" className="muted">
          Loading…
        </p>
      </section>
    );
  }
  return (
    <section className="section">
      <div className="notice" data-severity="error" role="alert">
        <strong>This part of the board could not be loaded.</strong>
        <p style={{ marginTop: "0.5rem" }}>
          The site may have been updated since this page was opened. Reload to read the current
          build.
        </p>
        <p className="muted" style={{ marginTop: "0.5rem" }}>
          {failure.message}
        </p>
        <p style={{ marginTop: "0.75rem" }}>
          <button
            type="button"
            onClick={() => {
              window.location.reload();
            }}
          >
            Reload
          </button>
        </p>
      </div>
    </section>
  );
}

function NoInSeasonBundle(): React.JSX.Element {
  return (
    <section className="section">
      <div className="notice" data-severity="info" role="note">
        <strong>No rest-of-season board has been published yet.</strong>
        <p style={{ marginTop: "0.5rem" }}>
          The rest-of-season model needs at least one completed week of the current season, and
          the week&rsquo;s upstream data has to be complete before a board is built at that
          cutoff. Until then the draft board is the current product, and it is unaffected.
        </p>
      </div>
    </section>
  );
}

/**
 * The refusal.
 *
 * A schema the site does not understand is shown as expected-versus-received rather than as a
 * blank page, because the alternative — rendering a tier board from a contract we half
 * understand — is the one failure mode that looks fine and is wrong on draft day.
 */
function CriticalError({ error }: { readonly error: CriticalArtifactError }): React.JSX.Element {
  return (
    <main className="app">
      <header className="masthead">
        <BrandLogo />
      </header>
      <div className="notice" data-severity="error" role="alert" style={{ marginTop: "1.5rem" }}>
        <strong>
          {error.incompatible ? "Incompatible data contract" : "The board could not be loaded"}
        </strong>
        <p style={{ marginTop: "0.5rem" }}>{error.message}</p>
        {error.incompatible && (
          <dl className="facts" style={{ marginTop: "0.75rem" }}>
            <div>
              <dt>Artifact</dt>
              <dd>{error.artifact}</dd>
            </div>
            <div>
              <dt>Expected major version</dt>
              <dd>{error.expected ?? "—"}</dd>
            </div>
            <div>
              <dt>Received</dt>
              <dd>{error.found ?? "—"}</dd>
            </div>
          </dl>
        )}
        <p style={{ marginTop: "0.75rem" }}>
          Nothing is rendered from a contract this build does not understand. Regenerate the
          artifacts with <code>uv run ffdraft build-current</code> and{" "}
          <code>uv run ffdraft build-arbitrage</code>, then reload.
        </p>
      </div>
    </main>
  );
}

/**
 * The bye filter's control (ADR-115), on the ROS and Start/Sit boards only. Decided from the
 * manifest and the build's metadata alone, before any slice loads, so the control's state never
 * flickers: a build that cannot answer the question disables it with the reason.
 */
function byeFilterFor(view: ResolvedViewId, store: DataStore): ByeFilterProps | undefined {
  const meta = store.rosMetadata;
  if (meta === null || (view !== "ros" && view !== "startsit")) return undefined;
  const target = meta.through_week + 1;
  const weeklyTarget = meta.weekly?.target_week ?? null;
  if (view === "startsit") {
    return weeklyTarget === null
      ? { week: null, unavailable: "this build published no weekly projections" }
      : { week: weeklyTarget, unavailable: null };
  }
  if (!("team_matchups/all" in store.manifest.files)) {
    return { week: target, unavailable: "this build published no schedule" };
  }
  if (weeklyTarget !== null && weeklyTarget !== target) {
    return { week: null, unavailable: `this build's schedule is for week ${String(weeklyTarget)}` };
  }
  return { week: target, unavailable: null };
}

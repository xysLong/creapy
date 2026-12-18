import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.collections import PolyCollection
from creapy.misc.utils import natural_sorted, seconds_from_table_time, trial_order_values


def visit_table(df, mapping):
    """One row per participant, stimulus and visit (trial): fixations, dwell_s and, with a clock, start and end (s).

    `df` is the whole fixation table of a recording (all stimuli), `mapping` its column mapping. Without a trial
    column every participant has one visit per stimulus. t_start_s / t_end_s sit on the recording clock when the
    table carries t_abs (see creapy.formats.tobii.attach_intervals). Without t_abs, a trial column that numbers each
    participant's viewings across all stimuli (EyeLink's TRIAL_INDEX; see trial_order_known) gives the order instead:
    the visits are laid end to end in trial order, each as long as its fixations span, so the pauses between them
    are not counted (clock_kind 'trials'). Otherwise the times are NaN. order is the rank of the visit in the
    participant's recording."""
    subj_col, stim_col = mapping['subj_index_col'], mapping['stim_col']
    trial_col = mapping.get('trial_col')
    t_col = mapping.get('fix_t_col')
    df_ = pd.DataFrame({'participant': df[subj_col].to_numpy(), 'stimulus': df[stim_col].astype(str).to_numpy(),
                        'trial': df[trial_col].to_numpy() if trial_col and trial_col in df.columns else 1,
                        'dur': pd.to_numeric(df[mapping['fix_dur_col']], errors='coerce').to_numpy(),
                        't_abs': pd.to_numeric(df['t_abs'], errors='coerce').to_numpy() if 't_abs' in df.columns else np.nan,
                        't': pd.to_numeric(df[t_col], errors='coerce').to_numpy(dtype=float) if t_col and t_col in df.columns else np.nan})
    to_s = 1000. if np.nanmedian(df_['dur']) > 5 else 1.
    if df_['t'].notna().any():
        unit = mapping.get('time_unit')
        df_['t'] = df_['t'] / {'s': 1., 'ms': 1e3, 'us': 1e6}[unit] if unit in ('s', 'ms', 'us') else seconds_from_table_time(df_['t'])[0]
    df_['end'] = df_['t_abs'] + df_['dur']
    df_['t_last'] = df_['t'] + df_['dur'] / to_s
    grouped = df_.groupby(['participant', 'stimulus', 'trial'], sort=False)
    df_visits = grouped.agg(n_fixations=('dur', 'size'), dwell=('dur', 'sum'), t_start=('t_abs', 'min'),
                            t_end=('end', 'max'), t_first=('t', 'min'), t_last=('t_last', 'max')).reset_index()
    df_visits['dwell_s'] = df_visits['dwell'] / to_s
    df_visits['t_start_s'] = df_visits['t_start'] / 1000.
    df_visits['t_end_s'] = df_visits['t_end'] / 1000.
    clock = 'recording' if df_visits['t_start_s'].notna().any() else None
    if clock is None and trial_col and trial_col in df.columns and trial_order_known(df, mapping):
        df_visits = df_visits.iloc[np.lexsort((pd.to_numeric(df_visits['trial']).to_numpy(), df_visits['participant'].to_numpy()))]
        span = (df_visits['t_last'] - df_visits['t_first']).fillna(0.).clip(lower=0.)
        df_visits['t_end_s'] = span.groupby(df_visits['participant']).cumsum()
        df_visits['t_start_s'] = df_visits['t_end_s'] - span
        clock = 'trials'
    df_visits = df_visits.drop(columns=['dwell', 't_start', 't_end', 't_first', 't_last'])
    df_visits['order'] = df_visits.groupby('participant')['t_start_s'].rank(method='first')
    df_visits = df_visits.sort_values(['participant', 't_start_s', 'stimulus', 'trial'], na_position='last')
    df_visits = df_visits.reset_index(drop=True)
    df_visits.attrs['clock'] = clock
    return df_visits


def trial_lengths(df, mapping):
    """One row per participant, stimulus and trial: n_fixations, length_s (first fixation start to last fixation
    end) and encounter (1 = the participant's first trial of that stimulus, by trial order).

    `df` is the whole fixation table of a recording (all stimuli), `mapping` its column mapping; without a trial
    column every participant has one trial per stimulus."""
    subj_col, stim_col, trial_col = mapping['subj_index_col'], mapping['stim_col'], mapping.get('trial_col')
    t = pd.to_numeric(df[mapping['fix_t_col']], errors='coerce')
    unit = mapping.get('time_unit')
    t = t / {'s': 1., 'ms': 1e3, 'us': 1e6}[unit] if unit in ('s', 'ms', 'us') else seconds_from_table_time(t)[0]
    dur = pd.to_numeric(df[mapping['fix_dur_col']], errors='coerce').to_numpy(dtype=float)
    to_s = 1000. if np.nanmedian(dur) > 5 else 1.
    df_ = pd.DataFrame({'participant': df[subj_col].to_numpy(), 'stimulus': df[stim_col].astype(str).to_numpy(),
                        'trial': df[trial_col].to_numpy() if trial_col and trial_col in df.columns else 1,
                        't': np.asarray(t, dtype=float), 'end': np.asarray(t, dtype=float) + dur / to_s})
    grouped = df_.groupby(['participant', 'stimulus', 'trial'], sort=False)
    df_len = grouped.agg(n_fixations=('t', 'size'), t_first=('t', 'min'), t_last=('end', 'max')).reset_index()
    df_len['length_s'] = (df_len['t_last'] - df_len['t_first']).clip(lower=0.)
    order = trial_order_values(df_len['trial'])
    df_len['encounter'] = order.groupby([df_len['participant'], df_len['stimulus']]).rank(method='first').astype(int)
    return df_len.drop(columns=['t_first', 't_last'])


def self_paced_exposure(df, mapping, ratio=1.5):
    """True when the participants chose their own viewing time: the median over stimuli of the ratio between the
    upper and the lower quartile of the trial lengths exceeds `ratio`.

    Fixed presentations (every trial as long as the display) stay well under the ratio even when a few recordings
    end early; self-paced viewing (a key press ends the trial) spreads the lengths over an order of magnitude.
    False when the table lacks the fixation time or duration column, or no stimulus has two trials."""
    if mapping.get('fix_t_col') not in df.columns or mapping.get('fix_dur_col') not in df.columns:
        return False
    df_len = trial_lengths(df, mapping)
    spread = df_len.groupby('stimulus')['length_s'].agg(
        lambda x: x.quantile(.75) / max(x.quantile(.25), 1e-9) if len(x) >= 2 else np.nan).dropna()
    return bool(len(spread) > 0 and spread.median() > ratio)


def trial_order_known(df, mapping):
    """True when the trial column counts each participant's viewings across all stimuli, so trial order = visit order.

    EyeLink reports number the trials of a session (TRIAL_INDEX 1, 2, 3 ... whatever the picture); a Pro Lab
    event export restarts its Interval with every snapshot, so there the same number names visits of different
    stimuli and the order across stimuli stays unknown."""
    trial_col = mapping.get('trial_col')
    if not trial_col or trial_col not in df.columns:
        return False
    trial = pd.to_numeric(df[trial_col], errors='coerce')
    if trial.isna().any():
        return False
    per_trial = df.groupby([df[mapping['subj_index_col']].to_numpy(), trial.to_numpy()])[mapping['stim_col']].nunique()
    return bool((per_trial == 1).all())


def has_clock(df_visits):
    """True when the visits carry start times (recording clock, or trials laid end to end; see clock_kind)."""
    return 't_start_s' in df_visits.columns and df_visits['t_start_s'].notna().any()


def clock_kind(df_visits):
    """'recording' (t_abs from the AOI-based export), 'trials' (visits laid end to end in trial order) or None."""
    if not has_clock(df_visits):
        return None
    return df_visits.attrs.get('clock') or 'recording'


def episodes(df_visits, merge_gap_s=0., min_stay_s=0.):
    """Visits in recording order, merged into episodes: one episode = one stay at a stimulus.

    Two visits of the same stimulus join one episode when no other stimulus was looked at in between and the pause
    between them is at most merge_gap_s (None: whatever the pause). Episodes shorter than min_stay_s (fixation
    time) are brief glances: they are dropped and the joining is done again without them, so a glance at a
    neighbouring wall does not turn the next look at the same stimulus into a return. episode_no counts a
    participant's episodes, episode_of_stimulus the episodes at that stimulus (2 = first return), revisit =
    episode_of_stimulus > 1. Needs a clock (see has_clock)."""
    assert has_clock(df_visits), "episodes need the recording clock (t_start_s): attach the interval times first"
    ls = []
    for subj, df_ in df_visits.dropna(subset=['t_start_s']).sort_values('t_start_s').groupby('participant', sort=False):
        df_ep = _join_stays(df_, merge_gap_s)
        if min_stay_s and (df_ep['dwell_s'] < min_stay_s).any():
            df_ep = _join_stays(df_ep[df_ep['dwell_s'] >= min_stay_s].assign(trial=1), merge_gap_s)
        df_ep['episode_no'] = np.arange(1, len(df_ep) + 1)
        df_ep['episode_of_stimulus'] = df_ep.groupby('stimulus').cumcount() + 1
        ls.append(df_ep)
    if not ls:
        return pd.DataFrame(columns=['participant', 'stimulus', 'n_visits', 'n_fixations', 'dwell_s', 't_start_s',
                                     't_end_s', 'episode_no', 'episode_of_stimulus', 'revisit'])
    df_episodes = pd.concat(ls, ignore_index=True)
    df_episodes['revisit'] = df_episodes['episode_of_stimulus'] > 1
    return df_episodes


def _join_stays(df_, merge_gap_s):
    stim = df_['stimulus'].to_numpy()
    start = df_['t_start_s'].to_numpy(dtype=float)
    end = df_['t_end_s'].to_numpy(dtype=float)
    new = np.ones(len(df_), dtype=bool)
    for i in range(1, len(df_)):
        same = stim[i] == stim[i - 1]
        new[i] = not (same and (merge_gap_s is None or start[i] - end[i - 1] <= merge_gap_s))
    n_visits = df_['n_visits'] if 'n_visits' in df_.columns else pd.Series(1, index=df_.index)
    return df_.assign(ep=np.cumsum(new), n_visits=n_visits).groupby('ep', sort=False).agg(
        participant=('participant', 'first'), stimulus=('stimulus', 'first'), n_visits=('n_visits', 'sum'),
        n_fixations=('n_fixations', 'sum'), dwell_s=('dwell_s', 'sum'),
        t_start_s=('t_start_s', 'min'), t_end_s=('t_end_s', 'max')).reset_index(drop=True)


def stimulus_totals(df_visits, roster=None, df_episodes=None):
    """Participant x stimulus: total dwell_s, fixations, visits, episodes and revisits; zero rows for a roster.

    `roster` lists every participant of the dataset: those who never looked at a stimulus get a row with zeros
    (looked = False), which keeps them in the denominators; a dict stimulus -> participants gives every stimulus its
    own roster (the visitors of its condition). Episodes and revisits are filled from df_episodes
    (see episodes()); without the recording clock they are NaN. share_of_mapped is the stimulus's share of the
    participant's fixation time over all stimuli, rank 1 the longest-looked stimulus of that participant."""
    df_tot = df_visits.groupby(['participant', 'stimulus'], sort=False).agg(
        n_visits=('trial', 'size'), n_fixations=('n_fixations', 'sum'), dwell_s=('dwell_s', 'sum'),
        first_visit_s=('t_start_s', 'min')).reset_index()
    if df_episodes is not None and len(df_episodes):
        df_ep = df_episodes.groupby(['participant', 'stimulus'], sort=False).agg(
            n_episodes=('episode_no', 'size'), n_revisits=('revisit', 'sum'),
            first_episode_s=('dwell_s', 'first')).reset_index()
        df_ep['later_episodes_s'] = df_episodes[df_episodes['revisit']].groupby(['participant', 'stimulus'])['dwell_s'] \
            .sum().reindex(pd.MultiIndex.from_frame(df_ep[['participant', 'stimulus']])).fillna(0.).to_numpy()
        df_tot = df_tot.merge(df_ep, on=['participant', 'stimulus'], how='left')
    else:
        df_tot['n_episodes'] = np.nan
        df_tot['n_revisits'] = np.nan
    df_tot['looked'] = True
    if roster is not None:
        stimuli = set(df_visits['stimulus'].unique()) | (set(roster) if isinstance(roster, dict) else set())
        full = pd.DataFrame.from_records([{'participant': subj, 'stimulus': stim} for stim in natural_sorted(stimuli)
                                          for subj in roster_of(roster, stim)], columns=['participant', 'stimulus'])
        df_tot = full.merge(df_tot, on=['participant', 'stimulus'], how='left')
        zero = df_tot['looked'].isna()
        df_tot.loc[zero, ['n_visits', 'n_fixations', 'dwell_s']] = 0
        df_tot['first_visit_s'] = pd.to_numeric(df_tot['first_visit_s'], errors='coerce')
        if df_episodes is not None and len(df_episodes):
            df_tot.loc[zero, ['n_episodes', 'n_revisits', 'later_episodes_s']] = 0
        df_tot['looked'] = df_tot['looked'].eq(True)
    for col in ['n_visits', 'n_fixations']:
        df_tot[col] = df_tot[col].astype(int)
    df_tot['share_of_mapped'] = df_tot['dwell_s'] / df_tot.groupby('participant')['dwell_s'].transform('sum').replace(0., np.nan)
    df_tot['rank'] = df_tot.groupby('participant')['dwell_s'].rank(method='min', ascending=False).where(df_tot['dwell_s'] > 0)
    return df_tot.reset_index(drop=True)


def area_visit_table(fixes, names=None, visits=None):
    """Visits of areas instead of snapshots: one row per participant, area and run of consecutive fixations inside.

    `fixes` maps stimulus -> FixationData (every snapshot of the room); `names` restricts the areas, as one list for
    all stimuli or a dict stimulus -> list (default: every area of every dataset). The table has the columns of
    visit_table() with the area as `stimulus` and the run as `trial`, so episodes(), stimulus_totals(),
    stimulus_sequence() and session_summary() work on areas too. Start and end times come from t_abs where the
    datasets carry it (see attach_intervals); else from `visits`, the visit_table() of the same recording when its
    visits are laid end to end in trial order (clock_kind 'trials': a run then starts where its visit starts plus
    the time since the visit's first fixation); else NaN. A fixation inside two overlapping areas counts for both."""
    ls = []
    offsets = None
    if visits is not None and clock_kind(visits) == 'trials':
        offsets = visits.set_index(['participant', 'stimulus', 'trial'])['t_start_s']
        stems = {os.path.splitext(str(s))[0]: str(s) for s in visits['stimulus'].unique()}   # 'A' names 'A.png'
    for stim, fix in fixes.items():
        area_names = names.get(stim) if isinstance(names, dict) else names
        area_names = list(fix.areas_of_interest) if area_names is None else area_names
        area_names = [n for n in area_names if n in fix.areas_of_interest]
        if not area_names:
            continue
        subj = fix.subj_index.to_numpy()
        segment = fix.segments()
        dur = fix.fix_dur.to_numpy(dtype=float)
        to_s = 1000. if fix.dur_unit == 'ms' else 1.
        t_abs = pd.to_numeric(fix.df['t_abs'], errors='coerce').to_numpy(dtype=float) if 't_abs' in fix.df.columns \
            else np.full(len(fix.df), np.nan)
        if np.isnan(t_abs).all() and offsets is not None and fix.trial_col:
            trial = fix.df[fix.trial_col].to_numpy()
            t_in = (fix.t - fix.t.groupby([subj, trial]).transform('min')).to_numpy(dtype=float)
            stim_key = str(stim) if str(stim) in stems.values() else stems.get(str(stim), str(stim))
            keys = pd.MultiIndex.from_arrays([subj, np.repeat(stim_key, len(subj)), trial])
            start = offsets.reindex(keys).to_numpy(dtype=float)
            t_abs = (start + t_in) * 1000.   # the trial clock in ms, like t_abs
        for name in area_names:
            inside = np.asarray(fix.aoi_mask(name), dtype=bool)
            if not inside.any():
                continue
            new_run = inside & ~(np.r_[False, inside[:-1]] & np.r_[False, segment[1:] == segment[:-1]]
                                 & np.r_[False, subj[1:] == subj[:-1]])
            run_id = np.cumsum(new_run)
            df_ = pd.DataFrame({'participant': subj[inside], 'run': run_id[inside], 'dur': dur[inside],
                                't_abs': t_abs[inside], 'end': t_abs[inside] + dur[inside]})
            df_runs = df_.groupby(['participant', 'run'], sort=False).agg(
                n_fixations=('dur', 'size'), dwell=('dur', 'sum'), t_start=('t_abs', 'min'), t_end=('end', 'max')).reset_index()
            df_runs['stimulus'] = name
            df_runs['snapshot'] = str(stim)
            ls.append(df_runs)
    if not ls:
        return pd.DataFrame(columns=['participant', 'stimulus', 'trial', 'snapshot', 'n_fixations', 'dwell_s', 't_start_s',
                                     't_end_s', 'order'])
    df_visits = pd.concat(ls, ignore_index=True)
    df_visits['trial'] = df_visits.groupby(['participant', 'stimulus']).cumcount() + 1
    to_s = 1000. if np.nanmedian(df_visits['dwell'] / df_visits['n_fixations']) > 5 else 1.
    df_visits['dwell_s'] = df_visits['dwell'] / to_s
    df_visits['t_start_s'] = df_visits['t_start'] / 1000.
    df_visits['t_end_s'] = df_visits['t_end'] / 1000.
    df_visits = df_visits.drop(columns=['run', 'dwell', 't_start', 't_end'])
    df_visits['order'] = df_visits.groupby('participant')['t_start_s'].rank(method='first')
    df_visits = df_visits.sort_values(['participant', 't_start_s', 'stimulus', 'trial'], na_position='last')
    df_visits = df_visits[['participant', 'stimulus', 'trial', 'snapshot', 'n_fixations', 'dwell_s', 't_start_s',
                           't_end_s', 'order']].reset_index(drop=True)
    df_visits.attrs['clock'] = 'trials' if offsets is not None and has_clock(df_visits) else 'recording'
    return df_visits


def aoi_totals_over_stimuli(fixes, names=None, roster=None, reference=None):
    """The AOI table of every stimulus in one: participant x stimulus x area, with shares and ranks over the whole room.

    share_of_areas relates an area's dwell to the participant's dwell over all listed areas of all stimuli,
    share_of_mapped to all their fixations on any stimulus; rank 1 is the participant's longest-looked area. With a
    `roster` (a list, or a dict stimulus -> participants) every participant gets a row per area, zeros where they
    never looked (looked = False)."""
    from creapy.stats.descriptives import add_zero_rows
    ls = []
    mapped = {}
    for stim, fix in fixes.items():
        area_names = names.get(stim) if isinstance(names, dict) else names
        area_names = list(fix.areas_of_interest) if area_names is None else area_names
        area_names = [n for n in area_names if n in fix.areas_of_interest]
        total = fix.fix_dur.groupby(fix.subj_index.to_numpy()).sum()
        for subj, value in total.items():
            mapped[subj] = mapped.get(subj, 0.) + float(value)
        if not area_names:
            continue
        df_ = fix.aoi_metrics(names=area_names, reference=reference if reference in area_names else None)
        if roster is not None:
            df_ = add_zero_rows(df_, roster_of(roster, stim), ['n_fixations', 'n_visits', 'revisits', 'dwell_time'], per='aoi')
            df_['hit'] = df_['hit'].eq(True)
        df_.insert(1, 'stimulus', str(stim))
        ls.append(df_)
    if not ls:
        return pd.DataFrame(columns=['participant', 'stimulus', 'aoi'])
    df_all = pd.concat(ls, ignore_index=True)
    by_subj = df_all.groupby('participant')['dwell_time'].transform('sum')
    df_all['share_of_areas'] = df_all['dwell_time'] / by_subj.replace(0., np.nan)
    df_all['share_of_mapped'] = df_all['dwell_time'] / df_all['participant'].map(mapped).replace(0., np.nan)
    df_all['rank'] = df_all.groupby('participant')['dwell_time'].rank(method='min', ascending=False).where(df_all['dwell_time'] > 0)
    order = {s: i for i, s in enumerate(natural_sorted(df_all['participant'].astype(object).unique()))}
    df_all['_o'] = df_all['participant'].astype(object).map(order)
    return df_all.sort_values(['_o', 'stimulus', 'aoi'], kind='stable').drop(columns='_o').reset_index(drop=True)


def roster_of(roster, stim):
    """The participants a zero row is owed for `stim`: the list itself, or the entry of a dict stimulus -> list."""
    if isinstance(roster, dict):
        return list(roster.get(str(stim), roster.get(stim, [])))
    return list(roster)


def unit_summary(df_totals, unit_col='stimulus', dwell_col='dwell_s'):
    """One row per stimulus (or area): how many participants looked, median and mean dwell, visits and revisits.

    Takes stimulus_totals() or aoi_totals_over_stimuli() output (one row per participant and unit, zero rows
    included when they were requested). dwell_* over everyone, dwell_*_looked over those who looked."""
    keys = [unit_col] if unit_col == 'stimulus' or 'stimulus' not in df_totals.columns else ['stimulus', unit_col]
    ls = []
    for unit, df_ in df_totals.groupby(keys, sort=False):
        looked = df_[df_[dwell_col] > 0]
        row = dict(zip(keys, unit if isinstance(unit, tuple) else (unit,)))
        row.update({'n_participants': int(len(df_)), 'n_looked': int(len(looked)),
                    'share_looked': float(len(looked) / len(df_)) if len(df_) else np.nan,
                    'dwell_median': float(df_[dwell_col].median()), 'dwell_mean': float(df_[dwell_col].mean()),
                    'dwell_sum': float(df_[dwell_col].sum()),
                    'dwell_median_looked': float(looked[dwell_col].median()) if len(looked) else np.nan,
                    'dwell_mean_looked': float(looked[dwell_col].mean()) if len(looked) else np.nan})
        for col in ('n_visits', 'n_episodes', 'n_revisits', 'n_fixations'):
            if col in df_.columns and df_[col].notna().any():
                row[f'{col}_mean'] = float(df_[col].mean())
        if 'n_revisits' in df_.columns and df_['n_revisits'].notna().any():
            row['share_revisited'] = float((df_['n_revisits'] > 0).mean())
        if 'rank' in df_.columns:
            row['n_rank_1'] = int((df_['rank'] == 1).sum())
        if 'time_to_first_fixation' in df_.columns:
            row['time_to_first_fixation_median'] = float(df_['time_to_first_fixation'].median())
        ls.append(row)
    df_sum = pd.DataFrame.from_records(ls)
    if len(df_sum):
        total = df_sum['dwell_sum'].sum()
        df_sum['share_of_total_dwell'] = df_sum['dwell_sum'] / total if total > 0 else np.nan
    return df_sum


def stimulus_sequence(df_episodes, sep=' > '):
    """Per participant: the stimuli in the order of their episodes, as one string, plus counts."""
    ls = []
    for subj, df_ in df_episodes.sort_values('episode_no').groupby('participant', sort=False):
        ls.append({'participant': subj, 'sequence': sep.join(df_['stimulus'].astype(str)),
                   'n_episodes': int(len(df_)), 'n_stimuli': int(df_['stimulus'].nunique()),
                   'n_revisits': int(df_['revisit'].sum())})
    df_seq = pd.DataFrame.from_records(ls, columns=['participant', 'sequence', 'n_episodes', 'n_stimuli', 'n_revisits'])
    order = {s: i for i, s in enumerate(natural_sorted(df_seq['participant'].unique()))}
    return df_seq.sort_values('participant', key=lambda s: s.map(order)).reset_index(drop=True)


def session_summary(df_visits, df_episodes=None, df_events=None, roster=None):
    """Per participant: span on the recording clock from first to last mapped fixation, mapped time, stimuli, visits, revisits.

    span_s is the time between the first and the last fixation mapped on any stimulus of this dataset, mapped_s the
    union of the visit spans inside it (so unmapped_s is the time spent looking elsewhere, including walking).
    Logged events (participant, event, t_abs_ms from load_prolab_intervals) add one column per event name with
    its time in seconds, and event_span_s from the earliest to the latest event."""
    ls = []
    df_v = df_visits.dropna(subset=['t_start_s']) if has_clock(df_visits) else df_visits.iloc[0:0]
    for subj, df_ in df_visits.groupby('participant', sort=False):
        row = {'participant': subj, 'n_stimuli': int(df_['stimulus'].nunique()), 'n_visits': int(len(df_)),
               'n_fixations': int(df_['n_fixations'].sum()), 'dwell_s': float(df_['dwell_s'].sum())}
        df_c = df_v[df_v['participant'] == subj]
        if len(df_c):
            start, end = df_c['t_start_s'].to_numpy(dtype=float), df_c['t_end_s'].to_numpy(dtype=float)
            row.update({'first_s': float(start.min()), 'last_s': float(end.max()),
                        'span_s': float(end.max() - start.min()), 'mapped_s': float(merged_span(start, end))})
            row['unmapped_s'] = row['span_s'] - row['mapped_s']
        ls.append(row)
    df_sum = pd.DataFrame.from_records(ls)
    if df_episodes is not None and len(df_episodes):
        rev = df_episodes.groupby('participant')['revisit'].sum()
        df_sum['n_revisits'] = df_sum['participant'].map(rev).fillna(0).astype(int)
    if df_events is not None and len(df_events):
        wide = df_events.pivot_table(index='participant', columns='event', values='t_abs_ms', aggfunc='min') / 1000.
        wide.columns = [f"event_{c}_s" for c in wide.columns]
        wide['event_span_s'] = (wide.max(axis=1) - wide.min(axis=1)).where(wide.notna().sum(axis=1) >= 2)
        df_sum = df_sum.merge(wide.reset_index(), on='participant', how='left')
    if roster is not None:
        missing = [s for s in roster if s not in set(df_sum['participant'])]
        if missing:
            df_zero = pd.DataFrame({'participant': missing, 'n_stimuli': 0, 'n_visits': 0, 'n_fixations': 0, 'dwell_s': 0.})
            df_sum = pd.concat([df_sum, df_zero], ignore_index=True)
    order = {s: i for i, s in enumerate(natural_sorted(df_sum['participant'].unique()))}
    return df_sum.sort_values('participant', key=lambda s: s.map(order)).reset_index(drop=True)


def merged_span(start, end):
    """Total length covered by the union of the intervals [start, end)."""
    idx = np.argsort(start)
    total, cur_s, cur_e = 0., None, None
    for s, e in zip(start[idx], end[idx]):
        if cur_e is None or s > cur_e:
            if cur_e is not None:
                total += cur_e - cur_s
            cur_s, cur_e = s, e
        else:
            cur_e = max(cur_e, e)
    if cur_e is not None:
        total += cur_e - cur_s
    return total


def revisit_table(df_episodes, roster=None):
    """Participant x stimulus: the first stay against the returns (stays after a stay at another stimulus).

    From episodes(): n_stays, n_returns (= n_stays - 1), returned, first_stay_s and returns_s (fixation time in the
    first stay and in all later stays), mean_return_s, share_in_returns, first_stay_no (which stay of the
    participant's route the first one was), return_after_s (pause between leaving the first stay and coming back
    the first time), n_between (stays at other stimuli in that pause) and n_others_between (distinct other stimuli
    in it: a circuit through the room before coming back). With a `roster` (a list, or a dict stimulus ->
    participants) the participants who never looked get zero rows (looked = False)."""
    ls = []
    df_sorted = df_episodes.sort_values(['participant', 'episode_no'])
    for subj, df_subj in df_sorted.groupby('participant', sort=False):
        route = df_subj['stimulus'].to_numpy()
        for stim, df_ in df_subj.groupby('stimulus', sort=False):
            first = df_.iloc[0]
            row = {'participant': subj, 'stimulus': stim, 'n_stays': int(len(df_)), 'n_returns': int(len(df_) - 1),
                   'returned': len(df_) > 1, 'first_stay_s': float(first['dwell_s']),
                   'returns_s': float(df_['dwell_s'].iloc[1:].sum()),
                   'mean_return_s': float(df_['dwell_s'].iloc[1:].mean()) if len(df_) > 1 else np.nan,
                   'first_stay_no': int(first['episode_no']), 'return_after_s': np.nan, 'n_between': np.nan,
                   'n_others_between': np.nan}
            if len(df_) > 1:
                second = df_.iloc[1]
                row['return_after_s'] = max(0., float(second['t_start_s'] - first['t_end_s']))
                row['n_between'] = int(second['episode_no'] - first['episode_no'] - 1)
                row['n_others_between'] = int(len(set(route[int(first['episode_no']):int(second['episode_no']) - 1])))
            ls.append(row)
    columns = ['participant', 'stimulus', 'n_stays', 'n_returns', 'returned', 'first_stay_s', 'returns_s',
               'mean_return_s', 'first_stay_no', 'return_after_s', 'n_between', 'n_others_between']
    df_rev = pd.DataFrame.from_records(ls, columns=columns)
    df_rev['looked'] = True
    if roster is not None:
        stimuli = set(df_rev['stimulus'].unique()) | (set(roster) if isinstance(roster, dict) else set())
        full = pd.DataFrame.from_records([{'participant': subj, 'stimulus': stim} for stim in natural_sorted(stimuli)
                                          for subj in roster_of(roster, stim)], columns=['participant', 'stimulus'])
        df_rev = full.merge(df_rev, on=['participant', 'stimulus'], how='left')
        zero = df_rev['looked'].isna()
        df_rev.loc[zero, ['n_stays', 'n_returns', 'first_stay_s', 'returns_s']] = 0
        df_rev.loc[zero, 'returned'] = False
        df_rev['looked'] = df_rev['looked'].eq(True)
        df_rev['returned'] = df_rev['returned'].eq(True)
    for col in ['n_stays', 'n_returns']:
        df_rev[col] = df_rev[col].astype(int)
    total = df_rev['first_stay_s'] + df_rev['returns_s']
    df_rev['share_in_returns'] = (df_rev['returns_s'] / total.replace(0., np.nan)).where(df_rev['looked'])
    order = {s: i for i, s in enumerate(natural_sorted(df_rev['participant'].astype(object).unique()))}
    df_rev['_o'] = df_rev['participant'].astype(object).map(order)
    return df_rev.sort_values(['_o', 'stimulus'], kind='stable').drop(columns='_o').reset_index(drop=True)


def revisit_summary(df_revisits):
    """One row per stimulus from revisit_table(): who looked, who came back, first stay against returns.

    share_returned is of those who looked; returns_mean over those who looked (0 for the ones who never came back),
    first_stay_*_s and share_in_returns_mean over those who looked, returns_*_s, mean_return_median_s,
    return_after_median_s, n_between_median and n_others_between_median over those who returned;
    share_of_stays_returns = all returns / all stays at the stimulus."""
    ls = []
    for stim, df_ in df_revisits.groupby('stimulus', sort=False):
        looked = df_[df_['looked']]
        back = looked[looked['returned']]
        ls.append({'stimulus': stim, 'n_participants': int(len(df_)), 'n_looked': int(len(looked)),
                   'n_returned': int(len(back)),
                   'share_returned': float(len(back) / len(looked)) if len(looked) else np.nan,
                   'returns_mean': float(looked['n_returns'].mean()) if len(looked) else np.nan,
                   'returns_max': int(looked['n_returns'].max()) if len(looked) else 0,
                   'share_of_stays_returns': float(looked['n_returns'].sum() / looked['n_stays'].sum()) if len(looked) else np.nan,
                   'first_stay_median_s': float(looked['first_stay_s'].median()) if len(looked) else np.nan,
                   'first_stay_mean_s': float(looked['first_stay_s'].mean()) if len(looked) else np.nan,
                   'returns_median_s': float(back['returns_s'].median()) if len(back) else np.nan,
                   'returns_mean_s': float(back['returns_s'].mean()) if len(back) else np.nan,
                   'mean_return_median_s': float(back['mean_return_s'].median()) if len(back) else np.nan,
                   'share_in_returns_mean': float(looked['share_in_returns'].mean()) if len(looked) else np.nan,
                   'return_after_median_s': float(back['return_after_s'].median()) if len(back) else np.nan,
                   'n_between_median': float(back['n_between'].median()) if len(back) else np.nan,
                   'n_others_between_median': float(back['n_others_between'].median()) if len(back) else np.nan})
    df_sum = pd.DataFrame.from_records(ls)
    if len(df_sum):
        order = {s: i for i, s in enumerate(natural_sorted(df_sum['stimulus'].unique()))}
        df_sum = df_sum.sort_values('stimulus', key=lambda s: s.map(order)).reset_index(drop=True)
    return df_sum


def show_revisit_bars(ax, df_revisits, statistic='mean', colors=('#5aa9ff', '#ffb347'), stimuli=None):
    """One horizontal bar per stimulus: fixation time in the first stay and in the returns, over those who looked.

    `statistic` is 'mean' or 'median' over the participants who looked at the stimulus (non-returners contribute 0 s
    of returns); the label at the bar's end says how many of them came back."""
    assert statistic in ('mean', 'median')
    looked = df_revisits[df_revisits['looked']]
    if stimuli is None:
        stimuli = natural_sorted(looked['stimulus'].unique())
    agg = looked.groupby('stimulus')[['first_stay_s', 'returns_s']].agg(statistic).reindex(stimuli).fillna(0.)
    n_looked = looked.groupby('stimulus').size().reindex(stimuli).fillna(0).astype(int)
    n_back = looked.groupby('stimulus')['returned'].sum().reindex(stimuli).fillna(0).astype(int)
    y = np.arange(len(stimuli))
    first, back = agg['first_stay_s'].to_numpy(), agg['returns_s'].to_numpy()
    ax.barh(y, first, color=colors[0], label='first stay', height=0.7)
    ax.barh(y, back, left=first, color=colors[1], label='returns', height=0.7)
    x_max = float((first + back).max()) if len(stimuli) else 1.
    for i, stim in enumerate(stimuli):
        share = f" ({100 * n_back[stim] / n_looked[stim]:.0f} %)" if n_looked[stim] else ""
        ax.text(first[i] + back[i] + 0.01 * x_max, i, f"{n_back[stim]} of {n_looked[stim]} returned{share}",
                va='center', fontsize=8)
    ax.set_yticks(y)
    ax.set_yticklabels([str(s) for s in stimuli], fontsize=7 if len(stimuli) > 30 else 9)
    ax.set_ylim(len(stimuli) - 0.4, -0.6)
    ax.set_xlim(0, x_max * 1.45 if x_max > 0 else 1.)
    ax.set_xlabel(f"Fixation time (s), {statistic} over the participants who looked")
    ax.legend(loc='lower right', fontsize=8, frameon=False)
    return agg.assign(n_looked=n_looked, n_returned=n_back)


def show_stay_matrix(ax, df_revisits, subjects=None, stimuli=None, cmap='viridis', annotate='auto'):
    """Participants (rows) x stimuli (columns): how many stays each participant had at each stimulus (0 = never looked).

    Numbers are written into the cells when the matrix is small (`annotate` 'auto': up to 40 rows and 25 columns),
    always with True, never with False."""
    if subjects is None:
        subjects = natural_sorted(df_revisits['participant'].unique())
    if stimuli is None:
        stimuli = natural_sorted(df_revisits['stimulus'].unique())
    matrix = df_revisits.pivot_table(index='participant', columns='stimulus', values='n_stays', aggfunc='sum') \
        .reindex(index=subjects, columns=stimuli).fillna(0).astype(int)
    image = ax.imshow(matrix.to_numpy(), cmap=cmap, aspect='auto', interpolation='nearest', vmin=0)
    ax.set_xticks(range(len(stimuli)))
    ax.set_xticklabels([str(s) for s in stimuli], rotation=45, ha='right', fontsize=7 if len(stimuli) > 20 else 8)
    if len(subjects) <= 40:
        ax.set_yticks(range(len(subjects)))
        ax.set_yticklabels([str(s) for s in subjects], fontsize=7 if len(subjects) > 30 else 8)
    else:
        step = 10 if len(subjects) <= 200 else 25
        ax.set_yticks(range(0, len(subjects), step))
        ax.set_yticklabels([str(subjects[i]) for i in range(0, len(subjects), step)], fontsize=7)
        ax.set_ylabel(f"participants ({len(subjects)})")
    if annotate is True or (annotate == 'auto' and len(subjects) <= 40 and len(stimuli) <= 25):
        values = matrix.to_numpy()
        threshold = values.max() / 2. if values.max() else 0.
        for i in range(len(subjects)):
            for j in range(len(stimuli)):
                ax.text(j, i, str(values[i, j]), ha='center', va='center', fontsize=7,
                        color='black' if values[i, j] > threshold else 'white')
    cbar = ax.figure.colorbar(image, ax=ax, fraction=0.03, pad=0.02)
    cbar.set_label("stays")
    return matrix


def stimulus_palette(stimuli):
    """Dict stimulus -> RGBA (tab20 cycle)."""
    palette = plt.get_cmap('tab20')
    return {stim: palette(i % 20) for i, stim in enumerate(stimuli)}


def show_visit_timeline(ax, df_visits, subjects=None, stimuli=None, colors=None, relative=True, df_events=None,
                        row_height=0.8, highlight=None):
    """Timeline: one row per participant, every visit a bar on the recording clock, coloured by stimulus.

    relative=True starts every participant at their first mapped fixation. Logged events are drawn as ticks.
    `highlight` names one stimulus whose bars are drawn opaque while the others fade."""
    assert has_clock(df_visits), "the timeline needs the recording clock (t_start_s)"
    df_ = df_visits.dropna(subset=['t_start_s']).copy()
    if subjects is None:
        subjects = natural_sorted(df_['participant'].unique())
    if stimuli is None:
        stimuli = natural_sorted(df_['stimulus'].unique())
    if colors is None:
        colors = stimulus_palette(stimuli)
    df_ = df_[df_['participant'].isin(subjects)]
    offset = df_.groupby('participant')['t_start_s'].transform('min') if relative else 0.
    if df_events is not None and len(df_events) and relative:
        first = df_.groupby('participant')['t_start_s'].min()
        df_events = df_events.assign(t_s=df_events['t_abs_ms'] / 1000. - df_events['participant'].map(first))
    elif df_events is not None and len(df_events):
        df_events = df_events.assign(t_s=df_events['t_abs_ms'] / 1000.)
    row_of = {subj: i for i, subj in enumerate(subjects)}
    rows = df_['participant'].map(row_of).to_numpy(dtype=float)
    x0 = (df_['t_start_s'] - offset).to_numpy(dtype=float)
    x1 = (df_['t_end_s'] - offset).to_numpy(dtype=float)
    y0, y1 = rows - row_height / 2, rows + row_height / 2
    verts = np.stack([np.column_stack([x0, y0]), np.column_stack([x1, y0]),
                      np.column_stack([x1, y1]), np.column_stack([x0, y1])], axis=1)
    rgba = np.array([colors.get(s, (0.5, 0.5, 0.5, 1.)) for s in df_['stimulus']], dtype=float)
    if highlight is not None:
        rgba[df_['stimulus'].to_numpy() != highlight, 3] = 0.25
    ax.add_collection(PolyCollection(verts, facecolors=rgba, edgecolors='none'))
    if df_events is not None and len(df_events):
        df_e = df_events[df_events['participant'].isin(row_of)]
        ax.scatter(df_e['t_s'], df_e['participant'].map(row_of), marker='|', s=60, color='white', zorder=3, lw=1.)
    x_max = float(np.nanmax(x1)) if len(x1) else 1.
    if df_events is not None and len(df_events) and len(df_events[df_events['participant'].isin(row_of)]):
        x_max = max(x_max, float(df_events[df_events['participant'].isin(row_of)]['t_s'].max()))
    ax.set_xlim(min(0., float(np.nanmin(x0)) if len(x0) else 0.), x_max * 1.02)
    if len(subjects) <= 40:
        ax.set_yticks(range(len(subjects)))
        ax.set_yticklabels([str(s) for s in subjects], fontsize=7 if len(subjects) > 30 else 9)
    else:
        step = 10 if len(subjects) <= 200 else 25
        ax.set_yticks(range(0, len(subjects), step))
        ax.set_yticklabels([str(subjects[i]) for i in range(0, len(subjects), step)], fontsize=7)
        ax.set_ylabel(f"participants ({len(subjects)})")
    ax.set_ylim(len(subjects) - 0.4, -0.6)
    if clock_kind(df_visits) == 'trials':
        ax.set_xlabel("Viewing time (s): visits laid end to end in trial order, pauses between them not counted")
    else:
        ax.set_xlabel("Time since the first mapped fixation (s)" if relative else "Recording time (s)")
    handles = [Patch(color=colors[s], label=s) for s in stimuli]
    if df_events is not None and len(df_events):
        handles.append(plt.Line2D([], [], marker='|', color='white', ls='none', label='logged event'))
    ax.legend(handles=handles, loc='upper left', bbox_to_anchor=(1.01, 1.), fontsize=7, frameon=False)
    return df_


if __name__ == '__main__':
    pass

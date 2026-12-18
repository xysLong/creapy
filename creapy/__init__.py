from creapy.formats import read_table, detect_format, guess_mapping, FIXATION_FIELDS, SACCADE_FIELDS
from creapy.formats import load_prolab_export, load_prolab_data_export, load_prolab_event_export
from creapy.formats import load_prolab_data_export_chunked, load_prolab_aoi_metrics_export, aoi_metrics_summary
from creapy.formats import load_prolab_intervals, attach_intervals, aoi_names_by_stimulus, AOI_HIT_COLUMN, AOI_TAG_COLUMN
from creapy.gaze.base import StimulusGaze
from creapy.gaze.fixation import FixationData
from creapy.gaze.saccade import SaccadeData
from creapy.gaze.convert import fixations_to_saccades, saccades_to_fixations
from creapy.aoi.aoi import AOI, LabelAOI
from creapy.aoi.sequence import (aoi_sequence, transition_matrix, show_scarf_plot, show_transition_matrix,
                                 first_fixation_order, aoi_run_sequences, transition_counts)
from creapy.stats import coefficient_k, fixation_k, participant_table, group_comparison, show_group_boxplot, add_zero_rows
from creapy.stats import visit_table, episodes, stimulus_totals, stimulus_sequence, session_summary, show_visit_timeline
from creapy.stats import area_visit_table, aoi_totals_over_stimuli, unit_summary, participants_over_stimuli
from creapy.stats import revisit_table, revisit_summary, show_revisit_bars, show_stay_matrix, clock_kind, trial_order_known
from creapy.stats import trial_lengths, self_paced_exposure
from creapy.stats import value_series, show_measure_curve, split_by_group, still_viewing_until
from creapy.stats import participant_rqa, cross_recurrence_table, show_recurrence_plot
from creapy.stats import participant_periodogram, dominant_period, show_periodogram, morlet_scalogram, show_scalogram
from creapy.similarity.heatmatch_result import PairwiseSimilarityResult, HeatMatchSimilarityResult
from creapy.misc.utils import natural_sorted, find_images, grouping_from_stimulus_names, grouping_from_participant_names
import os

__version__ = "0.2.4"


def load_fixations(path, mapping=None, **mapping_kwargs):
    """Fixation table (CSV/TSV/Excel with one row per fixation, or a Tobii Pro Lab Data export) -> (df, mapping)."""
    df = read_table(path)
    if detect_format(df.columns) in ('tobii_data_export', 'tobii_event_export'):
        df, guessed = load_prolab_export(df)
    else:
        guessed = guess_mapping(df, FIXATION_FIELDS)
    guessed.update(mapping or {})
    guessed.update(mapping_kwargs)
    return df, guessed


def load_saccades(path, mapping=None, **mapping_kwargs):
    """Saccade table (one row per saccade) -> (df, mapping) with the sac_* keys of SACCADE_FIELDS."""
    df = read_table(path)
    guessed = guess_mapping(df, SACCADE_FIELDS)
    guessed.update(mapping or {})
    guessed.update(mapping_kwargs)
    return df, guessed


MOBILE_MAX_GAP = 0.15


def datasets_by_stimulus(df, mapping, stimulus_paths=None, is_fixation=True):
    """Split a table into per-stimulus (FixationData, SaccadeData) pairs: {stimulus -> (fix, sac)}."""
    if isinstance(stimulus_paths, (str, os.PathLike)):
        found = find_images(str(stimulus_paths))
        stimulus_paths = {}
        for stim in df[mapping['stim_col']].unique():
            key = str(stim).lower()
            stimulus_paths[stim] = found.get(key, found.get(os.path.splitext(key)[0], str(stim)))
    datasets = {}
    for stim, df_stim in df.groupby(mapping['stim_col']):
        path = stimulus_paths[stim] if stimulus_paths is not None else str(stim)
        datasets[stim] = build_pair(df_stim, path, mapping, is_fixation)
    return datasets


def build_pair(df_stim, path, mapping, is_fixation=True, max_gap=None):
    """(FixationData, SaccadeData) of one stimulus; max_gap (s) breaks saccades and scanpaths at longer pauses."""
    if is_fixation:
        fix = FixationData(df_stim, path, max_gap=max_gap, **mapping)
        if max_gap is None:
            df_sac, sac_mapping = fixations_to_saccades(fix.df, fix.mapping)
        else:
            df_sac, sac_mapping = fixations_to_saccades(fix.df.assign(_segment=fix.segments()),
                                                        dict(fix.mapping, trial_col='_segment'))
        sac = SaccadeData(df_sac, path, img=fix.img, scale=1., time_unit=fix.time_unit, **sac_mapping)
    else:
        sac = SaccadeData(df_stim, path, **mapping)
        df_fix, fix_mapping = saccades_to_fixations(sac.df, sac.mapping)
        fix = FixationData(df_fix, path, img=sac.img, scale=1., time_unit=sac.time_unit, **fix_mapping)
    return fix, sac

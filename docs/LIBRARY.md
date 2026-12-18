# The creapy library

creapy has two faces, as announced at DHd 2026: **`creapy.io`**, the desktop app for art historians and other
researchers who do not program (maximal ease of use), and **`creapy`**, the Python library underneath it (maximal
analytical depth and flexibility). Everything the app shows is a library call. The app adds only what a window
needs: file dialogs, sliders, the worker thread, project files, the session log.

This document is for the second audience: people who know some Python and want more than the app offers, say their
own figure layouts, statistics beyond the built-in tests, batch processing of many datasets, or a notebook that
documents an analysis. `tutorial.ipynb` in the repository walks through the same material on the example dataset;
`demo_similarity.ipynb` covers the similarity workflow in depth.

## Install

```bash
pip install creapy
pip install "creapy[gui]"   # adds PySide6 for the desktop app
```

The library needs no Qt: numpy, pandas, scipy, matplotlib, shapely, scikit-learn, Pillow, openpyxl and
[heatmatch](https://pypi.org/project/heatmatch/) (PyPI). Python 3.10 or newer.

## Design rules (what "flexible" means here)

- **Every plot takes a matplotlib `ax`** (or creates one when `ax=None`) and returns what it drew or computed:
  the heatmap array, the matrix, the curves. Compose your own figures with `plt.subplots`.
- **Every table is a pandas DataFrame** with plain column names: `participant_table`, `aoi_metrics`,
  `participant_rqa`, `participant_periodogram`, `score_overview`, `group_comparison` ... Feed them to seaborn,
  statsmodels, pingouin, R via `to_csv`.
- **Datasets are per stimulus**: a `FixationData` and a `SaccadeData` (one derived from the other). `.subset(
  subjects=..., t_range=...)` returns a new dataset for a participant selection or time window in seconds; the GUI's
  Show bar is nothing else.
- **Groups are a dict** `participant -> group name`. Pass it to `matshow`, `show_boxplot`, `permutation_test`,
  `group_comparison`, `show_group_boxplot`, `split_by_group`.
- **Coordinates are image pixels, y down**; times in seconds relative to the trial start; durations in the unit of
  the table (`fix.dur_unit`). Participants are weighted equally in every aggregate (`weights_simple`).
- **Slow computations are cached on the dataset** (heatmaps per bandwidth, orientation fields per sigma,
  similarity results per parameter set) and accept `progress` / `verbose` where they take long.

## Quickstart

```python
import creapy, matplotlib.pyplot as plt

df, mapping = creapy.load_fixations("fixation_report.csv")      # EyeLink report, Tobii export or any table
datasets = creapy.datasets_by_stimulus(df, mapping)             # {stimulus -> (FixationData, SaccadeData)}
fix, sac = datasets["painting.png"]
grouping = {p: ("expert" if p.startswith("E") else "novice") for p in fix.subjects}

fig, (ax0, ax1) = plt.subplots(1, 2, figsize=(12, 5))
fix.make_heatmap(ax0, bw_method=0.1, cmap="inferno")
fix.subset(t_range=(0, 3)).visualize_scanpath(ax1, subjects=fix.subjects[:3])

df_stats = creapy.participant_table(fix, sac)                   # one row per participant, incl. coefficient K
print(creapy.group_comparison(df_stats, grouping))
creapy.show_group_boxplot(df_stats, "coefficient_K", grouping)
creapy.show_measure_curve(fix, sac, "fixation_duration", sigma=2)   # the Time Series view
mm = fix.compute_scanpath_similarity("multimatch")
print(mm.score_overview(grouping)); mm.permutation_test(grouping)
```

## What the app shows, as library calls

| View in creapy.io | Library |
|---|---|
| Fixation Heatmap | `fix.make_heatmap(ax, bw_method, cmap, ...)`; shared scale: `fix.heatmap_max(...)` → `vmax` |
| Fixation Scanpath | `fix.visualize_scanpath(ax, subjects=...)` |
| Saccade Scanpath | `sac.visualize_scanpaths(ax, ...)` |
| Saccade Heatmap | `sac.make_heatmap(ax, sigma, orientation, ...)` (HeatMatch) |
| Saccade Directions | `sac.make_rose_plot(ax=polar_ax, ...)`, `sac.get_circular_weighted_stats()` |
| Areas of Interest | `creapy.AOI.rectangle/polygon`, `fix.set_top_down_aoi`, `fix.set_bottom_up_aoi`, `fix.aoi_metrics()`, `creapy.show_scarf_plot`, `creapy.transition_matrix`, `creapy.first_fixation_order` |
| Time Series | `creapy.show_measure_curve(fix, sac, measure)`, `creapy.split_by_group`, `fix.make_aoi_percentage_curve`; periodogram `creapy.participant_periodogram` + `show_periodogram` + `dominant_period`; scalogram `resample_regular` + `morlet_scalogram` + `show_scalogram` |
| Saccade Similarity | `sac.compute_heatmatch_similarity(sigma)` → `.matshow / .show_boxplot / .permutation_test / .show_multidimensional_scaling`; over time: `sac.compute_heatmatch_similarity_profile(...)` → `.show_profile` |
| Scanpath Comparison | `fix.compute_scanpath_similarity("multimatch" / "scanmatch" / "cross_recurrence")` → same methods + `.score_overview / .show_score_overview` |
| Recurrence | `creapy.show_recurrence_plot`, `creapy.participant_rqa`, `creapy.cross_recurrence_table`, `creapy.show_group_boxplot` |
| Statistics | `creapy.participant_table`, `creapy.group_comparison`, `fix.aoi_metrics()`, `creapy.show_group_boxplot` |
| Visits | `creapy.stats.visits.visit_table`, `episodes`, `stimulus_totals`, `session_summary`, `stimulus_sequence`, `show_visit_timeline`; areas: `area_visit_table` |
| Revisits | `creapy.revisit_table(episodes)`, `revisit_summary`, `show_revisit_bars`, `show_stay_matrix` |
| Show bar (participant / group / time window) | `fix.subset(subjects=..., t_range=...)`, same for `sac` |
| Compare Side by Side / Export for All Stimuli | a `for` loop over `datasets.items()` and `plt.subplots(...)` |
| Import dialog | `creapy.load_fixations(path, mapping)`, `creapy.load_saccades`, `creapy.guess_mapping`, the Tobii loaders |

## API reference

Generated from the docstrings by `docs/make_library_reference.py`; `help(obj)` in Python shows the same text.


### `creapy`

top level: loading tables, building datasets, re-exports of everything below

- `load_fixations(path, mapping=None, **mapping_kwargs)`: Fixation table (CSV/TSV/Excel with one row per fixation, or a Tobii Pro Lab Data export) -> (df, mapping).
- `load_saccades(path, mapping=None, **mapping_kwargs)`: Saccade table (one row per saccade) -> (df, mapping) with the sac_* keys of SACCADE_FIELDS.
- `datasets_by_stimulus(df, mapping, stimulus_paths=None, is_fixation=True)`: Split a table into per-stimulus (FixationData, SaccadeData) pairs: {stimulus -> (fix, sac)}.
- `build_pair(df_stim, path, mapping, is_fixation=True, max_gap=None)`: (FixationData, SaccadeData) of one stimulus; max_gap (s) breaks saccades and scanpaths at longer pauses.

### `creapy.gaze.base`

StimulusGaze: what FixationData and SaccadeData share (subsets, AOIs, smoothing)


#### class `StimulusGaze`

Shared base of FixationData and SaccadeData: one stimulus image plus the gaze events of all participants.


- `StimulusGaze(df_stim, path_to_stim, subj_index_col, t_col, v_col, t_min=0, t_max=None, interpolation_grid=(100, 100), interpolation_step=0.01, sigma=5, trial_col=None, img=None, scale=1.0, time_unit=None)`: Initialize self. See help(type(self)) for accurate signature.
- `.n_subjects()`: Number of distinct participants in the table.
- `.subset_rows(subjects=None, t_range=None, rows=None)`: Boolean row mask over self.df for a participant selection, a time window and/or a given row mask.
- `.first_encounter_rows()`: Boolean row mask over self.df: each participant's first trial of this stimulus (every row without a trial column).
- `.first_encounters()`: The dataset reduced to each participant's first trial of this stimulus (see first_encounter_rows); the same object when nobody has a second trial. Cached, and sharing this dataset's areas of interest.
- `.event_duration_s()`: Duration of every event in seconds, aligned with self.df (zero for events without a duration).
- `.viewing_ends()`: Viewing time (s) at which each participant's last event ended, as a Series per participant.
- `.plot_setup(ax, include_stimulus=True, bw=False, stimulus_alpha=1.0)`: Draw the stimulus into ax as the background of a gaze plot: image pixel coordinates, y pointing down.
- `.make_v_curve_by_time(ax0, ax1, interpolation_step=0.01, sigma=5, n_std=0.05, t_valid=None, color=None, label=None)`: Plot the value (fixation duration or saccade amplitude) over viewing time into ax1.
- `.set_top_down_aoi(name, geom)`: Register a hand-drawn area of interest under `name`: geom is a shapely polygon in image array pixels.
- `.remove_aoi(name)`: Drop the AOI called `name`; unknown names are ignored.
- `.show_all_aoi(ax=None)`: Draw every registered AOI over the stimulus, one tab10 colour each.
- `.gaussian_smooth_irregular(t_new, t_old, v_old, weights_subj, sigma, chunk_size=512)` *(static)*: Gaussian-kernel smoothing of irregularly sampled values v_old at times t_old onto the grid t_new.


### `creapy.gaze.fixation`

FixationData: heatmaps, scanpaths, AOIs, descriptives, scanpath similarity


#### class `FixationData`

Fixations of all participants on one stimulus image.


- `FixationData(df_stim, path_to_stim, fix_x_col, fix_y_col, fix_t_col, fix_dur_col, subj_index_col, interpolation_grid=(100, 100), bw_method=0.1, num_levels=20, t_min=0, t_max=None, interpolation_step=0.01, sigma=5, trial_col=None, pupil_col=None, img=None, scale=1.0, normalized_xy=False, time_unit=None, max_gap=None, image_scale=None, **kwargs)`: Initialize self. See help(type(self)) for accurate signature.
- `.event_duration_s()`: Duration of every fixation in seconds, aligned with self.df.
- `.subset(subjects=None, t_range=None, rows=None)`: A new FixationData with only the selected participants, time window and/or rows (a boolean mask).
- `.segments(max_gap='dataset')`: Id of the unbroken stretch of viewing each fixation belongs to (aligned with self.df). A new stretch starts with every participant and trial and, when max_gap (s) is set, wherever the time between the end of one fixation and the start of the next exceeds it: in mobile eye tracking mapped onto snapshots, that is where the gaze left the snapshot. 'dataset' uses self.max_gap.
- `.viewing_clock()`: Seconds since each participant's first fixation, with the trials laid end to end. Each trial (in mobile eye tracking: each visit of the snapshot) starts where the previous one ended, so repeated visits never overlap in time. With one trial per participant this is simply t - first t.
- `.heatmap_kernel_sd(bw_method=0.1)`: SD (image px) of the heatmap's round kernel: bw_method times the geometric mean of the fixations' SDs.
- `.heatmap_max(bw_method=0.1)`: Peak density of this dataset's heatmap for the given bw_method.
- `.prepare_heatmap(bw_method=0.1, num_levels=20, vmax=None)`: Run the expensive part of make_heatmap (KDE and contouring) into the cache without touching matplotlib.
- `.make_heatmap(ax, bw_method=0.1, num_levels=20, from_level=1, cmap='coolwarm', alpha=0.75, scatter_color=(1, 1, 1), scatter_size=1, scatter_alpha=0.5, stimulus_alpha=1.0, grayscale=False, vmax=None)`: Duration-weighted fixation heatmap over the stimulus in ax: a Gaussian KDE.
- `.visualize_scanpath(ax, subjects=None, numbered=True, color=None, alpha=0.8, size=1.0, line_width=1.5, stimulus_alpha=1.0, grayscale=False, max_numbers=150)`: The textbook scanpath in ax: fixation circles sized by duration, connected in viewing order.
- `.label_sets(column)`: Per fixation, the set of labels in `column` (comma-separated cells split), cached.
- `.label_aoi_names(column)`: Every label that occurs in `column` of this stimulus's table, in natural order.
- `.aoi_mask(name)`: True for each fixation inside the AOI called `name`: by shape for drawn areas, by label for LabelAOIs.
- `.aoi_area_share(name)`: Area of the AOI as a share of the stimulus image (label areas: from the export's size, else NaN).
- `.set_label_aois(column, names=None, sizes=None, strip_suffix=True, stimulus=None)`: Register one LabelAOI per label found in `column` (e.g. the Pro Lab AOI hits); returns the names added. A condition suffix shared by every label on this stimulus (_c1, _c2 ...) is dropped from the names when strip_suffix is set; `sizes` maps original labels to their area in pixels of the original medium, either flat or per stimulus as load_prolab_intervals gives it (then `stimulus`, else the table's stimulus, picks).
- `.set_bottom_up_aoi(bw_method=0.1, num_levels=20, from_level=1)`: Data-driven AOI: the hot spots of the heatmap above a contour level.
- `.make_aoi_percentage_curve(ax0, ax1, interpolation_step=0.01, sigma=5, n_std=0.05, color=None, names=None, t_valid=None)`: Plot into ax1 how the share of fixation time inside each AOI evolves over viewing time (dashed after t_valid, when given).
- `.aoi_metrics(names=None, reference=None)`: The classic AOI table, one row per participant x AOI (all AOIs, or the given `names`). dwell_share is the share of the participant's fixation time on this stimulus; with `reference` (the name of an area, say the painting) dwell_share_of_reference relates it to the time inside that area instead. dwell_per_area divides dwell_share by the area's share of the image (attention per area); hit says whether the area was fixated at all; n_visits counts runs of consecutive fixations inside.
- `.participant_stats()`: One row per participant with the usual descriptives.
- `.compute_scanpath_similarity(method='multimatch', verbose=True, progress=None, **kwargs)`: Pairwise scanpath similarity between all participants: 'multimatch', 'scanmatch' or 'cross_recurrence'.
- `.compute_grid_based_fixation_similarity(grid_sizes=(7,), include_self=False)`: Pairwise fixation similarity on an n x n grid over the image.

- `sizes_of_stimulus(sizes, stimulus=None)`: label -> area for one stimulus, from a flat dict or from the per-stimulus dict of load_prolab_intervals.
- `make_label_aois(labels, column, sizes=None, strip_suffix=True, stimulus=None)`: Dict name -> LabelAOI for the given labels of `column`; a condition suffix (_c1, _c2 ...) shared by all is dropped.
- `labels_in_column(values)`: Every distinct label in a column of comma-separated cells, in natural order.

### `creapy.gaze.saccade`

SaccadeData: saccade scanpaths, HeatMatch heatmaps and similarity, rose diagrams


#### class `SaccadeData`

Saccades of all participants on one stimulus image, each a line from (x0, y0) to (x1, y1).


- `SaccadeData(df_stim, path_to_stim, sac_x0_col, sac_y0_col, sac_x1_col, sac_y1_col, sac_t_col, sac_amp_col, subj_index_col, t_min=0, t_max=None, interpolation_grid=(200, 200), interpolation_step=0.01, sigma=5, trial_col=None, img=None, scale=1.0, normalized_xy=False, time_unit=None, **kwargs)`: Initialize self. See help(type(self)) for accurate signature.
- `.subset(subjects=None, t_range=None, rows=None)`: A new SaccadeData with only the selected participants, time window and/or rows (a boolean mask).
- `.participant_stats()`: One row per participant.
- `.visualize_scanpaths(ax, color=(1, 1, 0), alpha=1.0, width=1, ooi=None, stimulus_alpha=1.0, grayscale=False)`: Draw every saccade as an arrow over the stimulus in ax (one quiver call).
- `.make_heatmap(ax, alpha, sigma, cmap='coolwarm', ooi=90, quantile=0.8, degree=2, stimulus_alpha=1, grayscale=False)`: HeatMatch orientation heatmap (Long et al. 2026) over the stimulus in ax.
- `.get_circular_weighted_stats(sigma)`: The orientation field behind the saccade heatmap, computed by heatmatch with kernel width sigma.
- `.make_rose_plot(bins=36, title=None, ax=None, rays=True, num=False, hull=True, hull_args=None, cmap='GnBu', center_symmetric=False, subjects=None)`: Rose diagram of saccade directions in `bins` bins over 360 degrees, every participant weighted equally.
- `.compute_heatmatch_similarity(sigma=50, density_coherence_tradeoff=0.5, verbose=True, progress=None)`: Pairwise HeatMatch similarity (Long et al. 2026) between all participants, self-pairs included.
- `.compute_heatmatch_similarity_profile(window=None, step=None, sigma=50, density_coherence_tradeoff=0.5, min_saccades=3, verbose=True, progress=None)`: Sliding-window HeatMatch similarity: pairwise s_loc/s_dir per time window.
- `.prepare_heatmap(sigma)`: Compute the orientation field for `sigma` (pixels) into the cache without drawing.

- `report_progress(progress, done, total, text)`: Forward (done, total, text) to a progress callback; a callback that returns False asks for an abort.

### `creapy.gaze.convert`

fixation table <-> saccade table

- `viewing_keys(column_mapping)`: The columns that identify one continuous viewing: [subj_index_col], plus trial_col when the mapping has one.
- `fixations_to_saccades(df_fixation, column_mapping)`: Derive the saccades between consecutive fixations of ONE stimulus.
- `saccades_to_fixations(df_saccade, column_mapping)`: Reconstruct the fixations between consecutive saccades of ONE stimulus.

### `creapy.aoi.aoi`

AOI geometry (rectangles, polygons, JSON records)


#### class `AOI`

One area of interest: a named shapely geometry in image pixels (x right, y down).


- `AOI(name='Unnamed', geom=None, paths=None)`: Initialize self. See help(type(self)) for accurate signature.
- `.area()`: Area of the AOI in square pixels.
- `.contains(points)`: True for each point inside or on the boundary of the AOI.
- `.rectangle(name, x0, y0, x1, y1)` *(static)*: Rectangular AOI from two opposite corners (x0, y0), (x1, y1) in pixels.
- `.polygon(name, vertices)` *(static)*: Polygon AOI from a list of (x, y) vertices in pixels, at least three.
- `.to_record()`: Dict {'name', 'wkt'} describing the AOI as text (WKT), for saving AOI sets to JSON; see from_record.
- `.from_record(record)` *(static)*: Rebuild an AOI (or a LabelAOI, see there) from a to_record() dict.
- `.show(ax, color='yellow', alpha=0.4, label=True)`: Draw the AOI on a matplotlib axes as a translucent patch.


#### class `LabelAOI`

An area given by a label the eye tracker attached to each fixation (a Tobii Pro Lab AOI hit), not by a shape. `column` is the column of the fixation table holding the label; a fixation inside several overlapping areas carries them comma-separated. `values` are the labels that count as this area (default: the name itself); `size` is the area in pixels of the original medium when the export states it.


- `LabelAOI(name, column, values=None, size=None)`: Initialize self. See help(type(self)) for accurate signature.
- `.area()`: Area in pixels of the original medium if the export stated it, else NaN.
- `.contains_labels(labels)`: True for each fixation whose (comma-separated) labels include one of this area's values.
- `.to_record()`: Dict {'name', 'column', 'values', 'size'} for JSON; see AOI.from_record.
- `.from_record(record)` *(static)*: Rebuild a LabelAOI from a to_record() dict.
- `.show(ax, color='yellow', alpha=0.4, label=True)`: Nothing to draw: a label area has no shape of its own (FixationData draws the fixations it contains).

- `clean_label(label)`: A label as text: numbers that a table reader turned into floats (1101.0) come back as '1101'.
- `split_labels(label)`: The set of labels in one comma-separated cell of the fixation table ('' and NaN give an empty set).

### `creapy.aoi.sequence`

AOI sequences: scarf plot, transition matrix, first-fixation order

- `aoi_sequence(fix, names=None, include_outside=True)`: Which AOI each fixation fell into, in viewing order.
- `collapse_runs(df_seq)`: Merge consecutive fixations in the same AOI into one visit (never across a break, see FixationData.segments).
- `transition_matrix(fix, names=None, include_outside=False, normalize='row', per_participant_weight=True)`: AOI -> AOI transitions between consecutive visits, self-transitions excluded.
- `show_transition_matrix(ax, matrix, cmap='Blues', fmt='{:.0%}', text_color_switch=0.6)`: Draw a transition_matrix() as a heat-table on ax (rows = from, columns = to).
- `aoi_palette(names, include_outside=True)`: Dict AOI name -> RGBA colour (tab10 cycle), plus a grey for 'outside' unless include_outside=False.
- `show_scarf_plot(ax, fix, names=None, subjects=None, colors=None, relative_time=True, outside_alpha=0.35, row_height=0.8)`: Scarf plot: one row per participant, viewing time on x.
- `aoi_run_sequences(fix, names=None, min_run_s=0.0, bridge_gap_s=0.0)`: Per participant and trial: the order of the areas looked at, as runs ("A > L > A"), with switches and dwell. Runs are consecutive fixations in one area. Looks outside every area shorter than bridge_gap_s do not break a run (so a glance off the label and back counts as one run of reading); runs shorter than min_run_s (dwell) are dropped as glances. Dwell is in the unit of the table; n_switches counts changes between different areas.
- `filtered_runs(fix, names, min_run_s=0.0, bridge_gap_s=0.0, include_outside=False)`: collapse_runs() of the whole dataset with the glance and bridging rules applied, adjacent same-area runs merged. Returns (runs, pairs): pairs lists every (participant, trial) of the dataset, including those left without a run.
- `transition_counts(fix, names=None, include_outside=False, min_run_s=0.0, bridge_gap_s=0.0)`: Per participant and trial: how often the gaze went from each area to each other area (one column per pair). Counts the changes between consecutive runs (see aoi_run_sequences for min_run_s and bridge_gap_s), so 'label>painting' is the number of times a look at the painting followed a run on the label. Returns in viewing order, directional: 'A>B' and 'B>A' are different columns. include_outside adds the looks outside every area as a station of their own.
- `merge_adjacent_runs(df_runs)`: Merge consecutive rows of a collapse_runs() table that fall in the same area (after dropping rows between).
- `first_fixation_order(fix, names=None)`: In which order each participant first visited the AOIs.

### `creapy.stats.descriptives`

per-participant table, coefficient K, group comparison, group boxplot

- `coefficient_k(fix_dur, next_sac_amp, subj)`: Ambient-focal coefficient K (Krejtz et al. 2016) per fixation.
- `next_saccade_amplitude(dataset_fix)`: Amplitude in image pixels of the saccade that follows each fixation.
- `fixation_k(dataset_fix)`: Per-fixation coefficient K (see coefficient_k) aligned with dataset_fix.df, from the fixation table alone.
- `participant_table(dataset_fix, dataset_sac=None, mobile=False, visits=False)`: One row per participant with the fixation descriptives (n_fixations, mean/median duration, spread ...). visits=True adds n_visits (the participant's trials of this stimulus) and mean_visit_s, for recordings where the participants chose how long and how often they looked. mobile=True is for mobile eye tracking mapped onto snapshots: the trials are the visits of the snapshot, so the table gets those two columns too, and leaves out what depends on the viewer's distance from the wall (saccade amplitudes and scanpath length in snapshot pixels, coefficient K).
- `participants_over_stimuli(datasets, mobile=False, roster=None, visits=False)`: participant_table() of every stimulus in one table: participant x stimulus, with the share of each participant's viewing time per stimulus and rank 1 for their longest-viewed stimulus. `datasets` maps stimulus -> (FixationData, SaccadeData) (see creapy.datasets_by_stimulus); with a `roster` (a list, or a dict stimulus -> participants) those without a fixation on a stimulus get a zero row (looked = False); `mobile` and `visits` as in participant_table.
- `add_zero_rows(df_table, roster, zero_columns, per=None)`: Append a row per participant of `roster` missing from df_table, with 0 in zero_columns and NaN elsewhere. The column `looked` (True / False) says whether the participant appears in the data; `per` names a column such as 'aoi' whose values are repeated for every missing participant (one zero row per area).
- `group_comparison(df_stats, grouping=None, columns=None, group_col='group', pairwise=False)`: Per measure: n, mean, SD and median per group, plus the fitting test with an effect size. `grouping` maps participant -> group; without it the table's `group_col` is used (so a table with one row per participant and area can be compared area against area). Two groups: Welch t and Mann-Whitney U with Cohen's d, the rank-biserial r and a 95 % CI of the mean difference; when both groups hold exactly the same participants (two areas, two time windows) the paired t-test and Wilcoxon are used instead, with Cohen's dz. Three or more groups: one-way ANOVA and Kruskal-Wallis; pairwise=True adds one row per pair of groups.
- `safe_test(test, *samples, **kwargs)`: (statistic, p) of a scipy test, or (NaN, NaN) where the data leave it undefined (constant values, no pairs).
- `two_sample_test(df_a, df_b, col, paired=None)`: Welch t + Mann-Whitney (independent groups) or paired t + Wilcoxon (same participants), with effect sizes. paired=None decides from the rows given; True pairs the participants present in both tables (complete cases).
- `show_group_boxplot(df_values, measure, grouping=None, ax=None, group_col='group', jitter=0.12, seed=0, box_color='#c7d3e6', median_color='#1f5fbf', point_color='#333333')`: Boxplot of one measure by group with every participant as a jittered point.

### `creapy.stats.visits`

visits of snapshots, pictures or areas: tables, episodes, totals, session summary, timeline, returns

- `visit_table(df, mapping)`: One row per participant, stimulus and visit (trial): fixations, dwell_s and, with a clock, start and end (s). `df` is the whole fixation table of a recording (all stimuli), `mapping` its column mapping. Without a trial column every participant has one visit per stimulus. t_start_s / t_end_s sit on the recording clock when the table carries t_abs (see creapy.formats.tobii.attach_intervals). Without t_abs, a trial column that numbers each participant's viewings across all stimuli (EyeLink's TRIAL_INDEX; see trial_order_known) gives the order instead: the visits are laid end to end in trial order, each as long as its fixations span, so the pauses between them are not counted (clock_kind 'trials'). Otherwise the times are NaN. order is the rank of the visit in the participant's recording.
- `trial_lengths(df, mapping)`: One row per participant, stimulus and trial: n_fixations, length_s (first fixation start to last fixation end) and encounter (1 = the participant's first trial of that stimulus, by trial order). `df` is the whole fixation table of a recording (all stimuli), `mapping` its column mapping; without a trial column every participant has one trial per stimulus.
- `self_paced_exposure(df, mapping, ratio=1.5)`: True when the participants chose their own viewing time: the median over stimuli of the ratio between the upper and the lower quartile of the trial lengths exceeds `ratio`. Fixed presentations (every trial as long as the display) stay well under the ratio even when a few recordings end early; self-paced viewing (a key press ends the trial) spreads the lengths over an order of magnitude. False when the table lacks the fixation time or duration column, or no stimulus has two trials.
- `trial_order_known(df, mapping)`: True when the trial column counts each participant's viewings across all stimuli, so trial order = visit order. EyeLink reports number the trials of a session (TRIAL_INDEX 1, 2, 3 ... whatever the picture); a Pro Lab event export restarts its Interval with every snapshot, so there the same number names visits of different stimuli and the order across stimuli stays unknown.
- `has_clock(df_visits)`: True when the visits carry start times (recording clock, or trials laid end to end; see clock_kind).
- `clock_kind(df_visits)`: 'recording' (t_abs from the AOI-based export), 'trials' (visits laid end to end in trial order) or None.
- `episodes(df_visits, merge_gap_s=0.0, min_stay_s=0.0)`: Visits in recording order, merged into episodes: one episode = one stay at a stimulus. Two visits of the same stimulus join one episode when no other stimulus was looked at in between and the pause between them is at most merge_gap_s (None: whatever the pause). Episodes shorter than min_stay_s (fixation time) are brief glances: they are dropped and the joining is done again without them, so a glance at a neighbouring wall does not turn the next look at the same stimulus into a return. episode_no counts a participant's episodes, episode_of_stimulus the episodes at that stimulus (2 = first return), revisit = episode_of_stimulus > 1. Needs a clock (see has_clock).
- `stimulus_totals(df_visits, roster=None, df_episodes=None)`: Participant x stimulus: total dwell_s, fixations, visits, episodes and revisits; zero rows for a roster. `roster` lists every participant of the dataset: those who never looked at a stimulus get a row with zeros (looked = False), which keeps them in the denominators; a dict stimulus -> participants gives every stimulus its own roster (the visitors of its condition). Episodes and revisits are filled from df_episodes (see episodes()); without the recording clock they are NaN. share_of_mapped is the stimulus's share of the participant's fixation time over all stimuli, rank 1 the longest-looked stimulus of that participant.
- `area_visit_table(fixes, names=None, visits=None)`: Visits of areas instead of snapshots: one row per participant, area and run of consecutive fixations inside. `fixes` maps stimulus -> FixationData (every snapshot of the room); `names` restricts the areas, as one list for all stimuli or a dict stimulus -> list (default: every area of every dataset). The table has the columns of visit_table() with the area as `stimulus` and the run as `trial`, so episodes(), stimulus_totals(), stimulus_sequence() and session_summary() work on areas too. Start and end times come from t_abs where the datasets carry it (see attach_intervals); else from `visits`, the visit_table() of the same recording when its visits are laid end to end in trial order (clock_kind 'trials': a run then starts where its visit starts plus the time since the visit's first fixation); else NaN. A fixation inside two overlapping areas counts for both.
- `aoi_totals_over_stimuli(fixes, names=None, roster=None, reference=None)`: The AOI table of every stimulus in one: participant x stimulus x area, with shares and ranks over the whole room. share_of_areas relates an area's dwell to the participant's dwell over all listed areas of all stimuli, share_of_mapped to all their fixations on any stimulus; rank 1 is the participant's longest-looked area. With a `roster` (a list, or a dict stimulus -> participants) every participant gets a row per area, zeros where they never looked (looked = False).
- `roster_of(roster, stim)`: The participants a zero row is owed for `stim`: the list itself, or the entry of a dict stimulus -> list.
- `unit_summary(df_totals, unit_col='stimulus', dwell_col='dwell_s')`: One row per stimulus (or area): how many participants looked, median and mean dwell, visits and revisits. Takes stimulus_totals() or aoi_totals_over_stimuli() output (one row per participant and unit, zero rows included when they were requested). dwell_* over everyone, dwell_*_looked over those who looked.
- `stimulus_sequence(df_episodes, sep=' > ')`: Per participant: the stimuli in the order of their episodes, as one string, plus counts.
- `session_summary(df_visits, df_episodes=None, df_events=None, roster=None)`: Per participant: span on the recording clock from first to last mapped fixation, mapped time, stimuli, visits, revisits. span_s is the time between the first and the last fixation mapped on any stimulus of this dataset, mapped_s the union of the visit spans inside it (so unmapped_s is the time spent looking elsewhere, including walking). Logged events (participant, event, t_abs_ms from load_prolab_intervals) add one column per event name with its time in seconds, and event_span_s from the earliest to the latest event.
- `merged_span(start, end)`: Total length covered by the union of the intervals [start, end).
- `revisit_table(df_episodes, roster=None)`: Participant x stimulus: the first stay against the returns (stays after a stay at another stimulus). From episodes(): n_stays, n_returns (= n_stays - 1), returned, first_stay_s and returns_s (fixation time in the first stay and in all later stays), mean_return_s, share_in_returns, first_stay_no (which stay of the participant's route the first one was), return_after_s (pause between leaving the first stay and coming back the first time), n_between (stays at other stimuli in that pause) and n_others_between (distinct other stimuli in it: a circuit through the room before coming back). With a `roster` (a list, or a dict stimulus -> participants) the participants who never looked get zero rows (looked = False).
- `revisit_summary(df_revisits)`: One row per stimulus from revisit_table(): who looked, who came back, first stay against returns. share_returned is of those who looked; returns_mean over those who looked (0 for the ones who never came back), first_stay_*_s and share_in_returns_mean over those who looked, returns_*_s, mean_return_median_s, return_after_median_s, n_between_median and n_others_between_median over those who returned; share_of_stays_returns = all returns / all stays at the stimulus.
- `show_revisit_bars(ax, df_revisits, statistic='mean', colors=('#5aa9ff', '#ffb347'), stimuli=None)`: One horizontal bar per stimulus: fixation time in the first stay and in the returns, over those who looked. `statistic` is 'mean' or 'median' over the participants who looked at the stimulus (non-returners contribute 0 s of returns); the label at the bar's end says how many of them came back.
- `show_stay_matrix(ax, df_revisits, subjects=None, stimuli=None, cmap='viridis', annotate='auto')`: Participants (rows) x stimuli (columns): how many stays each participant had at each stimulus (0 = never looked). Numbers are written into the cells when the matrix is small (`annotate` 'auto': up to 40 rows and 25 columns), always with True, never with False.
- `stimulus_palette(stimuli)`: Dict stimulus -> RGBA (tab20 cycle).
- `show_visit_timeline(ax, df_visits, subjects=None, stimuli=None, colors=None, relative=True, df_events=None, row_height=0.8, highlight=None)`: Timeline: one row per participant, every visit a bar on the recording clock, coloured by stimulus. relative=True starts every participant at their first mapped fixation. Logged events are drawn as ticks. `highlight` names one stimulus whose bars are drawn opaque while the others fade.

### `creapy.stats.timeseries`

smoothed curves of a measure over viewing time, per group

- `measure_key(name)`: 'fixation_duration' or the GUI label 'Fixation Duration' -> 'fixation_duration'; ValueError otherwise.
- `value_series(fix, sac, measure)`: The raw per-event values of one measure: returns (dataset, values, y label).
- `smoothed_curve(dataset, values, sigma, step=0.05, weights=None)`: Gaussian-smoothed mean of `values` over viewing time: returns (t, mean, std) on a regular grid.
- `still_viewing_until(dataset, share=0.75)`: The viewing time (s) up to which at least `share` of the participants were still looking: the (1 - share) quantile of the times their last event ended. Self-paced viewing: beyond it a curve averages fewer, and other, people.
- `show_smoothed_curve(ax, dataset, values, sigma, n_std=0.05, color=None, label=None, step=0.05, t_valid=None)`: Draw smoothed_curve(...) on ax, dashed after t_valid, with a band of n_std standard deviations.
- `show_measure_curve(fix, sac, measure, sigma=2.0, n_std=0.05, ax=None, color=None, label=None, step=0.05)`: One call for a whole Time Series curve: value_series + show_smoothed_curve with axis labels.
- `split_by_group(fix, sac, grouping)`: [(group name, fix subset, sac subset)] for the participants of every group, groups in natural order.

### `creapy.stats.recurrence`

recurrence plots and RQA (Anderson et al. 2013), cross-recurrence

- `recurrence_matrix(xy, radius)`: Boolean (n, n) recurrence matrix of a scanpath: True where fixations i and j lie within radius pixels.
- `rqa_measures(xy, radius, min_line=2)`: Recurrence quantification analysis of one scanpath after Anderson et al. 2013.
- `default_radius(fix)`: Default recurrence radius for a dataset: 5 % of the stimulus diagonal in pixels.
- `participant_rqa(fix, radius=None, min_line=2)`: RQA measures per participant, one row each.
- `cross_recurrence(xy_a, xy_b, radius)`: Cross-recurrence of two scanpaths (each an (n, 2) array of x, y in pixels).
- `cross_recurrence_table(fix, radius=None, verbose=True, progress=None)`: Cross-recurrence for every unordered pair of participants, diagonal included.
- `show_recurrence_plot(ax, xy, radius, color='white')`: Draw the recurrence plot of one scanpath on ax: fixation index on both axes.

### `creapy.stats.spectrum`

Lomb–Scargle periodograms and Morlet scalograms

- `lomb_scargle(t, v, freqs)`: Normalised Lomb-Scargle periodogram of an irregularly sampled series: t in seconds.
- `default_frequencies(t_span, n=200)`: Log-spaced grid of n frequencies in Hz from 2 / t_span (two cycles per viewing) up to 2 Hz.
- `participant_periodogram(fix, values=None, freqs=None)`: Lomb-Scargle periodogram per participant.
- `mean_periodogram(df_power)`: Mean normalised power over the participant columns of a participant_periodogram() table, ignoring NaN.
- `dominant_period(df_power)`: Strongest rhythm per participant from a participant_periodogram() table.
- `resample_regular(t, v, step=0.05, sigma=0.3, weights=None)`: Put an irregular series (t in seconds, v) onto a regular grid by Gaussian smoothing.
- `morlet_scalogram(t_new, v_new, freqs, w0=6.0)`: Wavelet power of a REGULARLY sampled series (from resample_regular) with a complex Morlet wavelet.
- `show_periodogram(ax, df_power, freqs_or_index=None, color=None, label=None, individual_alpha=0.15)`: Plot a participant_periodogram() table on ax: one thin curve per participant, the mean in bold.
- `show_scalogram(ax, t_new, freqs, power, cmap='magma')`: Time x frequency map of wavelet power on ax (pcolormesh, log frequency axis): t_new in seconds.

### `creapy.similarity.heatmatch_result`

pairwise similarity results: matrix, boxplot, permutation test, viewer map, overview


#### class `PairwiseSimilarityResult`

Pairwise similarity scores between all subjects viewing one stimulus.


- `PairwiseSimilarityResult(df_sim, scores=None)`: Initialize self. See help(type(self)) for accurate signature.
- `.default_score()`: The score column used when `which` is not given (s_dir for HeatMatch, the first column otherwise).
- `.matrix(which=None, grouping=None)`: Symmetric participant x participant DataFrame of one score.
- `.matshow(which=None, grouping=None, ax=None, cmap='viridis', group_color='black')`: The similarity matrix as an image with a colour bar.
- `.show_boxplot(grouping, which=None, ax=None)`: Boxplots of the pairwise scores within each group and between each pair of groups ('A/B').
- `.permutation_test(grouping, which=None, n_permutations=10000, seed=0, verbose=True)`: One-sided permutation test: are participants more similar within their group than between groups?
- `.score_overview(grouping=None)`: Mean score over all unordered participant pairs, one row per score column.
- `.show_score_overview(grouping=None, ax=None, strip_prefix='mm_')`: Grouped bar chart of score_overview(): one group of bars per score.
- `.show_multidimensional_scaling(grouping=None, which=None, ax=None)`: Viewer map: each participant as a point in two dimensions.


#### class `HeatMatchSimilarityResult`

Pairwise HeatMatch similarity scores (Long et al. 2026): s_loc and s_dir (the default).


- `HeatMatchSimilarityResult(df_sim)`: Initialize self. See help(type(self)) for accurate signature.


#### class `HeatMatchSimilarityProfile`

Sliding-window HeatMatch similarity: pairwise scores per time window (viewer synchrony over time).


- `HeatMatchSimilarityProfile(df_profile, window)`: Initialize self. See help(type(self)) for accurate signature.
- `.curves(which='s_dir', grouping=None)`: {label: DataFrame indexed by window centre (s) with columns mean, std}.
- `.show_profile(which='s_dir', grouping=None, ax=None, n_std=0.05)`: Similarity over viewing time: the curves of curves() with a band of ± n_std standard deviations.


### `creapy.similarity.scanpath`

MultiMatch, ScanMatch and cross-recurrence between two scanpaths

- `scanmatch(path_a, path_b, width, height, grid=(12, 8), temporal_bin=None, gap=0.0, threshold_share=0.25)`: ScanMatch similarity of two scanpaths (Cristino et al. 2010), a score in [0, 1].
- `multimatch(path_a, path_b, width, height, amplitude_threshold=None, direction_threshold=None, duration_threshold=0.3)`: MultiMatch similarity of two scanpaths (Dewhurst et al. 2012): dict with the five scores.
- `scanpath_of(fix, subj)`: One participant's scanpath as an (n, 3) array of x, y in pixels and duration in seconds.
- `scanpath_similarity_table(fix, method='multimatch', verbose=True, progress=None, **kwargs)`: Pairwise scanpath similarity between all participants of fix, one row per unordered pair incl. the diagonal.

### `creapy.formats.table`

reading CSV/TSV/Excel robustly

- `sniff_delimiter(path, encoding)`: Guess the column separator of a text table from its header line: tab, ';', ',' or '|'.
- `read_table(path, sheet_name=0)`: Read one table (CSV/TSV/TXT with any common delimiter, or Excel with `sheet_name`) into a DataFrame.
- `is_text(series)`: True for object and string columns (pandas 3 reads text as StringDtype).
- `is_identifier(col)`: Columns that name participants, media or areas stay text even when every value looks like a number.
- `convert_decimal_commas(df)`: Turn '12,5' into 12.5 in text columns that are numeric apart from the decimal comma.
- `coerce_numeric(df)`: Make text columns numeric where at least 95 % of the non-empty values parse as numbers.
- `numeric_columns(df)`: Names of the columns with a numeric dtype.
- `image_like_columns(df)`: Names of the text columns whose values (the first 200 non-empty ones) mostly end in an image extension.

### `creapy.formats.detect`

format detection and column-mapping guesses

- `detect_format(columns)`: Classify a table by its column names alone (EyeLink fixation or saccade report, Tobii export, generic).
- `guess_mapping(df, fields)`: Best-effort column mapping for `fields` (FIXATION_FIELDS or SACCADE_FIELDS).
- `validate_mapping(df, mapping, fields)`: Human-readable problems with a mapping, as a list of strings; empty when the mapping is usable.

### `creapy.formats.tobii`

Tobii Pro Lab exports (Data, event-based metrics, AOI-based metrics)

- `strip_units(name)`: Column name without the unit suffix newer Pro Lab versions append.
- `timestamp_unit(columns)`: 'ms' or 'us' from the unit suffix of the 'Recording timestamp' column.
- `is_prolab_data_export(columns)`: True if the columns look like a Pro Lab Data export (one row per gaze sample).
- `is_prolab_event_export(columns)`: True if the columns of a Pro Lab event-based metrics export are present.
- `is_prolab_metrics_export(columns)`: True for an AOI-based metrics export: an 'AOI' column plus 'Total_duration_of_...' / 'Number_of_...'.
- `load_prolab_export(path_or_df)`: Load a Tobii Pro Lab export (file path or already-read DataFrame).
- `load_prolab_event_export(path_or_df)`: Event-based metrics export -> one row per fixation with participant, stimulus, trial, t, dur, x, y.
- `load_prolab_data_export(path_or_df, visits=True)`: Pro Lab Data export -> one row per fixation with the columns participant, stimulus, t (ms), dur (ms), x, y.
- `split_into_visits(df_fix, visit_gap_ms=5000)`: Number the visits of each participant to each stimulus / snapshot ('visit') and restart 't' at every visit. A new visit starts with every recording and after the gaze was off the stimulus for more than visit_gap_ms. Expects the loader's columns participant, recording, stimulus, t and dur in ms. The event-based export needs none of this: there Pro Lab's intervals are the visits.
- `collapse_samples(df_samples, keys)`: Collapse gaze samples to one row per fixation, grouped by `keys` (e.g. recording, stimulus, event_index).
- `data_export_columns_needed(header)`: The subset of a Data-export header worth reading: the base columns in DATA_EXPORT_BASE_COLUMNS.
- `load_prolab_data_export_chunked(path, chunksize=250000, progress=None)`: Same result as load_prolab_data_export(path) for huge TSV exports.
- `load_prolab_aoi_metrics_export(path_or_df)`: AOI-based metrics export -> (df, info).
- `load_prolab_intervals(path_or_df)`: AOI-based metrics export -> (df_intervals, aoi_sizes, df_events): the recording clock of every interval. The event-based export restarts its times with every interval (visit of a snapshot); the AOI-based export of the same project states Start_of_interval on the recording clock. df_intervals has one row per participant, stimulus (Media) and trial (Interval) with interval_start_ms and interval_duration_ms; aoi_sizes maps each stimulus to its AOI name to its size in pixels of the medium; df_events lists the logged events (participant, event, t_abs_ms) that Pro Lab reports as Time_to_first_Event.<name>.
- `aoi_names_by_stimulus(path_or_df)`: AOI-based metrics export -> {stimulus: {aoi_name: tag}}: every area Pro Lab defined on each medium. The event-based export names an area only where a fixation hit it, so an area nobody looked at is absent there; this listing restores it (with its Ungrouped tag, or '' when the export has none).
- `attach_intervals(df_fix, df_intervals)`: Add the recording clock to a fixation table from load_prolab_event_export: t_abs (ms) = interval start + t. Rows whose participant, stimulus and trial have no interval keep NaN. Returns a copy.
- `aoi_metrics_summary(df_aoi, metric, by='AOI', group_col=None)`: Summarise one metric column of the table from load_prolab_aoi_metrics_export over participants.

### `creapy.misc.utils`

natural sorting, image loading, time units, finding stimulus images

- `natural_key(value)`: Sort key that orders embedded numbers numerically ('vp2' before 'vp11'); letters compare lower-case.
- `natural_sorted(values)`: sorted() with natural_key, so 'vp2' comes before 'vp11'.
- `trial_order_values(trial)`: Sortable numbers for a trial column: the numbers themselves, else the natural-sort rank of the labels; missing values last.
- `load_stimulus_image(path, max_side=2400)`: Any image Pillow can open -> (uint8 RGB array, scale).
- `seconds_from_table_time(t)`: Convert a time column to seconds and report the unit it came in: values above 600,000 are taken as µs.
- `find_images(folder, max_depth=3)`: Dict lower-case file name and stem -> full path for every image in a folder, subfolders included.
- `condition_token(name, pattern='(?<![A-Za-z0-9])c\\d+(?![A-Za-z0-9])')`: The condition token in a stimulus name ('c1_r1_w2.jpg' -> 'c1', 'Boy_c2' -> 'c2'), or None.
- `grouping_from_stimulus_names(subj_to_names, pattern='(?<![A-Za-z0-9])c\\d+(?![A-Za-z0-9])')`: participant -> condition token read off the names of the stimuli that participant looked at. For museum studies whose snapshots are condition-specific (c1_..., c2_...) this derives each visitor's condition without a condition column. Pass one name per fixation (repetitions allowed): the most frequent token wins, so a stray fixation mapped onto the other condition's snapshot does not unseat it; a tie leaves the participant out. Returns None when fewer than two tokens occur.
- `grouping_from_participant_names(subjects, pattern='(?<![A-Za-z0-9])c\\d+(?![A-Za-z0-9])')`: participant -> condition token in the participant's own name ('M_c1_p01' -> 'c1'), or None.
- `split_by_name_prefix(grouping, pattern='(?<![A-Za-z0-9])c\\d+(?![A-Za-z0-9])')`: Conditions split by the participant-name prefix before the token ('A_c1_p01' -> 'A_c1') when it varies.

### `creapy.misc.contours`

figure-free contour paths for heatmaps

- `contour_levels(zmin, zmax, num_levels)`: The level boundaries matplotlib would pick for contourf(..., levels=num_levels).
- `filled_contour_paths(xx, yy, zz, levels)`: Filled-contour polygons without a figure: one matplotlib Path per interval [levels[i], levels[i+1]].

### `creapy.examples`

the synthetic example dataset

- `example_folder()`: Folder holding the example files.
- `example_dataset()`: Path of the example fixation CSV (demo_fixations.csv); pictures and table are generated on first call.
- `draw_picture_a(path)`: Paint synthetic picture A.
- `draw_picture_b(path)`: Paint synthetic picture B.
- `simulate_viewer(rng, attractors, weights, n_fix, focal, t_total=30.0)`: Simulate one viewer on one picture: a list of dicts with t_start (ms), dur (ms), x, y (px) and pupil.
- `make_example(folder)`: Write the whole example (two pictures, fixation table, README) into `folder`.
- `make_mobile_example(folder)`: Write a small mobile example into `folder`: a Pro Lab style event-based export with decimal commas, the matching AOI-based export (interval times and area sizes; the area plinth1 is listed there but never fixated) and four grey snapshots. The first participant returns to the first wall after the second one (a second interval). Returns (events_path, aois_path).

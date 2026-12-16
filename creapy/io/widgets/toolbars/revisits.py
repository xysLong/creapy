from PySide6.QtWidgets import QWidget, QVBoxLayout, QPushButton, QLabel, QComboBox, QCheckBox, QFrame
import creapy.io.widgets.utils as utils
import creapy.io.glossary as glossary


class RevisitsToolbar(QWidget):
    AVAILABLE_DISPLAY = ["First stay and returns", "Stays per participant (matrix)", "Returns (table)",
                         "Summary per stimulus (table)"]
    AVAILABLE_UNIT = ["Stimuli", "Areas (ticked in Areas of Interest)"]
    AVAILABLE_MIN_STAY = [0., 0.5, 1., 2., 3., 5., 10.]   # s of fixation time; shorter stays are brief glances
    DEFAULT_MIN_STAY = 0.

    def __init__(self, update_callback, parent=None):
        super().__init__(parent)
        self.update_callback = update_callback

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        top = QWidget(self)
        top_layout = QVBoxLayout(top)
        top_layout.setContentsMargins(12, 12, 12, 8)
        top_layout.setSpacing(8)

        unit_title = QLabel("Count returns to:")
        unit_title.setProperty("boldTitle", True)
        top_layout.addWidget(unit_title)
        self.unit_selector = QComboBox()
        self.unit_selector.addItems(self.AVAILABLE_UNIT)
        self.unit_selector.currentIndexChanged.connect(self.update_callback)
        top_layout.addWidget(self.unit_selector)

        title = QLabel("Display:")
        title.setProperty("boldTitle", True)
        top_layout.addWidget(title)
        self.display_selector = QComboBox()
        self.display_selector.addItems(self.AVAILABLE_DISPLAY)
        self.display_selector.currentIndexChanged.connect(self.update_callback)
        top_layout.addWidget(self.display_selector)
        self.hint = utils.add_hint(top_layout, "Who came back to a stimulus after looking at another one, how often, "
                                               "how soon, and how the first stay compares with the returns.")

        line1 = QFrame(self)
        line1.setObjectName("sectionSeparator")
        line1.setFrameShape(QFrame.NoFrame)
        line1.setFixedHeight(1)

        middle = QWidget(self)
        middle_layout = QVBoxLayout(middle)
        middle_layout.setContentsMargins(12, 8, 12, 8)
        middle_layout.setSpacing(8)
        stays_title = QLabel("Stays:")
        stays_title.setProperty("boldTitle", True)
        middle_layout.addWidget(stays_title)
        self.min_stay_slider, self.min_stay_label, _ = utils.add_slider_row(
            middle_layout, "Ignore stays shorter than:", 0, len(self.AVAILABLE_MIN_STAY) - 1,
            self.AVAILABLE_MIN_STAY.index(self.DEFAULT_MIN_STAY), self.update_labels_and_run)

        line2 = QFrame(self)
        line2.setObjectName("sectionSeparator")
        line2.setFrameShape(QFrame.NoFrame)
        line2.setFixedHeight(1)

        bottom = QWidget(self)
        bottom_layout = QVBoxLayout(bottom)
        bottom_layout.setContentsMargins(12, 8, 12, 12)
        bottom_layout.setSpacing(8)
        bars_title = QLabel("Bars:")
        bars_title.setProperty("boldTitle", True)
        bottom_layout.addWidget(bars_title)
        self.median_checkbox = QCheckBox("Medians instead of means")
        self.median_checkbox.setChecked(False)
        self.median_checkbox.stateChanged.connect(self.update_callback)
        bottom_layout.addWidget(self.median_checkbox)
        self.save_btn = QPushButton("Save as Image")
        bottom_layout.addWidget(self.save_btn)
        self.export_btn = QPushButton("Export Table…")
        bottom_layout.addWidget(self.export_btn)

        outer.addWidget(top)
        utils.add_section_separator(outer, line1)
        outer.addWidget(middle)
        utils.add_section_separator(outer, line2)
        outer.addWidget(bottom)
        outer.addStretch()
        self.update_labels_and_run(run=False)
        utils.apply_tooltips(self, dict(glossary.COMMON_TIPS, **glossary.TOOLTIPS['revisits']))

    def set_areas_available(self, available, reason=None):
        utils.set_combo_item_enabled(self.unit_selector, self.AVAILABLE_UNIT[1], available, reason)

    def get_params(self):
        return {"display": self.display_selector.currentText(),
                "unit": 'areas' if self.unit_selector.currentIndex() == 1 else 'stimuli',
                "min_stay_s": self.AVAILABLE_MIN_STAY[self.min_stay_slider.value()],
                "statistic": 'median' if self.median_checkbox.isChecked() else 'mean'}

    def update_labels_and_run(self, *_, run=True):
        min_stay = self.get_params()['min_stay_s']
        self.min_stay_label.setText("nothing" if min_stay == 0 else f"{min_stay:g} s")
        if run:
            self.update_callback()

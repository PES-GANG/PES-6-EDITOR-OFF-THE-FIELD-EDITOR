"""Kit Transformer (Photoshop <-> PES 6) + Multi-uniform Kits tab for PES 6: OTPE."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import List, Optional

from PIL import Image
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QDragEnterEvent, QDropEvent, QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .kit_builder import (
    KitSlotState,
    QuickKitParams,
    RGB,
    build_kit_from_slot,
    compose_back_preview_with_guides,
    default_team_slots,
    detect_kit_colors,
    draw_template_guides,
    export_kit_folder,
    export_team_slots,
    hex_rgb,
    list_system_fonts,
    next_slot_code,
    render_mini_kit,
)
from .kit_transformer import (
    generate_photoshop_guide_overlay,
    generate_photoshop_template,
    transform_pes6_to_sheet,
)


def pil_to_pixmap(img: Image.Image) -> QPixmap:
    rgba = img.convert("RGBA")
    data = rgba.tobytes("raw", "RGBA")
    qimg = QImage(data, rgba.width, rgba.height, rgba.width * 4, QImage.Format.Format_RGBA8888)
    return QPixmap.fromImage(qimg.copy())


class ColorButton(QPushButton):
    colorChanged = Signal(tuple)

    def __init__(self, color: RGB = (255, 255, 255), parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._color: RGB = color
        self.setFixedHeight(26)
        self.setMinimumWidth(82)
        self.clicked.connect(self._pick)
        self._refresh_style()

    def color(self) -> RGB:
        return self._color

    def set_color(self, color: RGB, emit: bool = False):
        self._color = (int(color[0]), int(color[1]), int(color[2]))
        self._refresh_style()
        if emit:
            self.colorChanged.emit(self._color)

    def _refresh_style(self):
        r, g, b = self._color
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        fg = "#111111" if luma > 140 else "#F5F5F5"
        hx = hex_rgb(self._color)
        self.setText(f"#{hx}")
        self.setStyleSheet(
            f"QPushButton {{ background-color: #{hx}; color: {fg}; "
            f"border: 1px solid #555; border-radius: 4px; font-weight: bold; padding: 2px 6px; }}"
        )

    def _pick(self):
        r, g, b = self._color
        chosen = QColorDialog.getColor(QColor(r, g, b), self, "Seleccionar color")
        if chosen.isValid():
            self.set_color((chosen.red(), chosen.green(), chosen.blue()), emit=True)


class DropImageLabel(QLabel):
    fileDropped = Signal(str)

    def __init__(self, placeholder: str, parent: Optional[QWidget] = None):
        super().__init__(placeholder, parent)
        self._placeholder = placeholder
        self.setAcceptDrops(True)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(130, 140)
        self.setMaximumHeight(165)
        self.setWordWrap(True)
        self.setStyleSheet(
            "QLabel { background: #1e222b; border: 1px dashed #4a5568; "
            "border-radius: 6px; color: #9aa5b1; padding: 6px; }"
        )

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if path:
                self.fileDropped.emit(path)

    def show_pil(self, img: Optional[Image.Image]):
        if img is None:
            self.setPixmap(QPixmap())
            self.setText(self._placeholder)
            return
        pm = pil_to_pixmap(img)
        scaled = pm.scaled(
            max(120, self.width() - 8),
            max(120, self.height() - 8),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.setPixmap(scaled)


class KitsTab(QWidget):
    """Kits tab focused on Kit Transformer (Photoshop <-> PES 6), Fonts/Back, and multi-uniform slots."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.slots: List[KitSlotState] = default_team_slots()
        self.current_slot_idx: int = 0
        self._syncing_ui: bool = False
        self._last_all_png: Optional[Image.Image] = None
        self._last_front_torso: Optional[Image.Image] = None
        self._last_back_torso: Optional[Image.Image] = None
        self._last_dir: str = str(Path.home() / "Downloads")
        self._fonts = list_system_fonts()

        self._rebuild_timer = QTimer(self)
        self._rebuild_timer.setSingleShot(True)
        self._rebuild_timer.setInterval(60)
        self._rebuild_timer.timeout.connect(self._rebuild_current_slot)

        self._build_ui()
        self._refresh_slot_combo()
        self._load_slot_into_ui(0)

    def current_slot(self) -> KitSlotState:
        return self.slots[self.current_slot_idx]

    # ------------------------------------------------------------------ UI Construction
    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 6, 8, 8)
        outer.setSpacing(6)

        # ---------------- Top Slot Manager Bar ----------------
        slot_bar = QHBoxLayout()
        slot_bar.setSpacing(6)
        lbl_slot = QLabel("Uniforme activo:")
        lbl_slot.setStyleSheet("font-weight: bold;")
        self.cmb_slot = QComboBox()
        self.cmb_slot.setMinimumWidth(210)
        self.cmb_slot.currentIndexChanged.connect(self._on_slot_selected)

        btn_add_p = QPushButton("+ Uniforme Jugador")
        btn_add_p.clicked.connect(lambda: self._add_slot(is_gk=False))
        btn_add_g = QPushButton("+ Uniforme Arquero")
        btn_add_g.clicked.connect(lambda: self._add_slot(is_gk=True))
        btn_dup = QPushButton("Duplicar actual")
        btn_dup.clicked.connect(self._duplicate_current_slot)
        self.btn_del_slot = QPushButton("Eliminar extra")
        self.btn_del_slot.clicked.connect(self._delete_current_slot)

        slot_bar.addWidget(lbl_slot)
        slot_bar.addWidget(self.cmb_slot)
        slot_bar.addWidget(btn_add_p)
        slot_bar.addWidget(btn_add_g)
        slot_bar.addWidget(btn_dup)
        slot_bar.addWidget(self.btn_del_slot)
        slot_bar.addStretch(1)
        outer.addLayout(slot_bar)

        # ---------------- Main Horizontal Splitter ----------------
        splitter = QSplitter(Qt.Orientation.Horizontal, self)
        outer.addWidget(splitter, 1)

        # ---------------- Left: Sub-tabs + Export bar ----------------
        left_wrap = QWidget()
        left_wrap.setMinimumWidth(420)
        left_lay = QVBoxLayout(left_wrap)
        left_lay.setContentsMargins(0, 0, 0, 0)
        left_lay.setSpacing(6)

        self.subtabs = QTabWidget()
        self.subtabs.addTab(self._build_transformer_subtab(), "1. Kit Transformer")
        self.subtabs.addTab(self._build_parts_subtab(), "2. Mangas / Short")
        self.subtabs.addTab(self._build_font_back_subtab(), "3. Fuente y Espalda")
        left_lay.addWidget(self.subtabs, 1)

        # Export & Config Footer
        exp_box = QGroupBox("Exportar Kitserver 6")
        exp_lay = QVBoxLayout(exp_box)
        exp_form = QFormLayout()

        self.ed_desc = QLineEdit()
        self.ed_desc.textChanged.connect(self._on_ui_changed)
        self.sp_model = QSpinBox()
        self.sp_model.setRange(0, 200)
        self.sp_model.setValue(33)
        self.sp_model.valueChanged.connect(self._on_ui_changed)
        self.chk_collar = QCheckBox("Collar = yes")
        self.chk_collar.setChecked(True)
        self.chk_collar.toggled.connect(self._on_ui_changed)
        self.cmb_res = QComboBox()
        self.cmb_res.addItem("1024 x 1024 (HD Kitserver)", (1024, 1024))
        self.cmb_res.addItem("512 x 256 (Clásico PES 6)", (512, 256))
        self.cmb_res.currentIndexChanged.connect(self._on_ui_changed)

        exp_form.addRow("Descripción:", self.ed_desc)
        exp_form.addRow("Model / Collar:", self._pair(self.sp_model, self.chk_collar))
        exp_form.addRow("Resolución:", self.cmb_res)
        exp_lay.addLayout(exp_form)

        exp_btns = QHBoxLayout()
        btn_exp_one = QPushButton("Exportar este uniforme")
        btn_exp_one.setStyleSheet(
            "QPushButton { background-color: #2563eb; color: white; font-weight: bold; padding: 7px; }"
            "QPushButton:hover { background-color: #1d4ed8; }"
        )
        btn_exp_one.clicked.connect(self._export_current_folder)

        btn_exp_all = QPushButton("Exportar TODO el equipo")
        btn_exp_all.setStyleSheet(
            "QPushButton { background-color: #059669; color: white; font-weight: bold; padding: 7px; }"
            "QPushButton:hover { background-color: #047857; }"
        )
        btn_exp_all.clicked.connect(self._export_all_team_slots)

        btn_exp_png = QPushButton("Solo all.png")
        btn_exp_png.clicked.connect(self._export_png_only)

        exp_btns.addWidget(btn_exp_one, 2)
        exp_btns.addWidget(btn_exp_all, 2)
        exp_btns.addWidget(btn_exp_png, 1)
        exp_lay.addLayout(exp_btns)
        left_lay.addWidget(exp_box)

        splitter.addWidget(left_wrap)

        # ---------------- Right: Live Previews ----------------
        right_wrap = QWidget()
        right_lay = QVBoxLayout(right_wrap)
        right_lay.setContentsMargins(4, 0, 0, 0)
        right_lay.setSpacing(6)

        cbar = QHBoxLayout()
        lbl_view = QLabel("Vista camiseta:")
        lbl_view.setStyleSheet("font-weight: bold;")
        self.rb_side_front = QRadioButton("Frente")
        self.rb_side_back = QRadioButton("Espalda (con recuadros)")
        self.rb_side_front.setChecked(True)
        self.rb_side_front.toggled.connect(self._refresh_previews)
        cbar.addWidget(lbl_view)
        cbar.addWidget(self.rb_side_front)
        cbar.addWidget(self.rb_side_back)
        cbar.addStretch(1)
        right_lay.addLayout(cbar)

        prev_split = QSplitter(Qt.Orientation.Horizontal)

        shirt_box = QGroupBox("Vista Previa Camiseta")
        shirt_lay = QVBoxLayout(shirt_box)
        self.lbl_shirt_view = QLabel()
        self.lbl_shirt_view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_shirt_view.setMinimumSize(260, 320)
        self.lbl_shirt_view.setStyleSheet("QLabel { background: #181b22; border-radius: 6px; }")
        shirt_lay.addWidget(self.lbl_shirt_view)
        prev_split.addWidget(shirt_box)

        out_split = QSplitter(Qt.Orientation.Vertical)

        mini_box = QGroupBox("Mini-Kit In-Game (kserv)")
        mini_lay = QVBoxLayout(mini_box)
        self.lbl_mini = QLabel()
        self.lbl_mini.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_mini.setMinimumSize(210, 260)
        self.lbl_mini.setStyleSheet("QLabel { background: #181b22; border-radius: 6px; }")
        mini_lay.addWidget(self.lbl_mini)
        out_split.addWidget(mini_box)

        uv_box = QGroupBox("Textura Plana (all.png)")
        uv_lay = QVBoxLayout(uv_box)
        self.chk_uv_guides = QCheckBox("Mostrar guías UV de PES 6")
        self.chk_uv_guides.toggled.connect(self._refresh_previews)
        uv_lay.addWidget(self.chk_uv_guides)
        self.lbl_uv = QLabel()
        self.lbl_uv.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_uv.setMinimumSize(240, 210)
        self.lbl_uv.setStyleSheet("QLabel { background: #181b22; border-radius: 6px; }")
        uv_lay.addWidget(self.lbl_uv, 1)
        out_split.addWidget(uv_box)

        prev_split.addWidget(out_split)
        prev_split.setSizes([350, 350])
        right_lay.addWidget(prev_split, 1)

        self.lbl_status = QLabel("Listo.")
        self.lbl_status.setStyleSheet("color: #9aa5b1; padding: 2px 4px;")
        right_lay.addWidget(self.lbl_status)

        splitter.addWidget(right_wrap)
        splitter.setSizes([450, 750])

    def _wrap_scroll(self, widget: QWidget) -> QScrollArea:
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.Shape.NoFrame)
        sc.setWidget(widget)
        return sc

    def _build_transformer_subtab(self) -> QScrollArea:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(10)

        dl_box = QGroupBox("Paso 1: Descargar Plantilla Legible para Photoshop")
        dl_lay = QVBoxLayout(dl_box)
        lbl_info = QLabel(
            "Descarga la plantilla ordenada (Frente, Espalda, Mangas, Short y Medias). "
            "Edítala cómodo en Photoshop / Photopea / GIMP pintando dentro de los 6 recuadros "
            "y luego súbela aquí abajo para transformarla automáticamente a formato PES 6."
        )
        lbl_info.setWordWrap(True)
        lbl_info.setStyleSheet("color: #cbd5e1;")
        dl_lay.addWidget(lbl_info)

        btn_dl_tpl = QPushButton("Descargar Plantilla Default (PNG 2048×1536)...")
        btn_dl_tpl.setStyleSheet(
            "QPushButton { background-color: #2563eb; color: white; font-weight: bold; padding: 8px; }"
            "QPushButton:hover { background-color: #1d4ed8; }"
        )
        btn_dl_tpl.clicked.connect(self._save_default_photoshop_template)

        btn_dl_guide = QPushButton("Descargar Capa de Guías Transparente (Escudo/Sponsor/Dorsal)...")
        btn_dl_guide.clicked.connect(self._save_photoshop_guide_overlay)

        dl_lay.addWidget(btn_dl_tpl)
        dl_lay.addWidget(btn_dl_guide)
        lay.addWidget(dl_box)

        up_box = QGroupBox("Paso 2: Subir Plantilla Editada → Transformar a PES 6")
        up_lay = QVBoxLayout(up_box)
        self.sheet_drop = DropImageLabel(
            "Arrastra aquí tu Plantilla Editada de Photoshop\n(PNG / JPG / WEBP 2048×1536)"
        )
        self.sheet_drop.fileDropped.connect(self.load_photoshop_sheet)

        up_btns = QHBoxLayout()
        btn_up = QPushButton("Subir Plantilla Editada...")
        btn_up.setStyleSheet(
            "QPushButton { background-color: #059669; color: white; font-weight: bold; padding: 8px; }"
            "QPushButton:hover { background-color: #047857; }"
        )
        btn_up.clicked.connect(self._browse_photoshop_sheet)

        btn_clear_sheet = QPushButton("Quitar plantilla")
        btn_clear_sheet.clicked.connect(self._clear_photoshop_sheet)

        up_btns.addWidget(btn_up, 2)
        up_btns.addWidget(btn_clear_sheet, 1)
        up_lay.addWidget(self.sheet_drop)
        up_lay.addLayout(up_btns)

        seam_form = QFormLayout()
        self.sl_seam = self._make_slider(0, 32, 8)
        seam_form.addRow("Suavizado costuras:", self.sl_seam)
        up_lay.addLayout(seam_form)
        lay.addWidget(up_box)

        rev_box = QGroupBox("Conversor Inverso: PES 6 all.png → Plantilla Legible Photoshop")
        rev_lay = QVBoxLayout(rev_box)
        lbl_rev = QLabel(
            "¿Ya tienes un kit de PES 6 (all.png) y quieres editarlo fácil en Photoshop? "
            "Desdóblalo a la plantilla legible de 6 recuadros."
        )
        lbl_rev.setWordWrap(True)
        lbl_rev.setStyleSheet("color: #94a3b8;")
        btn_rev = QPushButton("Convertir all.png de PES 6 → Plantilla Photoshop...")
        btn_rev.clicked.connect(self._convert_pes6_to_photoshop_sheet)
        rev_lay.addWidget(lbl_rev)
        rev_lay.addWidget(btn_rev)
        lay.addWidget(rev_box)

        lay.addStretch(1)
        return self._wrap_scroll(w)

    def _build_parts_subtab(self) -> QScrollArea:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(8)

        box = QGroupBox("Colores base por defecto (si aún no subes plantilla Photoshop)")
        pf = QFormLayout(box)

        self.btn_sleeve_col = ColorButton((195, 28, 38))
        self.btn_cuff_col = ColorButton((245, 245, 245))
        self.btn_sleeve_col.colorChanged.connect(self._on_ui_changed)
        self.btn_cuff_col.colorChanged.connect(self._on_ui_changed)
        self.sl_cuff = self._make_slider(0, 35, 12)

        pf.addRow("Manga / Puño:", self._pair(self.btn_sleeve_col, self.btn_cuff_col))
        pf.addRow("Alto puño %:", self.sl_cuff)

        self.cmb_shorts_style = QComboBox()
        self.cmb_shorts_style.addItem("Franja lateral", "side_stripe")
        self.cmb_shorts_style.addItem("Borde inferior", "hem_trim")
        self.cmb_shorts_style.addItem("Liso", "solid")
        self.cmb_shorts_style.currentIndexChanged.connect(self._on_ui_changed)
        self.btn_shorts_col = ColorButton((25, 35, 65))
        self.btn_shorts_acc = ColorButton((245, 245, 245))
        self.btn_shorts_col.colorChanged.connect(self._on_ui_changed)
        self.btn_shorts_acc.colorChanged.connect(self._on_ui_changed)

        pf.addRow("Estilo short:", self.cmb_shorts_style)
        pf.addRow("Short / Acento:", self._pair(self.btn_shorts_col, self.btn_shorts_acc))

        self.cmb_socks_style = QComboBox()
        self.cmb_socks_style.addItem("Banda superior", "top_band")
        self.cmb_socks_style.addItem("Doble banda", "double_band")
        self.cmb_socks_style.addItem("Lisas", "solid")
        self.cmb_socks_style.currentIndexChanged.connect(self._on_ui_changed)
        self.btn_socks_col = ColorButton((195, 28, 38))
        self.btn_socks_acc = ColorButton((245, 245, 245))
        self.btn_socks_col.colorChanged.connect(self._on_ui_changed)
        self.btn_socks_acc.colorChanged.connect(self._on_ui_changed)

        pf.addRow("Estilo medias:", self.cmb_socks_style)
        pf.addRow("Medias / Acento:", self._pair(self.btn_socks_col, self.btn_socks_acc))

        lay.addWidget(box)
        lay.addStretch(1)
        return self._wrap_scroll(w)

    def _build_font_back_subtab(self) -> QScrollArea:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(8)

        fbox = QGroupBox("Tipografía y Números (font.png + num_back.png + num_shorts.png)")
        ff = QFormLayout(fbox)

        self.chk_gen_fonts = QCheckBox("Exportar font.png, num_back.png y num_shorts.png")
        self.chk_gen_fonts.setChecked(True)
        self.chk_gen_fonts.toggled.connect(self._on_ui_changed)
        ff.addRow(self.chk_gen_fonts)

        self.cmb_font = QComboBox()
        for label, path in self._fonts:
            self.cmb_font.addItem(label, path)
        self.cmb_font.currentIndexChanged.connect(self._on_ui_changed)

        self.btn_font_fill = ColorButton((250, 250, 250))
        self.btn_font_stroke = ColorButton((20, 20, 20))
        self.btn_font_fill.colorChanged.connect(self._on_ui_changed)
        self.btn_font_stroke.colorChanged.connect(self._on_ui_changed)
        self.sp_font_stroke_w = QSpinBox()
        self.sp_font_stroke_w.setRange(0, 6)
        self.sp_font_stroke_w.setValue(2)
        self.sp_font_stroke_w.valueChanged.connect(self._on_ui_changed)

        ff.addRow("Fuente:", self.cmb_font)
        ff.addRow("Relleno / Borde:", self._pair(self.btn_font_fill, self.btn_font_stroke))
        ff.addRow("Grosor borde:", self.sp_font_stroke_w)
        lay.addWidget(fbox)

        bbox = QGroupBox("Recuadros y Posición Trasera (config.txt)")
        bf = QFormLayout(bbox)

        self.cmb_name_loc = QComboBox()
        self.cmb_name_loc.addItems(["top", "bottom", "off"])
        self.cmb_name_loc.currentIndexChanged.connect(self._on_ui_changed)

        self.cmb_name_shape = QComboBox()
        self.cmb_name_shape.addItem("type1 (Recto)", "type1")
        self.cmb_name_shape.addItem("type2 (Curvo suave)", "type2")
        self.cmb_name_shape.addItem("type3 (Curvo alto)", "type3")
        self.cmb_name_shape.currentIndexChanged.connect(self._on_ui_changed)

        self.cmb_num_loc = QComboBox()
        self.cmb_num_loc.addItems(["center", "top", "off"])
        self.cmb_num_loc.currentIndexChanged.connect(self._on_ui_changed)

        self.cmb_snum_loc = QComboBox()
        self.cmb_snum_loc.addItems(["left", "right", "both", "off"])
        self.cmb_snum_loc.currentIndexChanged.connect(self._on_ui_changed)

        self.ed_sample_name = QLineEdit("JUGADOR")
        self.ed_sample_num = QLineEdit("10")
        self.ed_sample_num.setMaximumWidth(64)
        self.ed_sample_name.textChanged.connect(self._on_ui_changed)
        self.ed_sample_num.textChanged.connect(self._on_ui_changed)

        self.chk_back_guides = QCheckBox("Mostrar guías de recuadros en vista Espalda")
        self.chk_back_guides.setChecked(True)
        self.chk_back_guides.toggled.connect(self._on_ui_changed)

        bf.addRow("Posición nombre:", self.cmb_name_loc)
        bf.addRow("Forma nombre:", self.cmb_name_shape)
        bf.addRow("Posición dorsal:", self.cmb_num_loc)
        bf.addRow("Dorsal en short:", self.cmb_snum_loc)
        bf.addRow("Vista previa (Nombre / Nº):", self._pair(self.ed_sample_name, self.ed_sample_num))
        bf.addRow(self.chk_back_guides)
        lay.addWidget(bbox)

        pbox = QGroupBox("Recuadro liso en la espalda (para camisetas rayadas)")
        pf = QFormLayout(pbox)
        self.chk_back_box = QCheckBox("Activar recuadro sólido trasero")
        self.chk_back_box.toggled.connect(self._on_ui_changed)
        self.btn_back_box_col = ColorButton((195, 28, 38))
        self.btn_back_box_col.colorChanged.connect(self._on_ui_changed)
        self.sl_bbox_x = self._make_slider(15, 85, 50)
        self.sl_bbox_y = self._make_slider(15, 85, 54)
        self.sl_bbox_w = self._make_slider(15, 95, 54)
        self.sl_bbox_h = self._make_slider(15, 90, 44)

        pf.addRow(self.chk_back_box, self.btn_back_box_col)
        pf.addRow("Centro X / Y %:", self._pair(self.sl_bbox_x, self.sl_bbox_y))
        pf.addRow("Ancho / Alto %:", self._pair(self.sl_bbox_w, self.sl_bbox_h))
        lay.addWidget(pbox)
        lay.addStretch(1)
        return self._wrap_scroll(w)

    # ------------------------------------------------------------------ Helpers
    def _make_slider(self, mn: int, mx: int, val: int, callback=None) -> QSlider:
        sl = QSlider(Qt.Orientation.Horizontal)
        sl.setRange(mn, mx)
        sl.setValue(val)
        sl.valueChanged.connect(callback or self._on_ui_changed)
        return sl

    @staticmethod
    def _pair(w1: QWidget, w2: QWidget) -> QWidget:
        box = QWidget()
        lay = QHBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        lay.addWidget(w1)
        lay.addWidget(w2)
        return box

    @staticmethod
    def _set_combo_data(cmb: QComboBox, val):
        idx = cmb.findData(val)
        if idx >= 0:
            cmb.setCurrentIndex(idx)

    # ------------------------------------------------------------------ Slot management
    def _refresh_slot_combo(self):
        self._syncing_ui = True
        self.cmb_slot.clear()
        for s in self.slots:
            self.cmb_slot.addItem(f"{s.params.slot_code} — {s.params.slot_label}")
        self.cmb_slot.setCurrentIndex(self.current_slot_idx)
        self.btn_del_slot.setEnabled(self.current_slot().params.slot_code not in ("pa", "pb", "ga", "gb"))
        self._syncing_ui = False

    def _on_slot_selected(self, idx: int):
        if self._syncing_ui or idx < 0 or idx >= len(self.slots):
            return
        self._save_ui_to_slot()
        self.current_slot_idx = idx
        self._load_slot_into_ui(idx)

    def _add_slot(self, is_gk: bool):
        self._save_ui_to_slot()
        code, label = next_slot_code([s.params.slot_code for s in self.slots], is_gk=is_gk)
        base_col = (24, 145, 165) if is_gk else (40, 85, 190)
        p = QuickKitParams(
            slot_code=code,
            slot_label=label,
            is_gk=is_gk,
            description=f"{label} ({code})",
            base_color=base_col,
            sleeve_color=base_col,
            socks_color=base_col,
            back_box_color=base_col,
        )
        self.slots.append(KitSlotState(p))
        self.current_slot_idx = len(self.slots) - 1
        self._refresh_slot_combo()
        self._load_slot_into_ui(self.current_slot_idx)

    def _duplicate_current_slot(self):
        self._save_ui_to_slot()
        src = self.current_slot()
        code, label = next_slot_code([s.params.slot_code for s in self.slots], is_gk=src.params.is_gk)
        new_p = copy.deepcopy(src.params)
        new_p.slot_code = code
        new_p.slot_label = f"{label} (copia)"
        new_p.description = f"{label} ({code})"
        dup = KitSlotState(
            params=new_p,
            sheet_image=src.sheet_image.copy() if src.sheet_image is not None else None,
        )
        self.slots.append(dup)
        self.current_slot_idx = len(self.slots) - 1
        self._refresh_slot_combo()
        self._load_slot_into_ui(self.current_slot_idx)

    def _delete_current_slot(self):
        code = self.current_slot().params.slot_code
        if code in ("pa", "pb", "ga", "gb"):
            return
        del self.slots[self.current_slot_idx]
        self.current_slot_idx = max(0, self.current_slot_idx - 1)
        self._refresh_slot_combo()
        self._load_slot_into_ui(self.current_slot_idx)

    def _load_slot_into_ui(self, idx: int):
        self._syncing_ui = True
        slot = self.slots[idx]
        p = slot.params

        self.sl_seam.setValue(int(round(p.seam_blend)))
        self.btn_sleeve_col.set_color(p.sleeve_color)
        self.btn_cuff_col.set_color(p.cuff_color)
        self.sl_cuff.setValue(int(round(p.cuff_height * 100)))

        self._set_combo_data(self.cmb_shorts_style, p.shorts_style)
        self.btn_shorts_col.set_color(p.shorts_color)
        self.btn_shorts_acc.set_color(p.shorts_accent)

        self._set_combo_data(self.cmb_socks_style, p.socks_style)
        self.btn_socks_col.set_color(p.socks_color)
        self.btn_socks_acc.set_color(p.socks_accent)

        self.chk_gen_fonts.setChecked(p.generate_font_files)
        if p.font_path:
            self._set_combo_data(self.cmb_font, p.font_path)
        self.btn_font_fill.set_color(p.font_fill_color)
        self.btn_font_stroke.set_color(p.font_outline_color)
        self.sp_font_stroke_w.setValue(p.font_outline_width)

        self.cmb_name_loc.setCurrentText(p.name_location)
        self._set_combo_data(self.cmb_name_shape, p.name_shape)
        self.cmb_num_loc.setCurrentText(p.shirt_number_location)
        self.cmb_snum_loc.setCurrentText(p.shorts_number_location)
        self.ed_sample_name.setText(p.sample_name)
        self.ed_sample_num.setText(p.sample_number)
        self.chk_back_guides.setChecked(p.show_back_guides)

        self.chk_back_box.setChecked(p.back_box_enabled)
        self.btn_back_box_col.set_color(p.back_box_color)
        self.sl_bbox_x.setValue(int(round(p.back_box_x * 100)))
        self.sl_bbox_y.setValue(int(round(p.back_box_y * 100)))
        self.sl_bbox_w.setValue(int(round(p.back_box_w * 100)))
        self.sl_bbox_h.setValue(int(round(p.back_box_h * 100)))

        self.ed_desc.setText(p.description)
        self.sp_model.setValue(p.model)
        self.chk_collar.setChecked(p.collar)
        self._set_combo_data(self.cmb_res, (p.out_w, p.out_h))

        self.btn_del_slot.setEnabled(p.slot_code not in ("pa", "pb", "ga", "gb"))
        self._syncing_ui = False
        self._rebuild_current_slot()

    def _save_ui_to_slot(self):
        p = self.current_slot().params
        p.seam_blend = float(self.sl_seam.value())
        p.sleeve_color = self.btn_sleeve_col.color()
        p.cuff_color = self.btn_cuff_col.color()
        p.cuff_height = self.sl_cuff.value() / 100.0

        p.shorts_style = self.cmb_shorts_style.currentData()
        p.shorts_color = self.btn_shorts_col.color()
        p.shorts_accent = self.btn_shorts_acc.color()

        p.socks_style = self.cmb_socks_style.currentData()
        p.socks_color = self.btn_socks_col.color()
        p.socks_accent = self.btn_socks_acc.color()

        p.generate_font_files = self.chk_gen_fonts.isChecked()
        p.font_path = self.cmb_font.currentData() or ""
        p.font_fill_color = self.btn_font_fill.color()
        p.font_outline_color = self.btn_font_stroke.color()
        p.font_outline_width = self.sp_font_stroke_w.value()

        p.name_location = self.cmb_name_loc.currentText()
        p.name_shape = self.cmb_name_shape.currentData()
        p.shirt_number_location = self.cmb_num_loc.currentText()
        p.shorts_number_location = self.cmb_snum_loc.currentText()
        p.sample_name = self.ed_sample_name.text()
        p.sample_number = self.ed_sample_num.text()
        p.show_back_guides = self.chk_back_guides.isChecked()

        p.back_box_enabled = self.chk_back_box.isChecked()
        p.back_box_color = self.btn_back_box_col.color()
        p.back_box_x = self.sl_bbox_x.value() / 100.0
        p.back_box_y = self.sl_bbox_y.value() / 100.0
        p.back_box_w = self.sl_bbox_w.value() / 100.0
        p.back_box_h = self.sl_bbox_h.value() / 100.0

        p.description = self.ed_desc.text().strip() or f"{p.slot_label} ({p.slot_code})"
        p.model = self.sp_model.value()
        p.collar = self.chk_collar.isChecked()
        p.out_w, p.out_h = self.cmb_res.currentData()

    def _on_ui_changed(self, *_args):
        if self._syncing_ui:
            return
        self._save_ui_to_slot()
        self._rebuild_timer.start()

    # ------------------------------------------------------------------ Kit Transformer (Photoshop <-> PES 6)
    def _save_default_photoshop_template(self):
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar Plantilla Legible para Photoshop",
            str(Path(self._last_dir) / "PES6_OTPE_Plantilla_Photoshop.png"),
            "PNG (*.png)",
        )
        if not path:
            return
        self._last_dir = str(Path(path).parent)
        generate_photoshop_template(with_subtle_guides=False).save(path, format="PNG")
        QMessageBox.information(
            self,
            "Plantilla guardada",
            f"Plantilla legible (2048×1536) guardada en:\n{path}\n\n"
            "Ábrela en Photoshop, pinta dentro de los 6 recuadros y vuelve a subirla en el Paso 2.",
        )

    def _save_photoshop_guide_overlay(self):
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar Capa de Guías Transparente",
            str(Path(self._last_dir) / "PES6_OTPE_Guias_Transparentes.png"),
            "PNG (*.png)",
        )
        if not path:
            return
        self._last_dir = str(Path(path).parent)
        generate_photoshop_guide_overlay().save(path, format="PNG")
        QMessageBox.information(
            self,
            "Guías guardadas",
            f"Capa de guías transparente guardada en:\n{path}\n\n"
            "Colócala encima en Photoshop como referencia y ocúltala antes de exportar.",
        )

    def _browse_photoshop_sheet(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Subir Plantilla Editada de Photoshop",
            self._last_dir,
            "Imágenes (*.png *.jpg *.jpeg *.webp *.bmp)",
        )
        if path:
            self.load_photoshop_sheet(path)

    def load_photoshop_sheet(self, path: str):
        try:
            img = Image.open(path)
            img.load()
        except Exception as exc:
            QMessageBox.critical(self, "Error de imagen", f"No se pudo abrir la plantilla:\n{exc}")
            return
        self._last_dir = str(Path(path).parent)
        slot = self.current_slot()
        slot.sheet_image = img.convert("RGB")
        slot.params.source_mode = "sheet"
        self._rebuild_current_slot()

    def _clear_photoshop_sheet(self):
        slot = self.current_slot()
        slot.sheet_image = None
        slot.params.source_mode = "designer"
        self.sheet_drop.show_pil(None)
        self._rebuild_current_slot()

    def _convert_pes6_to_photoshop_sheet(self):
        src_path, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar all.png de PES 6 para desdoblar",
            self._last_dir,
            "Imágenes (*.png *.bmp *.jpg)",
        )
        if not src_path:
            return
        self._last_dir = str(Path(src_path).parent)
        try:
            all_im = Image.open(src_path)
            all_im.load()
        except Exception as exc:
            QMessageBox.critical(self, "Error de imagen", f"No se pudo abrir all.png:\n{exc}")
            return

        out_path, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar Plantilla Legible Photoshop",
            str(Path(self._last_dir) / f"{Path(src_path).stem}_photoshop.png"),
            "PNG (*.png)",
        )
        if not out_path:
            return
        transform_pes6_to_sheet(all_im).save(out_path, format="PNG")
        QMessageBox.information(
            self,
            "Conversión lista",
            f"El all.png fue desdoblado a Plantilla Legible Photoshop:\n{out_path}",
        )

    # ------------------------------------------------------------------ Rebuild & Previews
    def _rebuild_current_slot(self):
        slot = self.current_slot()
        all_png, f_torso, b_torso, _, _ = build_kit_from_slot(slot)
        self._last_all_png = all_png
        self._last_front_torso = f_torso
        self._last_back_torso = b_torso
        self.sheet_drop.show_pil(slot.sheet_image)
        self._refresh_previews()

    def _refresh_previews(self):
        if self._last_all_png is None or self._last_front_torso is None or self._last_back_torso is None:
            return
        slot = self.current_slot()
        view_im = (
            self._last_front_torso
            if self.rb_side_front.isChecked()
            else compose_back_preview_with_guides(self._last_back_torso, slot.params)
        )
        v_pm = pil_to_pixmap(view_im)
        self.lbl_shirt_view.setPixmap(
            v_pm.scaled(
                max(220, self.lbl_shirt_view.width() - 10),
                max(260, self.lbl_shirt_view.height() - 10),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

        mini = render_mini_kit(self._last_all_png, scale=2.0)
        mini_pm = pil_to_pixmap(mini)
        self.lbl_mini.setPixmap(
            mini_pm.scaled(
                max(160, self.lbl_mini.width() - 10),
                max(220, self.lbl_mini.height() - 10),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

        uv_im = draw_template_guides(self._last_all_png) if self.chk_uv_guides.isChecked() else self._last_all_png
        uv_pm = pil_to_pixmap(uv_im)
        self.lbl_uv.setPixmap(
            uv_pm.scaled(
                max(200, self.lbl_uv.width() - 10),
                max(180, self.lbl_uv.height() - 10),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

        shirt_c, shorts_c = detect_kit_colors(self._last_all_png)
        src_txt = "Plantilla Photoshop" if slot.sheet_image is not None else "Base default"
        self.lbl_status.setText(
            f"Slot [{slot.params.slot_code}] {slot.params.slot_label}  |  {src_txt}  |  "
            f"{self._last_all_png.width}x{self._last_all_png.height}  |  "
            f"radar=#{hex_rgb(shirt_c)}  |  shorts=#{hex_rgb(shorts_c)}"
        )

    # ------------------------------------------------------------------ Exports
    def _export_current_folder(self):
        self._save_ui_to_slot()
        if self._last_all_png is None:
            return
        code = self.current_slot().params.slot_code
        folder = QFileDialog.getExistingDirectory(
            self, f"Seleccionar carpeta Kitserver para '{code}'", self._last_dir
        )
        if not folder:
            return
        self._last_dir = folder
        png_path, cfg_path = export_kit_folder(Path(folder), self._last_all_png, self.current_slot().params)
        extra = "\n• font.png + num_back.png + num_shorts.png" if self.current_slot().params.generate_font_files else ""
        QMessageBox.information(
            self,
            "Uniforme exportado",
            f"Uniforme '{code}' guardado en:\n• {png_path}\n• {cfg_path}{extra}",
        )

    def _export_all_team_slots(self):
        self._save_ui_to_slot()
        folder = QFileDialog.getExistingDirectory(
            self, "Seleccionar carpeta del equipo en GDB\\uni (creará pa, pb, ga, gb...)", self._last_dir
        )
        if not folder:
            return
        self._last_dir = folder
        exported = export_team_slots(Path(folder), self.slots)
        summary = "\n".join(f"• {code}: {path}" for code, path in exported.items())
        QMessageBox.information(
            self,
            "Equipo completo exportado",
            f"Se exportaron {len(exported)} uniformes:\n\n{summary}",
        )

    def _export_png_only(self):
        if self._last_all_png is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Guardar all.png", str(Path(self._last_dir) / "all.png"), "PNG (*.png)"
        )
        if not path:
            return
        self._last_dir = str(Path(path).parent)
        self._last_all_png.save(path, format="PNG")
        QMessageBox.information(self, "PNG guardado", f"Guardado en:\n{path}")

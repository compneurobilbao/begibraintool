'''
Vas a ser mi programador de interfaz gráfica en python tkinter. Vengo del mundo de Java así que muchas referencias serán respecto al mundo de swing. Contexto: la GUI no va a ser más que una ventana para seleccionar los módulos y la configuración de estos módulos (que al cerrar la ventana se traduce a una estructura de datos) de un experimento de psychopy. La idea es configurar el experimento de psychopy desde aquí.

Especificaciones: cuento con dos archivos .py; gui.py y gui_config_manager.py. En config manager almaceno el codigo con un diccionario de los módulos disponibles (que luego lee psychopy) y funciones como save_config_to_file, load_saved_configuration... en gui.py unicamente debo tener aspectos gráficos.

El codigo debe estar bien estructurado y tener al principio una sección de confiugración global donde almacene los ratios, ya que quiero trabajar con un layout en el root tipo 'border layout'. Adjunto ejemplo a continuación. Muy inmportante la opción de debug, para poder visualizar los paneles, también en el ejemplo. 

El código debe ser en ingles (nombres de variables)
'''


import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser
import tkinter.font as tkfont
from PIL import Image, ImageTk, ImageSequence
import json
import os
import queue
import threading
import time
# from python_scripts 
import gui_config_manager
import peripherals          # detected peripherals panel (USB + Gazepoint Control)
import screen_selection     # output monitor and window mode of the experiment
import dvs_recorder         # DVS camera recording (default bias file, Metavision Studio check)
import matplotlib.colors as mcolors

##############################################################
##############################################################
# _________________ GLOBAL CONFIGURATION _________________ #
##############################################################
##############################################################

DEBUG_LAYOUT = False  # Enable/disable debug layout colors

WINDOW_WIDTH_RATIO = 0.9
WINDOW_HEIGHT_RATIO = 0.85

NORTH_RATIO = 0.15
SOUTH_RATIO = 0.02

CENTER_TOP_RATIO = 0.26
CENTER_MIDDLE_RATIO = 0.45
CENTER_BOTTOM_RATIO = 0.29

#FONT SIZE CONFIG
FONT_SCALE = 1.3#1.85#1.30 # Default - changed dynamically below
TITLE_SIZE = 60 
PANEL_TITLE_SIZE = 15 
TEXT_SIZE = 11
TOOLTIP_SIZE = 10
TOOLTIP_DELAY_MS = 400   # pointer still over a widget this long before its tooltip shows

SHOW_GIF_TOOLTIPS = True
TOOLTIP_GIF_SCALE = 0.2 # Scale factor for tooltip GIFs


# BANNER CONFIG
LOGO_SIZE = (180, 150)   # tamaño máximo del logo (ancho, alto)
BANNER_BG = "#ffffff"  # azul grisáceo elegante
TITLE_FG = "#261866"

# COLORS
BASE_COLOR = "#261866"

GIF_CACHE = {}  # Cache por ruta

# Last monitor / window mode chosen in the GUI. A setting of this computer, not of the
# protocol: it is not saved in the protocol JSON.
# src folder: images and data paths are relative to it, so the GUI works in any copy
SRC_DIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir))


def resolve_src_path(path):
    """Image path for the GUI: a relative path is taken from src; an absolute path that does
    not exist (e.g. saved in an old protocol on another computer) is looked up by its file
    name in src/images/gui_images and src/images. Returns the path to try (None if empty)."""
    if not path:
        return None
    candidates = [path if os.path.isabs(path) else os.path.join(SRC_DIR, path)]
    name = os.path.basename(str(path).replace("\\", "/"))
    candidates += [os.path.join(SRC_DIR, "images", "gui_images", name), os.path.join(SRC_DIR, "images", name)]
    for candidate in candidates:
        if os.path.isfile(candidate):
            return os.path.normpath(candidate)
    return candidates[0]


SCREEN_SELECTION_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir,
                                     "config_data", "last_screen_selection.json")
PERIPHERALS_REFRESH_MS = 5000   # how often the peripherals panel checks the devices again

# Pixel sizes (logo, tooltips, windows...) are multiplied by DPI / 96. The GUI makes the
# process DPI aware (screen_selection.make_dpi_aware), so on a monitor with Windows
# scaling it works in physical pixels; fonts in points already follow the DPI.
UI_SCALE = 1.0  # set by BegibraintoolGUI

##############################################################

def scaled_font(base_size, weight="normal", family="Arial"):
        return (family, int(base_size * FONT_SCALE), weight)

def place_tooltip(tip, widget):
    """Put a tooltip window next to `widget`, never on top of it: below the widget, or above
    it if there is no room below, and inside the application window horizontally. A tooltip
    over its widget sits under the mouse pointer and takes the clicks (the buttons seemed
    not to react)."""
    tip.update_idletasks()
    tw, th = tip.winfo_reqwidth(), tip.winfo_reqheight()
    window = widget.winfo_toplevel()
    left, top = window.winfo_rootx(), window.winfo_rooty()
    right, bottom = left + window.winfo_width(), top + window.winfo_height()
    gap = int(4 * UI_SCALE)
    x = widget.winfo_rootx() + int(10 * UI_SCALE)
    y = widget.winfo_rooty() + widget.winfo_height() + gap
    if x + tw > right:
        x = max(left, right - tw)
    if y + th > bottom and widget.winfo_rooty() - th - gap >= top:
        y = widget.winfo_rooty() - th - gap
    tip.geometry(f"+{x}+{y}")


def _normalize_color(color_str):
    try:
        return mcolors.to_hex(color_str)
    except ValueError:
        return "#000000"
    
class TopBanner:
    """
    Banner con 3 zonas:
      - Left: logo (frame de tamaño fijo = logo_size)
      - Center: título (expansible)
      - Right: tiempo + botón Run (frame de tamaño fijo = logo_size)
    """
    def __init__(self, parent, logo_path=None, title_text="BEGIBRAINTOOL",
                 bg="#4f5a65", fg="white", logo_size=(160, 160),
                 on_run=None, get_time_estimate=None):

        self.parent = parent
        self.logo_path = logo_path
        self.title_text = title_text
        self.bg = bg
        self.fg = fg
        self.logo_size = logo_size
        self.logo_image = None  # keep ref
        self.on_run = on_run or (lambda: print("[RUN] Triggered"))
        self.get_time_estimate = get_time_estimate or (lambda: 0)

        self._build()

    # ---------------- internal build ----------------
    def _build(self):
        self.parent.configure(bg=self.bg)
        self.parent.grid_rowconfigure(0, weight=1, minsize=self.logo_size[1] + 20)
        self.parent.grid_columnconfigure(0, weight=0, minsize=self.logo_size[0] + 20)
        self.parent.grid_columnconfigure(1, weight=1)
        self.parent.grid_columnconfigure(2, weight=0, minsize=self.logo_size[0] + 20)

        self._build_left()
        self._build_center()
        self._build_right()

    def _build_left(self):
        self.left = tk.Frame(self.parent, bg=self.bg, width=self.logo_size[0], height=self.logo_size[1])
        self.left.grid(row=0, column=0, sticky="nsew", padx=(10, 10), pady=10)
        self.left.grid_propagate(False)

        if self.logo_path:
            try:
                img = Image.open(self.logo_path)
                img.thumbnail(self.logo_size, Image.LANCZOS)
                self.logo_image = ImageTk.PhotoImage(img)
                self.parent._image_ref_logo = self.logo_image
                tk.Label(self.left, image=self.logo_image, bg=self.bg).pack(expand=True)
                return
            except Exception as e:
                print(f"[WARNING] Could not load logo: {e}")

        tk.Label(self.left, text="Logo", font=("Arial", 10), bg=self.bg, fg=self.fg).pack(expand=True)

    def _build_center(self):
        self.center = tk.Frame(self.parent, bg=self.bg)
        self.center.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        self.center.grid_rowconfigure(0, weight=1)
        self.center.grid_columnconfigure(0, weight=1)

        self.title_label = tk.Label(
            self.center,
            text=self.title_text,
            font=scaled_font(TITLE_SIZE, "bold"),
            bg=self.bg,
            fg=self.fg,
            anchor="center",
        )
        self.title_label.grid(row=0, column=0, sticky="nsew")

    def _build_right(self):
        # wide enough for the Run button with the estimated time ("999 min" at most)
        run_font = scaled_font(16, "bold")
        width = max(self.logo_size[0], tkfont.Font(font=run_font).measure("⏱️ 999 min") + int(70 * UI_SCALE))
        self.parent.grid_columnconfigure(2, weight=0, minsize=width + 20)
        self.right = tk.Frame(self.parent, bg=self.bg, width=width, height=self.logo_size[1])
        self.right.grid(row=0, column=2, sticky="nsew", padx=(10, 10), pady=10)
        self.right.grid_propagate(False)

        self.right.grid_rowconfigure(0, weight=0)
        self.right.grid_rowconfigure(1, weight=1)
        self.right.grid_columnconfigure(0, weight=1)

        # Botón Run, with the estimated time of the selected tests (set_time)
        self.run_btn = run_btn = tk.Button(
            self.right,
            text="▶ Run\n⏱️ 0 min",
            font=run_font,
            bg="#27ae60",
            fg="white",
            activebackground="#2ecc71",
            activeforeground="white",
            command=self.on_run
        )
        run_btn.grid(row=1, column=0, sticky="nsew", padx=15, pady=15)

    # ---------------- public helpers ----------------
    def set_time(self, minutes):
        """Estimated time of the selected tests, shown inside the Run button."""
        if hasattr(self, "run_btn"):
            self.run_btn.config(text=f"▶ Run\n⏱️ {minutes} min")

class GeneralConfigPanel:
    """
    Builds the General Configuration panel from `general_config`.
    - Left column: every general_config item (language, general and specific tutorial).
    - Middle column: screen configuration, i.e. output monitor and window mode
      (python_scripts/screen_selection.py), kept in the `screen_selection_dict` given.
    - Right column: load / save protocol and test order buttons. The estimated time goes
      to the Run button (on_time).
    - Supports 'radio_button', bool, str (with options => Combobox), and 'file_path' types.
    - Localizes labels/tooltips using general_config["language"].
    - Keeps general_config[...] ["value"] in sync with UI.
    """
    SCREEN_TEXTS = {
        "title": {"es": "Configuración de pantalla", "en": "Screen configuration", "eu": "Pantailaren konfigurazioa"},
        "screen": {"es": "Pantalla de salida", "en": "Output screen", "eu": "Irteerako pantaila"},
        "mode": {"es": "Modo de ventana", "en": "Window mode", "eu": "Leiho modua"},
        "screen_tip": {
            "es": "Monitor donde se abre el experimento, con su resolución nativa (detectado con pyglet, "
                  "como lo verá PsychoPy). La elección se recuerda en este equipo.",
            "en": "Monitor where the experiment opens, with its native resolution (detected with pyglet, "
                  "as PsychoPy will see it). The choice is remembered on this computer.",
            "eu": "Esperimentua irekitzen den monitorea, bere bereizmen natiboarekin. "
                  "Aukera ordenagailu honetan gogoratzen da."},
    }
    BUTTON_TEXTS = {
        "load": {"es": "📂 Cargar protocolo", "en": "📂 Load protocol", "eu": "📂 Kargatu protokoloa"},
        "save": {"es": "💾 Guardar protocolo", "en": "💾 Save protocol", "eu": "💾 Gorde protokoloa"},
        "order": {"es": "↕ Orden de las pruebas", "en": "↕ Test order", "eu": "↕ Proben ordena"},
        "order_tip": {
            "es": "Abre una ventana para ordenar las pruebas seleccionadas. El orden se guarda con el protocolo.",
            "en": "Opens a window to order the selected tests. The order is saved with the protocol.",
            "eu": "Hautatutako probak ordenatzeko leihoa irekitzen du. Ordena protokoloarekin gordetzen da."},
        "load_tip": {
            "es": "Carga un protocolo guardado: fichero JSON con la configuración de la GUI "
                  "(idioma, tutoriales, tests seleccionados y opciones).",
            "en": "Load a saved protocol: JSON file with the GUI configuration "
                  "(language, tutorials, selected tests and options).",
            "eu": "Kargatu gordetako protokolo bat: GUIaren konfigurazioa duen JSON fitxategia."},
        "save_tip": {
            "es": "Guarda la configuración actual como protocolo (fichero JSON): idioma, tutoriales, "
                  "tests seleccionados y opciones. La pantalla no va en el protocolo: se recuerda en este equipo.",
            "en": "Save the current configuration as a protocol (JSON file): language, tutorials, "
                  "selected tests and options. The screen is not part of the protocol: it is remembered on this computer.",
            "eu": "Gorde uneko konfigurazioa protokolo gisa (JSON fitxategia)."},
    }

    def __init__(self, parent, general_config_dict, tooltip_factory, on_run=None, on_load=None, compute_time_fn=None, on_language_change=None,
                 screens=None, screen_selection_dict=None, on_order=None, on_time=None):
        self.parent = parent
        self.general_config = general_config_dict
        self.create_tooltip = tooltip_factory
        self.on_run = on_run or (lambda cfg: print("Run with config:", cfg))
        self.on_load = on_load or (lambda: print("Load config not connected"))
        self.on_order = on_order or (lambda: print("Test order window not connected"))
        self.on_time = on_time or (lambda minutes: None)    # shows the estimated time (Run button)
        self.compute_estimated_time = compute_time_fn or (lambda modules: 0)
        self.on_language_change = on_language_change or (lambda: None)
        self.screens = screens or screen_selection.detect_screens()
        self.screen_selection = (screen_selection_dict if screen_selection_dict is not None
                                 else screen_selection.default_selection(self.screens))

        self.BG = "#f7f7f7"
        self.FONT_TITLE = scaled_font(PANEL_TITLE_SIZE, "bold")
        self.field_vars = {}  # key -> tk.Variable | (tick_var, path_var)
        self.lang_var = None  # reference for language Combo

        self._build()

    # --------- helpers (i18n) ----------
    def _current_lang(self):
        item = self.general_config.get("language", {})
        val = item.get("value")
        if not val:
            val = item.get("default", "en")
        return val

    def _vname(self, item):
        lang = self._current_lang()
        return item.get("variable_display_name", {}).get(lang, "")

    def _tooltip(self, item):
        lang = self._current_lang()
        return item.get("tooltip", {}).get(lang, "")

    def _label(self, parent, text):
        if not text:
            return None
        lbl = ttk.Label(parent, text=text)
        lbl.pack(anchor="w")
        return lbl
    
    def update_time(self):
        """
        Estimated time of the selected tests (compute_estimated_time), shown by on_time in
        the Run button.
        """
        try:
            total = self.compute_estimated_time(gui_config_manager.modules)
            self.on_time(total)
        except Exception as e:
            print(f"[ERROR] Estimating time: {e}")

    # --------- builders ----------
    def _build(self):
        if hasattr(self, 'frame'):
            self.frame.destroy()

        # Root frame of the panel
        self.frame = tk.Frame(self.parent, background=self.BG,  highlightbackground=BASE_COLOR, highlightthickness=1)
        self.frame.pack(fill="x", padx=10, pady=5)

        # Header
        header = tk.Frame(self.frame, bg=BASE_COLOR)
        header.pack(fill="x")
        title_lbl = tk.Label(
            header,
            text="GENERAL CONFIGURATION",
            bg=BASE_COLOR,
            fg="white",
            font=scaled_font(PANEL_TITLE_SIZE, "bold"),
            padx=10, pady=4,
            anchor="center"
        )
        title_lbl.pack(fill="x")

        # Column container: fields | screen configuration | buttons
        col_container = tk.Frame(self.frame, background=self.BG)
        col_container.pack(fill="x", padx=10, pady=5)
        for i, weight in enumerate((2, 5, 2)):
            col_container.grid_columnconfigure(i, weight=weight, uniform="general_columns")
        col_container.grid_rowconfigure(0, weight=1)

        self.columns = []
        for i in range(3):
            col = tk.Frame(col_container, background=self.BG)
            col.grid(row=0, column=i, sticky="nsew", padx=5)
            self.columns.append(col)
        fields_col, screen_col, right_col = self.columns

        # 🔹 Language, general tutorial and specific tutorial in the same column
        keys = list(self.general_config.keys())
        if "language" in keys:
            keys.remove("language")
            keys.insert(0, "language")
        for key in keys:
            if self.general_config[key].get("type") is list:
                continue    # protocol_order: edited in its own window (button "Orden de las pruebas")
            self._create_field(fields_col, key, self.general_config[key])

        # 🔹 Screen configuration (output monitor + window mode) in the freed column
        self._build_screen_config(screen_col)

        # 🔹 Load / save protocol + estimated time
        self._build_buttons(right_col)
        self.update_time()

    def _build_screen_config(self, parent):
        """Output monitor and window mode, as two drop-down lists (as compact as the
        language + tutorials column) and a warning line for the modes other than full screen."""
        lang = self._current_lang()
        T = self.SCREEN_TEXTS
        parent.grid_columnconfigure(1, weight=1)

        ttk.Label(parent, text=T["title"].get(lang, T["title"]["en"]),
                  font=scaled_font(TEXT_SIZE, "bold")).grid(row=0, column=0, columnspan=2, sticky="w")

        # output monitor (pyglet index = PsychoPy 'screen' in code; shown from 1 as in Builder)
        ttk.Label(parent, text=T["screen"].get(lang, T["screen"]["en"]) + ":").grid(
            row=1, column=0, sticky="w", padx=(0, 10), pady=2)
        self._screen_labels = [screen_selection.screen_label(s, lang) for s in self.screens]
        current = self.screen_selection.get("screen", self.screens[-1]["index"])
        pos = next((i for i, s in enumerate(self.screens) if s["index"] == current), len(self.screens) - 1)
        self.screen_combo = ttk.Combobox(parent, values=self._screen_labels, state="readonly",
                                         width=max(len(x) for x in self._screen_labels) + 2)
        self.screen_combo.current(pos)
        self.screen_combo.grid(row=1, column=1, sticky="w", pady=2)
        self.screen_combo.bind("<<ComboboxSelected>>", self._on_screen_change)
        self.create_tooltip(self.screen_combo, T["screen_tip"].get(lang, T["screen_tip"]["en"]))

        # window mode
        ttk.Label(parent, text=T["mode"].get(lang, T["mode"]["en"]) + ":").grid(
            row=2, column=0, sticky="w", padx=(0, 10), pady=2)
        self._mode_keys = list(screen_selection.WINDOW_MODES)
        mode_labels = [screen_selection.WINDOW_MODES[k]["label"].get(lang, screen_selection.WINDOW_MODES[k]["label"]["en"])
                       for k in self._mode_keys]
        self.mode_combo = ttk.Combobox(parent, values=mode_labels, state="readonly",
                                       width=max(len(x) for x in mode_labels) + 2)
        self.mode_combo.current(self._mode_keys.index(screen_selection.window_mode(self.screen_selection)))
        self.mode_combo.grid(row=2, column=1, sticky="w", pady=2)
        self.mode_combo.bind("<<ComboboxSelected>>", self._on_mode_change)

        # description (tooltip) and warning of the selected mode
        self.mode_warning = tk.Label(parent, text="", background=self.BG, fg="#b45309",
                                     font=scaled_font(TEXT_SIZE - 2, "bold"), justify="left", anchor="w")
        self.mode_warning.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(2, 0))
        parent.bind("<Configure>", lambda e: self.mode_warning.config(wraplength=max(150, e.width - 10)))
        self._update_mode_warning()

    def _selected_mode(self):
        return self._mode_keys[self.mode_combo.current()]

    def _on_screen_change(self, event=None):
        self.screen_selection["screen"] = self.screens[self.screen_combo.current()]["index"]

    def _on_mode_change(self, event=None):
        mode = self._selected_mode()
        self.screen_selection["window_mode"] = mode
        self._update_mode_warning()
        if mode == "borderless":      # warn: it goes through the Windows compositor (timing)
            lang = self._current_lang()
            info = screen_selection.WINDOW_MODES[mode]
            messagebox.showwarning(info["label"].get(lang, info["label"]["en"]),
                                   info["tooltip"].get(lang, info["tooltip"]["en"]), parent=self.frame)

    def _update_mode_warning(self):
        lang = self._current_lang()
        mode = self._selected_mode()
        warning = screen_selection.MODE_WARNINGS.get(mode, {})
        self.mode_warning.config(text=warning.get(lang, warning.get("en", "")))
        info = screen_selection.WINDOW_MODES[mode]["tooltip"]
        self.create_tooltip(self.mode_combo, info.get(lang, info["en"]))

    def _build_buttons(self, parent):
        lang = self._current_lang()
        T = self.BUTTON_TEXTS

        # Botón Cargar protocolo 📂
        load_btn = tk.Button(
            parent,
            text=T["load"].get(lang, T["load"]["en"]),
            font=scaled_font(11, "bold"),
            pady=0,
            bg="#2980b9",
            fg="white",
            activebackground="#3498db",
            activeforeground="white",
            command=self.on_load
        )
        load_btn.pack(fill="x", pady=(2, 1))
        self.create_tooltip(load_btn, T["load_tip"].get(lang, T["load_tip"]["en"]))

        # Botón Guardar protocolo 💾
        save_btn = tk.Button(
            parent,
            text=T["save"].get(lang, T["save"]["en"]),
            font=scaled_font(11, "bold"),
            pady=0,
            bg="#27ae60",
            fg="white",
            activebackground="#2ecc71",
            activeforeground="white",
            command=gui_config_manager.save_configuration_to_file,
        )
        save_btn.pack(fill="x", pady=1)
        self.create_tooltip(save_btn, T["save_tip"].get(lang, T["save_tip"]["en"]))

        # Botón Orden de las pruebas ↕
        order_btn = tk.Button(
            parent,
            text=T["order"].get(lang, T["order"]["en"]),
            font=scaled_font(11, "bold"),
            pady=0,
            bg="#8e44ad",
            fg="white",
            activebackground="#9b59b6",
            activeforeground="white",
            command=self.on_order,
        )
        order_btn.pack(fill="x", pady=(1, 2))
        self.create_tooltip(order_btn, T["order_tip"].get(lang, T["order_tip"]["en"]))

        # (the estimated time is shown in the Run button)

    def _create_field(self, parent, key, cfg):
        ftype = cfg.get("type")
        # Container frame for spacing
        block = tk.Frame(parent, background=self.BG)
        block.pack(fill="x", pady=4, anchor="w")

        # For checkbuttons we sometimes prefer the label inline, but keep a header when provided
        label_text = self._vname(cfg)
        header = self._label(block, f"{label_text}:") if (label_text and ftype not in (bool, "file_path")) else None

        # ---- radio_button
        if ftype == "radio_button":
            default = cfg.get("default")
            var = tk.StringVar(value=cfg.get("value", default))
            if cfg["value"] is None:
                cfg["value"] = cfg.get("default")

            row = tk.Frame(block, background=self.BG)
            row.pack(anchor="w")
            for opt in cfg.get("options", []):
                text = opt.capitalize()
                rb = ttk.Radiobutton(row, text=text, variable=var, value=opt,
                                     command=lambda k=key, v=var: self._update_value(k, v.get()))
                rb.pack(side="left", padx=(0, 6))
            self._maybe_tooltip(row, cfg)
            self.field_vars[key] = var
            # initial sync
            self._update_value(key, var.get())

        # ---- bool
        elif ftype == bool:
            current = cfg.get("value", cfg.get("default", False))
            var = tk.BooleanVar(value=current)
            cb_text = label_text or key.replace("_", " ").capitalize()
            cb = ttk.Checkbutton(block, text=cb_text, variable=var,
                                 command=lambda k=key, v=var: self._update_value(k, v.get()))
            cb.pack(anchor="w")
            self._maybe_tooltip(cb, cfg)
            self.field_vars[key] = var
            self._update_value(key, var.get())

        # ---- str with options => Combobox (language fits here)
        elif ftype == str and "options" in cfg:
            default = cfg.get("default")
            var = tk.StringVar(value=cfg.get("value", default))
            if cfg["value"] is None:
                cfg["value"] = cfg.get("default")
            combo = ttk.Combobox(block, textvariable=var, values=cfg["options"], state="readonly", width=14)
            combo.pack(anchor="w")
            self._maybe_tooltip(combo, cfg)
            self.field_vars[key] = var
            self._update_value(key, var.get())

            # Special: When language changes, refresh texts
            if key == "language":
                self.lang_var = var
                combo.bind("<<ComboboxSelected>>", self._on_language_change)

        # ---- file_path
        elif ftype == "file_path":
            tick_var = tk.BooleanVar(value=bool(cfg.get("value")))
            path_var = tk.StringVar(value=cfg.get("value") or "")

            def toggle_state():
                st = "normal" if tick_var.get() else "disabled"
                entry.config(state=st)
                browse_btn.config(state=st)
                # If disabled, we set None (or empty) in config
                self._update_value(key, path_var.get() if tick_var.get() else "")

            cb_text = label_text or key.replace("_", " ").capitalize()
            cb = ttk.Checkbutton(block, text=cb_text, variable=tick_var, command=toggle_state)
            cb.pack(anchor="w")

            row = tk.Frame(block, background=self.BG)
            row.pack(fill="x")
            entry = ttk.Entry(row, textvariable=path_var, width=28, state="disabled")
            entry.pack(side="left", fill="x", expand=True, padx=(0, 6))

            def browse():
                path = filedialog.askopenfilename(title="Select file", filetypes=[("All files", "*.*")])
                if path:
                    path_var.set(path)
                    self._update_value(key, path if tick_var.get() else "")

            browse_btn = ttk.Button(row, text="Browse", command=browse, state="disabled")
            browse_btn.pack(side="left")

            self._maybe_tooltip(cb, cfg)
            self.field_vars[key] = (tick_var, path_var)
            toggle_state()  # initialize state

        # ---- plain str / numeric fallback (if ever needed)
        else:
            # Fallback entry (kept simple)
            val = cfg.get("value", cfg.get("default", ""))
            var = tk.StringVar(value=str(val) if val is not None else "")
            ent = ttk.Entry(block, textvariable=var, width=20)
            ent.pack(anchor="w")
            self._maybe_tooltip(ent, cfg)
            ent.bind("<FocusOut>", lambda e, k=key, v=var: self._update_value(k, v.get()))
            ent.bind("<Return>",  lambda e, k=key, v=var: self._update_value(k, v.get()))
            self.field_vars[key] = var
            self._update_value(key, var.get())

    def _maybe_tooltip(self, widget, cfg):
        tip = self._tooltip(cfg)
        gif_path = cfg.get("gif_source", None)

        if gif_path:
            print(f"Attaching tooltip with gif: {tip}, gif: {gif_path}")
            self.create_tooltip(widget, tip, gif_path)

        elif tip:
            print(f"Attaching tooltip: {tip}, gif: {gif_path}")
            self.create_tooltip(widget, tip)

    def _update_value(self, key, value):
        # Keep general_config[key]["value"] updated
        if key in self.general_config:
            self.general_config[key]["value"] = value

    def _on_language_change(self, event=None):
        # Update general_config and re-render texts/tooltips
        new_lang = self.lang_var.get()
        self._update_value("language", new_lang)
        self._refresh_texts()
        self.on_language_change()

    def _refresh_texts(self):
        """Refresh texts after a language change: full rebuild (values and screen selection are kept)."""
        self._build()

    def _handle_run(self):
        # Produce a clean dict snapshot with user selections
        snapshot = {}
        for key, cfg in self.general_config.items():
            val = cfg.get("value", cfg.get("default"))
            snapshot[key] = val
        self.on_run(snapshot)

class ModuleSelectionPanel:
    """
    Creates a module panel directly inside the given parent frame.
    - Title (translated)
    - Dynamic list of test checkboxes (with tooltips)
    - Bottom-centered 'Advanced options' button opening a Toplevel
    - Keeps `modules[module_key]['tests'][test_key]['selected']` in sync
    """
    def __init__(self, parent, module_key, module_data, get_current_language, tooltip_factory,
                 on_open_advanced=None, on_test_toggle=None):
        self.parent = parent
        self.module_key = module_key
        self.module_data = module_data
        self.get_lang = get_current_language
        self.create_tooltip = tooltip_factory
        self.on_open_advanced = on_open_advanced  # optional callback(panel)->None
        self.on_test_toggle = on_test_toggle

        # Keep references for refresh
        self.title_label = None
        self.advanced_btn = None
        self.test_widgets = []  # list of dicts: { 'key', 'var', 'cb', 'tooltip_text' }

        self._build()

    # ---------- UI build ----------
    def _build(self):
        # Clear the container frame first
        for child in self.parent.winfo_children():
            child.destroy()

        # Title with background banner (top centered)
        header = tk.Frame(self.parent, bg=BASE_COLOR)
        header.pack(fill="x")

        self.title_label = tk.Label(
            header,
            text=self._module_title(),
            font=scaled_font(PANEL_TITLE_SIZE, "bold"),
            bg=BASE_COLOR,
            fg="white",
            anchor="center",
            pady=6
        )
        self.title_label.pack(fill="x")

        # Checkbox de selección global ===
        self.select_all_var = tk.BooleanVar(value=self._all_tests_selected())
        select_all_cb = ttk.Checkbutton(
            self.parent,
            text=self._select_all_text(),
            variable=self.select_all_var,
            command=self._on_select_all_toggle
        )
        select_all_cb.pack(anchor="nw", pady=(6, 4), padx=(20, 0))

        # Tests (left aligned)
        self.test_widgets.clear()
        for test_key, test_data in self.module_data.get("tests", {}).items():
            self._add_test_checkbox(test_key, test_data)

        # Advanced options button (bottom-centered)
        self.advanced_btn = tk.Button(
            self.parent,
            text=self._advanced_text(),
            command=self._open_advanced_window,
            bg="#2980b9",
            fg="white",
            activebackground="#3498db",
            relief="raised"
        )
        self.advanced_btn.pack(side="bottom", pady=6)

    def _add_test_checkbox(self, test_key, test_data):
        lang = self.get_lang()
        name = test_data.get("name", {}).get(lang, test_key)
        enabled = test_data.get("enabled", True)
        selected = bool(test_data.get("selected", False))

        var = tk.BooleanVar(value=selected)

        def on_toggle():
            self.module_data["tests"][test_key]["selected"] = var.get()
            self._update_module_selected_flag()
            if callable(self.on_test_toggle):
                self.on_test_toggle()

        cb = ttk.Checkbutton(self.parent, text=name, variable=var, command=on_toggle)
        if not enabled:
            cb.state(["disabled"])
        cb.pack(anchor="nw", pady=2, padx=(40, 0))

        # --- Tooltip + GIF (compatibilidad con create_tooltip antigua) ---
        tooltip_text = test_data.get("tooltip", {}).get(lang, "")
        gif_path = test_data.get("gif_source", None)
        try:
            # nueva firma: (widget, text, gif_path)
            self.create_tooltip(cb, tooltip_text, gif_path)
            #self.tooltip_factory(cb, tooltip_text, gif_path)
        except TypeError:
            # firma antigua: (widget, text)
            self.create_tooltip(cb, tooltip_text)

        self.test_widgets.append({
            "key": test_key,
            "var": var,
            "cb": cb,
            "tooltip_text": tooltip_text,
        })

    def _select_all_text(self):
        return {
            "es": "Seleccionar todo",
            "en": "Select all",
            "eu": "Hautatu denak"
        }.get(self.get_lang(), "Select all")
    
    def _on_select_all_toggle(self):
        select_all = self.select_all_var.get()

        for item in self.test_widgets:
            var = item["var"]
            cb = item["cb"]
            test_key = item["key"]

            if "disabled" not in cb.state():  # solo afecta a los habilitados
                var.set(select_all)
                self.module_data["tests"][test_key]["selected"] = select_all
                
        self._update_module_selected_flag()

        if callable(self.on_test_toggle):
            self.on_test_toggle()

    def _all_tests_selected(self):
        for test_data in self.module_data.get("tests", {}).values():
            if test_data.get("enabled", True) and not test_data.get("selected", False):
                return False
        return True

    def _module_title(self):
        lang = self.get_lang()
        return self.module_data.get("name", {}).get(lang, self.module_key)

    def _advanced_text(self):
        lang = self.get_lang()
        return {
            "es": "Opciones avanzadas",
            "en": "ADVANCED CONFIGURATION",
            "eu": "Aukera aurreratuak",
        }.get(lang, "ADVANCED CONFIGURATION")

    def _open_advanced_window(self):
        lang = self.get_lang()

        top = tk.Toplevel(self.parent)
        top.title(self.module_data["name"].get(lang, self.module_key))
        top.geometry(f"{int(720 * UI_SCALE)}x{int(560 * UI_SCALE)}")
        top.grab_set()

        # style = ttk.Style()
        # style.configure("Custom.TNotebook.Tab", font=scaled_font(TEXT_SIZE))

        style = ttk.Style()
        # style.theme_use("clam")

        unique_style = "AdvancedWindow.TNotebook"
        unique_tab_style = f"{unique_style}.Tab"

        # 🔹 Heredamos el layout del notebook base
        style.layout(unique_style, style.layout("TNotebook"))
        style.layout(unique_tab_style, style.layout("TNotebook.Tab"))

        # Estilo base del notebook
        style.configure(
            unique_style,
            background="#f5f5f5",
            borderwidth=0,
            padding=[6, 6]
        )

        # Estilo de las pestañas
        style.configure(
            unique_tab_style,
            font=scaled_font(TEXT_SIZE - 2, "bold"),
            padding=[10, 5],
            background="#e6e6e6",
            foreground="#5E5E5E",
            borderwidth=0
        ) 

        style.map(
            unique_tab_style,
            background=[ # not working
                ("selected", "#751010"),
                ("active", "#f0f0f0")
            ],
            foreground=[
                ("selected", BASE_COLOR),
                ("active", "#686868")
            ]
        )


        notebook = ttk.Notebook(top, style=unique_style)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)

        # === Pestaña de configuración general del módulo ===
        if "config" in self.module_data:
            general_config = self.module_data["config"]
            frame = self._build_config_frame(notebook, general_config, is_grouped=True)
            tab_label = {
                "es": "Configuración general",
                "en": "General settings",
                "eu": "Ezarpen orokorrak"
            }.get(lang, "Settings")
            notebook.add(frame, text=tab_label)

        # === Pestañas por test con configuración individual ===
        for test_key, test_data in self.module_data.get("tests", {}).items():
            if "config" in test_data:
                frame = self._build_config_frame(notebook, test_data["config"], is_grouped=False)
                test_name = test_data.get("name", {}).get(lang, test_key)
                notebook.add(frame, text=test_name)

    def _build_config_frame(self, parent, config_dict, is_grouped=False):
        frame = tk.Frame(parent, background="#f7f7f7")

        if is_grouped:
            # Agrupado por secciones (ej. grating, noise, etc.)
            for group_key, group_fields in config_dict.items():
                group_label = {
                    "grating": {"es": "Estímulo Gabor", "en": "Gabor stimulus", "eu": "Gabor estimulu"},
                    "noise": {"es": "Ruido visual", "en": "Visual noise", "eu": "Zarata bisuala"},
                    "experiment_params": {"es": "Parámetros del experimento", "en": "Experiment parameters", "eu": "Esperimentuaren parametroak"},
                    "staircase_test": {"es": "Test de umbral", "en": "Threshold test", "eu": "Atalase proba"},
                }.get(group_key, {})

                title = group_label.get(self.get_lang(), group_key.capitalize())

                section = tk.LabelFrame(
                    frame, text=title,
                    font=scaled_font(TEXT_SIZE, "bold"),
                    background="#f7f7f7", bd=1, relief="groove", labelanchor="n"
                )
                section.pack(fill="x", padx=10, pady=6)

                self._fill_fields(section, group_fields)

        else:
            # Diccionario plano
            self._fill_fields(frame, config_dict)
        
        # ======== ACTION BUTTONS (Save + Reset) ========
        btn_texts_save = {
            "es": "Guardar y cerrar",
            "en": "Save and Close",
            "eu": "Gorde eta itxi"
        }
        btn_texts_reset = {
            "es": "Restablecer valores por defecto",
            "en": "Reset to default values",
            "eu": "Balio lehenetsiak berrezarri"
        }

        idioma = self.get_lang()
        btn_save_text = btn_texts_save.get(idioma, "Save and Close")
        btn_reset_text = btn_texts_reset.get(idioma, "Reset to default values")

        def save_and_close():
            parent.winfo_toplevel().destroy()  # cierra la ventana superior

        def reset_to_defaults():
            """
            Restablece todos los valores del diccionario a su valor 'default'
            y actualiza los widgets correspondientes.
            """
            def recursive_reset(config):
                for key, item in config.items():
                    if isinstance(item, dict) and "value" in item:
                        default_val = item.get("default")
                        item["value"] = default_val
                    elif isinstance(item, dict):
                        recursive_reset(item)

            recursive_reset(config_dict)
            # Recrear los widgets de configuración desde cero
            for child in frame.winfo_children():
                child.destroy()
            # reconstruir la parte visible
            if is_grouped:
                for group_key, group_fields in config_dict.items():
                    group_label = {
                        "grating": {"es": "Estímulo Gabor", "en": "Gabor stimulus", "eu": "Gabor estimulu"},
                        "noise": {"es": "Ruido visual", "en": "Visual noise", "eu": "Zarata bisuala"},
                        "experiment_params": {"es": "Parámetros del experimento", "en": "Experiment parameters", "eu": "Esperimentuaren parametroak"},
                        "staircase_test": {"es": "Test de umbral", "en": "Threshold test", "eu": "Atalase proba"},
                    }.get(group_key, {})
                    title = group_label.get(self.get_lang(), group_key.capitalize())
                    section = tk.LabelFrame(
                        frame, text=title,
                        font=scaled_font(TEXT_SIZE, "bold"),
                        background="#f7f7f7", bd=1, relief="groove", labelanchor="n"
                    )
                    section.pack(fill="x", padx=10, pady=6)
                    self._fill_fields(section, group_fields)
            else:
                self._fill_fields(frame, config_dict)

            # volver a poner los botones
            btn_frame = tk.Frame(frame, bg="#f7f7f7")
            btn_frame.pack(fill="x", pady=(10, 10))
            ttk.Button(btn_frame, text=btn_reset_text, command=reset_to_defaults).pack(side="left", padx=(10, 5))
            ttk.Button(btn_frame, text=btn_save_text, command=save_and_close).pack(side="right", padx=(5, 10))

        # Frame para agrupar botones
        btn_frame = tk.Frame(frame, bg="#f7f7f7")
        btn_frame.pack(fill="x", pady=(10, 10))

        ttk.Button(btn_frame, text=btn_reset_text, command=reset_to_defaults).pack(side="left", padx=(10, 5))
        ttk.Button(btn_frame, text=btn_save_text, command=save_and_close).pack(side="right", padx=(5, 10))

        return frame

    def _fill_fields(self, parent, config_dict):
        for key, item in config_dict.items():
            label_text = item.get("variable_display_name", {}).get(self.get_lang(), key)
            tooltip = item.get("tooltip", {}).get(self.get_lang(), "")
            value = item.get("value")
            #print(f"Filling field {key} with value: {value}")
            if value is None:
                value = item.get("default")
                item["value"] = value

            ftype = item.get("type")
            options = item.get("options", [])

            container = tk.Frame(parent, bg="#f7f7f7")
            container.pack(fill="x", padx=10, pady=4)

            label = tk.Label(container, text=label_text + ":", bg="#f7f7f7", font=scaled_font(TEXT_SIZE))
            label.pack(side="left", padx=(0, 10))

            if ftype == bool:
                var = tk.BooleanVar(value=value)
                cb = ttk.Checkbutton(container, variable=var)
                cb.pack(side="left")
                cb.config(command=lambda v=var, i=item: i.update({"value": v.get()}))
                #self.create_tooltip(cb, tooltip)
                self.create_tooltip(cb, tooltip)

            elif ftype == str and options:
                var = tk.StringVar(value=value)
                combo = ttk.Combobox(container, textvariable=var, values=options, state="readonly", width=15)
                combo.pack(side="left")
                combo.bind("<<ComboboxSelected>>", lambda e, v=var, i=item: i.update({"value": v.get()}))
                self.create_tooltip(combo, tooltip)

            elif ftype == "color":
                var = tk.StringVar(value=value or "#000000")

                color_frame = tk.Frame(container, bg="#f7f7f7")
                color_frame.pack(side="left")

                # Preview del color
                preview = tk.Canvas(color_frame, width=22, height=22, bg=var.get(), highlightthickness=1, highlightbackground="#aaa")
                preview.pack(side="left", padx=(0, 5))

                # Entry para mostrar código de color
                color_code = tk.Entry(color_frame, textvariable=var, width=8, justify="center", state="readonly", readonlybackground="#f0f0f0")
                color_code.pack(side="left", padx=(0, 5))

                # Traducciones del texto del botón
                btn_texts = {
                    "es": "Seleccionar",
                    "en": "Select",
                    "eu": "Hautatu"
                }

                btn_text = btn_texts.get(self.get_lang(), "Select")

                # Botón para abrir color picker
                def pick_color(v=var, p=preview, i=item):
                    selected = colorchooser.askcolor(color=v.get(), title=btn_text)
                    if selected[1]:
                        v.set(selected[1])
                        i["value"] = selected[1]
                        p.config(bg=selected[1])

                btn = ttk.Button(color_frame, text=btn_text, command=pick_color, width=10)
                btn.pack(side="left")

                self.create_tooltip(btn, tooltip)

            elif ftype == list and isinstance(value, list) and len(value) == 2:
                var1 = tk.StringVar(value=str(value[0]))
                var2 = tk.StringVar(value=str(value[1]))

                entry1 = ttk.Entry(container, textvariable=var1, width=8)
                entry1.pack(side="left", padx=(0, 4))
                entry2 = ttk.Entry(container, textvariable=var2, width=8)
                entry2.pack(side="left", padx=(0, 4))

                def commit_list(event=None):
                    try:
                        v1 = float(var1.get())
                        v2 = float(var2.get())
                        item["value"] = [v1, v2]
                    except ValueError:
                        pass  # No actualices si hay valores no válidos

                entry1.bind("<FocusOut>", commit_list)
                entry1.bind("<Return>", commit_list)
                entry2.bind("<FocusOut>", commit_list)
                entry2.bind("<Return>", commit_list)

                self.create_tooltip(entry1, tooltip)
                self.create_tooltip(entry2, tooltip)

            elif ftype in (int, float, str):
                var = tk.StringVar(value=str(value))
                entry = ttk.Entry(container, textvariable=var, width=15)
                entry.pack(side="left")

                def commit(event=None, v=var, i=item, typ=ftype):
                    val = v.get()
                    try:
                        if typ == int:
                            val = int(val)
                        elif typ == float:
                            val = float(val)
                    except ValueError:
                        pass
                    i["value"] = val

                entry.bind("<FocusOut>", commit)
                entry.bind("<Return>", commit)
                self.create_tooltip(entry, tooltip)

    def _update_module_selected_flag(self):
        """
        Actualiza el flag 'selected' del módulo si al menos uno de sus tests está seleccionado.
        """
        any_selected = any(
            test["selected"]
            for test in self.module_data.get("tests", {}).values()
            if test.get("enabled", True)
        )
        self.module_data["selected"] = any_selected

    def refresh_language(self):
        """Re-label module title, tests and button after language change."""
        # Title
        self.title_label.config(text=self._module_title())
        # Tests
        for item in self.test_widgets:
            test_key = item["key"]
            test_data = self.module_data["tests"][test_key]
            name = test_data.get("name", {}).get(self.get_lang(), test_key)
            item["cb"].config(text=name)
            # Re-attach tooltip with new language
            new_tip = test_data.get("tooltip", {}).get(self.get_lang(), "")
            self.create_tooltip(item["cb"], new_tip)
        # Button
        self.advanced_btn.config(text=self._advanced_text())

class AdvancedOptionsPanel:
    """
    Creates a dynamic panel for advanced_config items.
    - Uses multi-language support from general_config["language"].
    - Organizes items into multiple columns.
    - Supports bool, str with options (combobox), and int/float/free entry.
    """
    def __init__(self, parent, config_dict, get_current_language, tooltip_factory, num_columns=3, fill_parent=False):
        self.parent = parent
        self.config = config_dict
        self.get_lang = get_current_language  # function returning "es", "en", or "eu"
        self.create_tooltip = tooltip_factory
        self.num_columns = num_columns
        self.fill_parent = fill_parent        # True: take the whole height of the parent (main window row)
        self.vars = {}  # key -> tk.Variable
        self.widgets = {}               # key -> widget enabled/disabled by _update_states
        self.peripherals_status = {}    # last result of the peripherals panel (set_peripherals)

        self.BG = "#f7f7f7"
        self.FONT_TITLE = scaled_font(12, "bold")

        self._build()

    def _vname(self, key, item):
        lang = self.get_lang()
        return item.get("variable_display_name", {}).get(lang) or key.replace("_", " ").capitalize()

    def _tooltip(self, item):
        lang = self.get_lang()
        return item.get("tooltip", {}).get(lang, "")

    def _build(self):
        # Clear old widgets
        for child in self.parent.winfo_children():
            child.destroy()

        self.frame = tk.Frame(self.parent, background=self.BG, highlightbackground=BASE_COLOR, highlightthickness=1)
        if self.fill_parent:
            self.frame.pack(fill="both", expand=True, padx=10, pady=5)
        else:
            self.frame.pack(fill="x", padx=10, pady=5)

        # Banner del panel
        header = tk.Label(
            self.frame,
            text="ADVANCED OPTIONS",
            font=scaled_font(PANEL_TITLE_SIZE, "bold"),
            bg=BASE_COLOR,
            fg="white",
            anchor="center",
            padx=10,
            pady=6
        )
        header.pack(fill="x")

        # Subcontenedor para columnas
        cols_frame = tk.Frame(self.frame, background=self.BG)
        cols_frame.pack(fill="x", padx=10, pady=(4, 2))   # tight: the last row must fit on 200 % screens

        # Crear columnas horizontales (con pack left)
        self.columns = []
        for i in range(self.num_columns):
            col = tk.Frame(cols_frame, background=self.BG)
            col.pack(side="left", expand=True, fill="both", padx=5)
            self.columns.append(col)

        # Distribute items into columns (items drawn inside another item's row do not count)
        keys = [k for k in self.config if not self.config[k].get("inline_with")]
        per_column = (len(keys) + self.num_columns - 1) // self.num_columns

        self.widgets = {}
        for idx, key in enumerate(keys):
            col_idx = idx // per_column
            col = self.columns[col_idx]
            cfg = self.config[key]
            self._create_field(col, key, cfg)
        self._update_states()

    def _create_field(self, parent, key, cfg):
        field_type = cfg.get("type")
        opts = cfg.get("options")
        current_value = cfg.get("value")
        if current_value is None:
            current_value = cfg.get("default")
            cfg["value"] = current_value  # sincroniza


        # Container frame
        block = tk.Frame(parent, background=self.BG)
        block.pack(anchor="w", pady=2, fill="x")

        label_text = self._vname(key, cfg)

        # Add label to left unless bool (where we use inline text)
        if field_type != bool:
            lbl = tk.Label(block, text=label_text + ":", background=self.BG, font=scaled_font(TEXT_SIZE))
            lbl.pack(side="left", padx=(0, 10))

        # ======== BOOL =========
        if field_type == bool:
            var = tk.BooleanVar(value=current_value)
            cb = ttk.Checkbutton(block, text=label_text, variable=var)
            cb.pack(side="left")
            cb.config(command=lambda k=key, v=var: (self._update_value(k, v.get()), self._update_states()))
            self.create_tooltip(cb, self._tooltip(cfg))
            self.vars[key] = var
            self.widgets[key] = cb
            self._update_value(key, var.get())
            # items drawn in this row (e.g. the bias file of the DVS camera)
            for inline_key, inline_cfg in self.config.items():
                if inline_cfg.get("inline_with") == key:
                    self._create_inline(block, inline_key, inline_cfg)
        
        # ======== COLOR PICKER =========
        elif field_type == "color":
            var = tk.StringVar(value=current_value)

            # Contenedor para color + botón
            color_frame = tk.Frame(block, bg=self.BG)
            color_frame.pack(side="left", padx=5)

            # Preview del color
            preview = tk.Canvas(color_frame, width=22, height=22, bg=current_value, highlightthickness=1, highlightbackground="#aaa")
            preview.pack(side="left", padx=(0, 5))

            # Botón para abrir el color picker
            color_btn = ttk.Button(
                color_frame,
                text="Seleccionar",
                command=lambda k=key, v=var, p=preview: self._pick_color(k, v, p),
                width=10
            )
            color_btn.pack(side="left")

            self.create_tooltip(color_btn, self._tooltip(cfg))
            self.vars[key] = var
            self._update_value(key, var.get())

        # ======== COMBOBOX (str with options) =========
        elif field_type == str and opts:
            var = tk.StringVar(value=current_value)
            combo = ttk.Combobox(block, textvariable=var, values=opts, state="readonly", width=15)
            combo.pack(side="left")
            combo.bind("<<ComboboxSelected>>", lambda e, k=key, v=var: self._update_value(k, v.get()))
            self.create_tooltip(combo, self._tooltip(cfg))
            self.vars[key] = var
            self._update_value(key, var.get())

        # ======== TEXT ENTRY (generic str/int/float) =========
        elif field_type in (int, float) or (field_type == str and not opts):
            var = tk.StringVar(value=str(current_value) if current_value is not None else "")
            entry = ttk.Entry(block, textvariable=var, width=15)
            entry.pack(side="left")

            def commit(event=None, k=key, var_ref=var, typ=field_type):
                val = var_ref.get()
                try:
                    if typ == int:
                        val = int(val)
                    elif typ == float:
                        val = float(val)
                except ValueError:
                    pass
                self._update_value(k, val)

            entry.bind("<FocusOut>", commit)
            entry.bind("<Return>", commit)

            self.create_tooltip(entry, self._tooltip(cfg))
            self.vars[key] = var
            self._update_value(key, var.get())

    BIAS_DIALOG_TITLE = {"es": "Archivo de bias de la cámara DVS", "en": "DVS camera bias file",
                         "eu": "DVS kameraren bias fitxategia"}

    def _create_inline(self, block, key, cfg):
        """Button for a file chosen in the row of another item (type 'bias_file')."""
        if cfg.get("type") != "bias_file":
            return
        path = cfg.get("value") or ""
        shown = os.path.basename(path or dvs_recorder.DEFAULT_BIAS_FILE)
        btn = ttk.Button(block, text=f"⚙ {self._vname(key, cfg)}: {shown}",
                         command=lambda k=key: self._choose_bias_file(k))
        btn.pack(side="left", padx=(int(10 * UI_SCALE), 0))
        self.create_tooltip(btn, self._tooltip(cfg) + "\n" + (path or dvs_recorder.DEFAULT_BIAS_FILE))
        self.widgets[key] = btn

    def _choose_bias_file(self, key):
        cfg = self.config[key]
        current = cfg.get("value") or dvs_recorder.DEFAULT_BIAS_FILE
        lang = self.get_lang()
        path = filedialog.askopenfilename(
            parent=self.frame,
            title=self.BIAS_DIALOG_TITLE.get(lang, self.BIAS_DIALOG_TITLE["en"]),
            initialdir=os.path.dirname(current),
            filetypes=[("Bias (*.bias)", "*.bias"), ("*.*", "*.*")])
        if path:
            self._update_value(key, os.path.normpath(path))
            self.refresh_language()     # rebuild: button text and tooltip show the new file

    def set_peripherals(self, status):
        """Peripherals found (PeripheralsPanel): enables the options that need one."""
        self.peripherals_status = dict(status or {})
        self._update_states()

    def _peripheral_ok(self, name):
        return self.peripherals_status.get(name, {}).get("state") == peripherals.STATE_OK

    def _update_states(self):
        """Enable each widget only if its peripheral is detected and, for an item drawn in
        another item's row, only if that item is ticked (and available)."""
        for key, widget in self.widgets.items():
            cfg = self.config.get(key, {})
            enabled = True
            if cfg.get("requires_peripheral"):
                enabled = self._peripheral_ok(cfg["requires_peripheral"])
            owner = cfg.get("inline_with")
            if owner:
                owner_cfg = self.config.get(owner, {})
                enabled = bool(owner_cfg.get("value")) and (
                    not owner_cfg.get("requires_peripheral") or self._peripheral_ok(owner_cfg["requires_peripheral"]))
            try:
                widget.state(["!disabled"] if enabled else ["disabled"])
            except tk.TclError:
                pass

    def _pick_color(self, key, var, preview_widget):
        """Abre el selector de color y actualiza el valor del campo."""
        initial_color = var.get() or "#000000"
        color = colorchooser.askcolor(initialcolor=initial_color, title="Selecciona un color")

        if color[1] is not None:
            hex_color = color[1]
            var.set(hex_color)
            self._update_value(key, hex_color)
            preview_widget.config(bg=hex_color)


    def _update_value(self, key, value):
        if key in self.config:
            self.config[key]["value"] = value

    def refresh_language(self):
        """Refresh labels and tooltips after language change."""
        self.frame.destroy()
        self._build()

class PeripheralsPanel:
    """
    'DETECTED PERIPHERALS' panel (python_scripts/peripherals.py). One row per peripheral
    (button box, eye tracker, eye tracker biometrics, DVS camera, EEG) with a coloured
    dot (green connected, amber partial, red not connected), its name and its state.
    The tooltip of each row says what was found. The devices are checked in a
    background thread every PERIPHERALS_REFRESH_MS and with the refresh button.
    """
    TEXTS = {
        "checking": {"es": "Comprobando…", "en": "Checking…", "eu": "Egiaztatzen…"},
        "refresh": {"es": "↻ Actualizar", "en": "↻ Refresh", "eu": "↻ Eguneratu"},
        "checked": {"es": "Comprobado a las {}", "en": "Checked at {}", "eu": "Egiaztatua: {}"},
    }

    def __init__(self, parent, get_current_language, on_update=None):
        self.parent = parent
        self.get_lang = get_current_language
        self.on_update = on_update or (lambda status: None)   # called with each new result
        self.BG = "#f7f7f7"
        self.status = {}          # last peripherals.detect_all() result
        self.checked_at = None
        self._queue = queue.Queue()
        self._busy = False
        self._alive = True
        self._next_job = None
        self._poll_job = None
        self._tip = None

        self._build()
        self.refresh()
        self._poll()

    def _t(self, key):
        return self.TEXTS[key].get(self.get_lang(), self.TEXTS[key]["en"])

    def _build(self):
        for child in self.parent.winfo_children():
            child.destroy()
        lang = self.get_lang()

        self.frame = tk.Frame(self.parent, background=self.BG, highlightbackground=BASE_COLOR, highlightthickness=1)
        self.frame.pack(fill="both", expand=True, padx=10, pady=5)
        header = tk.Frame(self.frame, bg=BASE_COLOR)
        header.pack(fill="x")
        # refresh button in the header (its tooltip says when the devices were checked)
        self.refresh_btn = tk.Button(header, text="↻", font=scaled_font(PANEL_TITLE_SIZE - 2, "bold"),
                                     bg=BASE_COLOR, fg="white", activebackground="#3b2a8a",
                                     activeforeground="white", relief="flat", bd=0, cursor="hand2",
                                     command=self.refresh)
        self.refresh_btn.pack(side="right", padx=(0, 10))
        self.refresh_btn.bind("<Enter>", lambda e: self._show_tip(self.refresh_btn, None))
        self.refresh_btn.bind("<Leave>", lambda e: self._hide_tip())
        self.refresh_btn.bind("<ButtonPress>", lambda e: self._hide_tip(), add="+")
        tk.Label(
            header,
            text="DETECTED PERIPHERALS",
            font=scaled_font(PANEL_TITLE_SIZE, "bold"),
            bg=BASE_COLOR,
            fg="white",
            anchor="center",
            padx=10,
            pady=6
        ).pack(side="left", fill="x", expand=True)

        body = tk.Frame(self.frame, background=self.BG)
        body.pack(fill="both", expand=True, padx=20, pady=(6, 6))
        body.grid_columnconfigure(1, weight=1)
        d = int(16 * UI_SCALE)
        self.rows = {}
        for i, p in enumerate(peripherals.PERIPHERALS):
            dot = tk.Canvas(body, width=d, height=d, background=self.BG, highlightthickness=0)
            oval = dot.create_oval(1, 1, d - 1, d - 1, fill="#c8c8c8", outline="")
            dot.grid(row=i, column=0, padx=(0, 12), pady=1)
            name = tk.Label(body, text=p["name"].get(lang, p["name"]["en"]), font=scaled_font(TEXT_SIZE, "bold"),
                            background=self.BG, fg=BASE_COLOR, anchor="w")
            name.grid(row=i, column=1, sticky="w")
            state = tk.Label(body, text=self._t("checking"), font=scaled_font(TEXT_SIZE),
                             background=self.BG, fg=BASE_COLOR, anchor="e")
            state.grid(row=i, column=2, sticky="e")
            for w in (dot, name, state):
                w.bind("<Enter>", lambda e, k=p["key"], w=w: self._show_tip(w, k))
                w.bind("<Leave>", lambda e: self._hide_tip())
            self.rows[p["key"]] = (dot, oval, state)
        self._apply()

    def _apply(self):
        """Show self.status (dot colour, state text, time of the check)."""
        lang = self.get_lang()
        for key, (dot, oval, state_lbl) in self.rows.items():
            info = self.status.get(key)
            if info is None:
                continue
            st = info["state"]
            dot.itemconfig(oval, fill=peripherals.STATE_COLORS[st])
            state_lbl.config(text=peripherals.STATE_TEXT[st].get(lang, peripherals.STATE_TEXT[st]["en"]))
        self.refresh_btn.config(text="⋯" if self._busy else "↻")

    def refresh(self):
        """Check the devices again, in a background thread (the Gazepoint check takes ~1 s)."""
        if self._busy or not self._alive:
            return
        self._busy = True
        try:
            self.refresh_btn.config(text="⋯")
        except tk.TclError:
            pass

        def work():
            try:
                result = peripherals.detect_all()
            except Exception as e:  # never break the GUI because of a device check
                print(f"[Peripherals] detection failed: {e}")
                result = None
            self._queue.put(result)

        threading.Thread(target=work, name="peripherals-check", daemon=True).start()

    def _poll(self):
        """Collect the results of the background checks (Tk widgets only from this thread)."""
        if not self._alive:
            return
        try:
            while True:
                result = self._queue.get_nowait()
                self._busy = False
                if result is not None:
                    self.status = result
                    self.checked_at = time.strftime("%H:%M:%S")
                self._apply()
                self.on_update(self.status)
                if self._next_job is not None:
                    self.parent.after_cancel(self._next_job)
                self._next_job = self.parent.after(PERIPHERALS_REFRESH_MS, self.refresh)
        except queue.Empty:
            pass
        except tk.TclError:
            return
        self._poll_job = self.parent.after(200, self._poll)

    def _show_tip(self, widget, key):
        self._hide_tip()
        if key is None:       # refresh button
            text = self._t("refresh")
            if self.checked_at:
                text += "\n" + self._t("checked").format(self.checked_at)
        else:
            info = self.status.get(key)
            text = info["detail"].get(self.get_lang(), info["detail"]["en"]) if info else self._t("checking")
        tip = tk.Toplevel(widget)
        tip.withdraw()
        tip.wm_overrideredirect(True)
        tip.config(bg="#ffffe0")
        tk.Label(tip, text=text, bg="#ffffe0", justify="left", wraplength=int(320 * UI_SCALE),
                 font=scaled_font(TOOLTIP_SIZE, "bold", family="tahoma"), padx=6, pady=5).pack()
        place_tooltip(tip, widget)   # next to the widget, never on top of it
        tip.deiconify()
        self._tip = tip

    def _hide_tip(self):
        if self._tip is not None:
            try:
                self._tip.destroy()
            except tk.TclError:
                pass
            self._tip = None

    def stop(self):
        """Stop the periodic checks (called when the GUI closes)."""
        self._alive = False
        self._hide_tip()
        for job in (self._next_job, self._poll_job):
            if job is not None:
                try:
                    self.parent.after_cancel(job)
                except tk.TclError:
                    pass

    def refresh_language(self):
        self._build()

class ModuleAdvancedWindow:
    def __init__(self, parent, module_data, get_current_language, tooltip_factory):
        self.parent = parent
        self.module_data = module_data
        self.lang_fn = get_current_language
        self.tooltip_factory = tooltip_factory

        # Crear ventana emergente
        self.top = tk.Toplevel(self.parent)
        self.top.title(self._module_title())
        self.top.geometry("600x480")
        self.top.grab_set()

        self._build()


    def _module_title(self):
        return self.module_data.get("name", {}).get(self.lang_fn(), "Module")


    def _tooltip(self, item):
        return item.get("tooltip", {}).get(self.get_lang(), "")

    def _vname(self, key, item):
        return item.get("variable_display_name", {}).get(self.get_lang(), key.replace("_", " ").capitalize())
    
    def _tab_label(self, key):
        return {
            "es": "Configuración general",
            "en": "General settings",
            "eu": "Ezarpen orokorrak"
        }.get(self.lang_fn(), "Settings")

    def _group_label(self, key):
        labels = {
            "grating": {
                "es": "Estímulo Gabor",
                "en": "Gabor stimulus",
                "eu": "Gabor estimulu"
            },
            "noise": {
                "es": "Ruido visual",
                "en": "Visual noise",
                "eu": "Zarata bisuala"
            },
            "experiment_params": {
                "es": "Parámetros del experimento",
                "en": "Experiment parameters",
                "eu": "Esperimentuaren parametroak"
            },
            "staircase_test": {
                "es": "Test de umbral",
                "en": "Threshold test",
                "eu": "Atalase proba"
            }
        }
        return labels.get(key, {}).get(self.lang_fn(), key.replace("_", " ").capitalize())


    def _build(self):
        self.notebook = ttk.Notebook(self.top)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)

        # === Pestaña de configuración general del módulo ===
        if "config" in self.module_data:
            module_cfg = self.module_data["config"]
            frame = self._create_config_frame(module_cfg)
            self.notebook.add(frame, text=self._tab_label("module_config"))

        # === Pestañas por test con configuración ===
        tests = self.module_data.get("tests", {})
        for test_key, test_data in tests.items():
            if "config" in test_data:
                test_cfg = test_data["config"]
                frame = self._create_config_frame(test_cfg)
                test_name = test_data.get("name", {}).get(self.lang_fn(), test_key)
                self.notebook.add(frame, text=test_name)


    def _create_config_frame(self, config_dict):
        frame = tk.Frame(self.notebook, background="#f7f7f7")

        # Detectar si es un diccionario plano (campo único con "type") o agrupado
        is_flat = all("type" in field for field in config_dict.values())

        if is_flat:
            # Diccionario plano → meter en una sola columna
            panel = AdvancedOptionsPanel(
                parent=frame,
                config_dict=config_dict,
                get_current_language=self.lang_fn,
                tooltip_factory=self.tooltip_factory,
                num_columns=2
            )
        else:
            # Diccionario agrupado por secciones → crear subpaneles por grupo
            row = 0
            for group_name, group_fields in config_dict.items():
                subframe = tk.LabelFrame(
                    frame,
                    text=self._group_label(group_name),
                    font=scaled_font(TEXT_SIZE, "bold"),
                    relief="groove",
                    bd=2,
                    labelanchor="n",
                    background="#f7f7f7"
                )
                subframe.grid(row=row, column=0, sticky="nsew", padx=10, pady=6)
                row += 1
                AdvancedOptionsPanel(
                    parent=subframe,
                    config_dict=group_fields,
                    get_current_language=self.lang_fn,
                    tooltip_factory=self.tooltip_factory,
                    num_columns=2
                )
        return frame

    def _update(self, var, cfg, key, value=None):
        val = var.get() if value is None else value
        cfg["value"] = val

class ProtocolOrderWindow:
    """Window "Orden de las pruebas": order of the selected tests, kept in
    general_config["protocol_order"] (steps of gui_config_manager.PROTOCOL_STEPS) and saved
    with the protocol.

    The selected tests are shown grouped by module. A module moves with all its tests and a
    test moves only inside its module, so the steps of a module stay together. Drag with the
    mouse or use the arrows. Tests that are not selected keep their place in the full order
    and come back there if they are selected later. Nothing changes until OK."""
    TEXTS = {
        "title": {"es": "Orden de las pruebas", "en": "Test order", "eu": "Proben ordena"},
        "hint": {
            "es": "Arrastra con el ratón o usa las flechas. Un módulo se mueve con todas sus pruebas "
                  "y cada prueba se mueve dentro de su módulo. Solo aparecen las pruebas seleccionadas.",
            "en": "Drag with the mouse or use the arrows. A module moves with all its tests and each "
                  "test moves within its module. Only the selected tests are shown.",
            "eu": "Arrastatu saguarekin edo erabili geziak. Modulu bat bere proba guztiekin mugitzen da, "
                  "eta proba bakoitza bere moduluaren barruan. Hautatutako probak bakarrik agertzen dira."},
        "up": {"es": "▲ Subir", "en": "▲ Up", "eu": "▲ Igo"},
        "down": {"es": "▼ Bajar", "en": "▼ Down", "eu": "▼ Jaitsi"},
        "default": {"es": "Orden por defecto", "en": "Default order", "eu": "Ordena lehenetsia"},
        "cancel": {"es": "Cancelar", "en": "Cancel", "eu": "Utzi"},
        "ok": {"es": "Aceptar", "en": "OK", "eu": "Ados"},
        "empty": {"es": "No hay pruebas seleccionadas.", "en": "No tests selected.",
                  "eu": "Ez dago probarik hautatuta."},
        "warning": {
            "es": "⚠ «{pre}» va después de: {tests}. Esas pruebas usarán los umbrales de una visita "
                  "anterior o los valores estándar.",
            "en": "⚠ \"{pre}\" comes after: {tests}. Those tests will use the thresholds of a previous "
                  "visit or the standard values.",
            "eu": "⚠ «{pre}» hauen ondoren dago: {tests}. Proba horiek aurreko bisita bateko atalaseak "
                  "edo balio estandarrak erabiliko dituzte."},
        "semantic_note": {
            "es": "El tutorial de estímulos semánticos se hace automáticamente justo antes del primer "
                  "bloque semántico.",
            "en": "The semantic stimuli tutorial runs automatically just before the first semantic block.",
            "eu": "Estimulu semantikoen tutoriala automatikoki egiten da lehen bloke semantikoaren aurretik."},
        "run_question": {"es": "¿Empezar de todos modos?", "en": "Start anyway?", "eu": "Hala ere hasi?"},
    }
    BG = "#f7f7f7"

    def __init__(self, root, general_config, modules, get_lang):
        self.root = root
        self.general_config = general_config
        self.modules = modules
        self.get_lang = get_lang
        # full order (all steps); the window shows only the selected ones
        self.order = gui_config_manager.normalize_protocol_order(general_config["protocol_order"]["value"])
        self._drag = None
        self._build()

    # ---------------------------------------------------------------- texts
    @classmethod
    def text(cls, key, lang):
        return cls.TEXTS[key].get(lang, cls.TEXTS[key]["en"])

    @staticmethod
    def test_name(step, modules, lang):
        mk, tk_ = gui_config_manager.PROTOCOL_STEPS[step]
        return modules[mk]["tests"][tk_].get("name", {}).get(lang, step)

    @classmethod
    def warning_text(cls, order, modules, lang):
        """Pre-test rule: '' if the selected pre-test runs before every block that needs it."""
        bad = gui_config_manager.pretest_order_warning(order, modules)
        if not bad:
            return ""
        return cls.text("warning", lang).format(
            pre=cls.test_name(gui_config_manager.PRETEST_STEP, modules, lang),
            tests=", ".join(cls.test_name(s, modules, lang) for s in bad))

    def _t(self, key):
        return self.text(key, self.get_lang())

    def _name(self, step):
        return self.test_name(step, self.modules, self.get_lang())

    # ---------------------------------------------------------------- window
    def _build(self):
        w = self.win = tk.Toplevel(self.root)
        w.title(self._t("title"))
        w.transient(self.root)
        w.configure(bg=self.BG)
        pad = int(10 * UI_SCALE)
        wrap = int(640 * UI_SCALE)

        tk.Label(w, text=self._t("title").upper(), bg=BASE_COLOR, fg="white",
                 font=scaled_font(PANEL_TITLE_SIZE, "bold"), pady=6).pack(fill="x")
        tk.Label(w, text=self._t("hint"), bg=self.BG, font=scaled_font(TEXT_SIZE), justify="left",
                 anchor="w", wraplength=wrap).pack(fill="x", padx=pad, pady=(pad, 4))

        body = tk.Frame(w, bg=self.BG)
        body.pack(fill="both", expand=True, padx=pad)
        font, bold = scaled_font(12), scaled_font(12, "bold")
        style = ttk.Style()
        style.configure("Order.Treeview", font=font,
                        rowheight=int(tkfont.Font(font=font).metrics("linespace") * 1.6))
        n_rows = sum(1 for s in self.order if gui_config_manager.step_selected(s, self.modules))
        n_rows += len({gui_config_manager.step_module(s) for s in self.order
                       if gui_config_manager.step_selected(s, self.modules)})
        self.tree = ttk.Treeview(body, show="tree", selectmode="browse", style="Order.Treeview",
                                 height=min(max(n_rows, 3), 18))
        # wide enough for the longest test or module name in this language
        f_regular, f_bold = tkfont.Font(font=font), tkfont.Font(font=bold)
        widest = max([f_regular.measure(f"00.  {self._name(s)}") for s in self.order
                      if gui_config_manager.step_selected(s, self.modules)]
                     + [f_bold.measure(m.get("name", {}).get(self.get_lang(), "")) for m in self.modules.values()])
        self.tree.column("#0", width=max(int(480 * UI_SCALE), widest + int(70 * UI_SCALE)), stretch=True)
        self.tree.tag_configure("module", font=bold, background="#e8e6f4", foreground=BASE_COLOR)
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<ButtonPress-1>", self._on_press, add="+")
        self.tree.bind("<B1-Motion>", self._on_motion, add="+")
        self.tree.bind("<ButtonRelease-1>", self._on_release, add="+")
        self.tree.bind("<<TreeviewClose>>", lambda e: self.win.after_idle(self._open_all))

        side = tk.Frame(body, bg=self.BG)
        side.pack(side="left", fill="y", padx=(pad, 0))
        tk.Button(side, text=self._t("up"), font=bold, width=10,
                  command=lambda: self._move(-1)).pack(fill="x", pady=2)
        tk.Button(side, text=self._t("down"), font=bold, width=10,
                  command=lambda: self._move(1)).pack(fill="x", pady=2)
        tk.Button(side, text=self._t("default"), font=scaled_font(TEXT_SIZE),
                  command=self._reset).pack(fill="x", pady=(pad, 2))

        self.warning = tk.Label(w, text="", fg="#c0392b", bg=self.BG, font=scaled_font(TEXT_SIZE, "bold"),
                                justify="left", anchor="w", wraplength=wrap)
        self.warning.pack(fill="x", padx=pad, pady=(6, 0))
        self.note = tk.Label(w, text="", fg="#555555", bg=self.BG, font=scaled_font(TOOLTIP_SIZE),
                             justify="left", anchor="w", wraplength=wrap)
        self.note.pack(fill="x", padx=pad)

        buttons = tk.Frame(w, bg=self.BG)
        buttons.pack(fill="x", padx=pad, pady=pad)
        tk.Button(buttons, text=self._t("ok"), bg="#27ae60", fg="white", activebackground="#2ecc71",
                  font=bold, width=10, command=self._accept).pack(side="right")
        tk.Button(buttons, text=self._t("cancel"), font=font, width=10,
                  command=self._close).pack(side="right", padx=(0, pad))
        w.protocol("WM_DELETE_WINDOW", self._close)

        self._fill(self.order)
        w.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - w.winfo_reqwidth()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - w.winfo_reqheight()) // 3
        w.geometry(f"+{max(0, x)}+{max(0, y)}")
        w.grab_set()
        w.focus_set()

    def _fill(self, order):
        self.tree.delete(*self.tree.get_children(""))
        for step in order:
            if not gui_config_manager.step_selected(step, self.modules):
                continue
            mk = gui_config_manager.step_module(step)
            if not self.tree.exists(mk):
                self.tree.insert("", "end", iid=mk, open=True, tags=("module",),
                                 text=self.modules[mk].get("name", {}).get(self.get_lang(), mk))
            self.tree.insert(mk, "end", iid=step, text=self._name(step))
        self._refresh()

    def _open_all(self):
        for mk in self.tree.get_children(""):
            self.tree.item(mk, open=True)

    def _refresh(self):
        """Number the tests in running order and update the warning and the notes."""
        n = 0
        for mk in self.tree.get_children(""):
            for step in self.tree.get_children(mk):
                n += 1
                self.tree.item(step, text=f"{n}.  {self._name(step)}")
        self.warning.config(text=self.warning_text(self._collect(), self.modules, self.get_lang()))
        notes = []
        if n == 0:
            notes.append(self._t("empty"))
        tutorial = self.general_config["test_tutorial"]
        tutorial_on = tutorial["value"] if tutorial.get("value") is not None else tutorial.get("default")
        if tutorial_on and any(self.tree.exists(s) for s in gui_config_manager.SEMANTIC_STEPS):
            notes.append(self._t("semantic_note"))
        self.note.config(text="\n".join(notes))

    def _collect(self):
        """Full order from the window: the shown modules and tests take, in their new order,
        the places they had in the full order; the others do not move."""
        def merge(full, shown_new):
            shown, it = set(shown_new), iter(shown_new)
            return [next(it) if x in shown else x for x in full]

        module_order = merge(list(dict.fromkeys(gui_config_manager.step_module(s) for s in self.order)),
                             list(self.tree.get_children("")))
        result = []
        for mk in module_order:
            steps = [s for s in self.order if gui_config_manager.step_module(s) == mk]
            if self.tree.exists(mk):
                steps = merge(steps, list(self.tree.get_children(mk)))
            result += steps
        return result

    # ---------------------------------------------------------------- moving
    def _move(self, delta):
        sel = self.tree.selection()
        if not sel:
            return
        item = sel[0]
        parent = self.tree.parent(item)
        j = self.tree.index(item) + delta
        if 0 <= j < len(self.tree.get_children(parent)):
            self.tree.move(item, parent, j)
            self.tree.see(item)
            self._refresh()

    def _on_press(self, event):
        self._drag = self.tree.identify_row(event.y) or None

    def _on_motion(self, event):
        item = self._drag
        target = self.tree.identify_row(event.y)
        if not item or not target or target == item:
            return
        parent = self.tree.parent(item)
        if parent == "":                                   # a module: among the modules
            target_module = target if self.tree.parent(target) == "" else self.tree.parent(target)
            if target_module == item:
                return
            self.tree.move(item, "", self.tree.index(target_module))
        elif self.tree.parent(target) == parent:           # a test: inside its module
            self.tree.move(item, parent, self.tree.index(target))
        else:
            return
        self.tree.selection_set(item)
        self._refresh()

    def _on_release(self, event):
        self._drag = None

    def _reset(self):
        self.order = list(gui_config_manager.DEFAULT_PROTOCOL_ORDER)
        self._fill(self.order)

    # ---------------------------------------------------------------- closing
    def _accept(self):
        order = gui_config_manager.normalize_protocol_order(self._collect())
        warning = self.warning_text(order, self.modules, self.get_lang())
        if warning:
            messagebox.showwarning(self._t("title"), warning, parent=self.win)
        self.general_config["protocol_order"]["value"] = order
        print("Protocol order:", " > ".join(gui_config_manager.selected_protocol_steps(order, self.modules)))
        self._close()

    def _close(self):
        self.win.grab_release()
        self.win.destroy()


class BegibraintoolGUI:
    def __init__(self):

        #from python_scripts import gui_config_manager
        self.gui_config_manager = gui_config_manager
        self.general_config = gui_config_manager.general_config
        self.advanced_config = gui_config_manager.advanced_config
        self.modules = gui_config_manager.modules

        # Last protocol used, if it was saved with the advanced option "Load last protocol at
        # start" ticked (gui_config_manager.CONFIG_FILE): applied before building the panels.
        self.last_protocol = gui_config_manager.load_last_protocol()
        if self.last_protocol:
            self._apply_protocol(self.last_protocol)
            print("Last protocol loaded:", gui_config_manager.CONFIG_FILE,
                  "| saved", self.last_protocol.get("saved_at", "?"))

        # Monitors: per-monitor DPI awareness BEFORE measuring them and before creating the
        # Tk window, so the GUI lists the native resolutions (screen_selection.py).
        global UI_SCALE
        screen_selection.make_dpi_aware()
        self.screens = screen_selection.detect_screens()
        self.screen_selection = screen_selection.default_selection(
            self.screens, screen_selection.load_selection(SCREEN_SELECTION_FILE))
        self.peripherals_status = {}
        self._finished = False

        self.root = tk.Tk()
        title = "Begibraintool Configuration"
        if self.last_protocol:
            lang = self.general_config["language"]["value"] or self.general_config["language"]["default"]
            loaded = {"es": "último protocolo cargado", "en": "last protocol loaded",
                      "eu": "azken protokoloa kargatuta"}.get(lang, "last protocol loaded")
            title += f"  -  {loaded} ({self.last_protocol.get('saved_at', '?')})"
        self.root.title(title)
        UI_SCALE = max(1.0, self.root.winfo_fpixels("1i") / 96.0)

        # Calculate screen size and apply ratios
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        win_w = int(screen_w * WINDOW_WIDTH_RATIO)
        win_h = int(screen_h * WINDOW_HEIGHT_RATIO)

        # Center window
        x = (screen_w - win_w) // 2
        y = max(0, (screen_h - win_h) // 2 - int(30 * UI_SCALE))  # minus the title bar: keep the taskbar visible
        self.root.geometry(f"{win_w}x{win_h}+{x}+{y}")

        # Recalculate font scale based on screen width
        if screen_w >= 3840:    # 4K screen
            FONT_SCALE = 1.6
        elif screen_w >= 2560:  # WQHD
            FONT_SCALE = 1.3
        elif screen_w >= 1920:  # Full HD
            FONT_SCALE = 1.1
        else:
            FONT_SCALE = 1.0

        # FONTS AND STYLE

        style = ttk.Style()
        #style.theme_use("default")  # Usa el tema por defecto, o cambia según tu necesidad

        style.configure("TLabel",       font=scaled_font(11))
        style.configure("TButton",      font=scaled_font(12))
        style.configure("TRadiobutton", font=scaled_font(11))
        style.configure("TCheckbutton", font=scaled_font(11))
        style.configure("TCombobox",    font=scaled_font(11))
        style.configure("TEntry",       font=scaled_font(11))

        # (Opcional: para estados seleccionados, etc.)
        # style.map("TCheckbutton",
        #     foreground=[("active", "black"), ("selected", "black")],
        #     background=[("active", "white"), ("selected", "white")]
        #         )
        
        self._build_layout(win_w, win_h)

    
    def _on_run_clicked(self, config_values):
            # pre-test rule of the test order: a warning, the operator decides
            lang = self.general_config["language"]["value"] or self.general_config["language"]["default"]
            warning = ProtocolOrderWindow.warning_text(self.general_config["protocol_order"]["value"],
                                                       self.modules, lang)
            if warning and not messagebox.askokcancel(
                    ProtocolOrderWindow.text("title", lang),
                    warning + "\n\n" + ProtocolOrderWindow.text("run_question", lang), parent=self.root):
                return
            # DVS recording ticked: camera detected and free, bias file found
            problem = self._dvs_problem(lang)
            if problem and not messagebox.askokcancel(
                    self.DVS_TEXTS["title"][lang],
                    problem + "\n\n" + ProtocolOrderWindow.text("run_question", lang), parent=self.root):
                return
            self._finish()
            self.root.quit()
            self.root.destroy()

    DVS_TEXTS = {
        "title": {"es": "Cámara DVS", "en": "DVS camera", "eu": "DVS kamera"},
        "missing": {"es": "La cámara DVS no está detectada: la sesión se grabará sin DVS.",
                    "en": "The DVS camera is not detected: the session will be recorded without DVS.",
                    "eu": "DVS kamera ez da detektatu: saioa DVSrik gabe grabatuko da."},
        "studio": {"es": "Metavision Studio está abierto y ocupa la cámara. Ciérralo antes de empezar "
                         "o la sesión se grabará sin DVS.",
                   "en": "Metavision Studio is open and holds the camera. Close it before starting or "
                         "the session will be recorded without DVS.",
                   "eu": "Metavision Studio irekita dago eta kamera erabiltzen ari da. Itxi hasi aurretik."},
        "bias": {"es": "No se encuentra el archivo de bias {}: se usará config_data/biases.bias.",
                 "en": "Bias file {} not found: config_data/biases.bias will be used.",
                 "eu": "Ez da {} bias fitxategia aurkitu: config_data/biases.bias erabiliko da."},
        "no_bias": {"es": "No se encuentra config_data/biases.bias: la cámara grabará con sus bias por defecto.",
                    "en": "config_data/biases.bias not found: the camera will record with its default biases.",
                    "eu": "Ez da config_data/biases.bias aurkitu: kamerak bere bias lehenetsiak erabiliko ditu."},
    }

    def _dvs_problem(self, lang):
        """Why the ticked DVS recording would not go as chosen ('' if all is fine)."""
        if not self.advanced_config.get("dvs_recording", {}).get("value"):
            return ""
        T = self.DVS_TEXTS
        if self.peripherals_panel.status.get("dvs_camera", {}).get("state") != peripherals.STATE_OK:
            return T["missing"][lang]
        if dvs_recorder.metavision_studio_running():
            return T["studio"][lang]
        chosen = self.advanced_config.get("dvs_bias_file", {}).get("value") or ""
        if chosen and not os.path.isfile(chosen):
            return T["bias"][lang].format(chosen)
        if not os.path.isfile(dvs_recorder.DEFAULT_BIAS_FILE) and not chosen:
            return T["no_bias"][lang]
        return ""

    def _finish(self):
        """Once, when the GUI closes: remember the screen selection and the protocol used, keep
        the peripherals found."""
        if self._finished:
            return
        self._finished = True
        # the experiment runs with this protocol (Run, or closing the window); it is loaded at
        # the next start only if "Load last protocol at start" is ticked
        gui_config_manager.save_last_protocol(self.general_config, self.advanced_config, self.modules)
        if hasattr(self, "peripherals_panel"):
            self.peripherals_status = dict(self.peripherals_panel.status)
            self.peripherals_panel.stop()
        self.screen_selection = screen_selection.save_selection(SCREEN_SELECTION_FILE, self.screen_selection,
                                                                self.screens)
        print("Screen selection:", self.screen_selection)
        print("Peripherals:", peripherals.summary(self.peripherals_status))

    def _build_layout(self, win_w, win_h):
        # Configure root grid (3x3 like BorderLayout)
        self.root.grid_rowconfigure(0, weight=0)         # north row
        self.root.grid_rowconfigure(1, weight=1)         # center row
        self.root.grid_rowconfigure(2, weight=0)         # south row
        self.root.grid_columnconfigure(0, weight=0)      # west column
        self.root.grid_columnconfigure(1, weight=1)      # center column
        self.root.grid_columnconfigure(2, weight=0)      # east column

        ######################################################
        ##____________ROOT PANEL: BORDER LAYOUT____________###
        ######################################################

        # North
        self.frame_north = tk.Frame(self.root)
        self.debug_frame(self.frame_north, "lightblue")
        self.frame_north.grid(row=0, column=0, columnspan=3, sticky="nsew")

        # South
        self.frame_south = tk.Frame(self.root)
        self.debug_frame(self.frame_south, "lightgreen")
        self.frame_south.grid(row=2, column=0, columnspan=3, sticky="nsew")

        # West
        self.frame_west = tk.Frame(self.root)
        self.debug_frame(self.frame_west, "lightyellow")
        self.frame_west.grid(row=1, column=0, sticky="nsew")

        # East
        self.frame_east = tk.Frame(self.root)
        self.debug_frame(self.frame_east, "lightpink")
        self.frame_east.grid(row=1, column=2, sticky="nsew")

        # Centerself.
        self.frame_center = tk.Frame(self.root)
        self.debug_frame(self.frame_center, "lightgray")
        self.frame_center.grid(row=1, column=1, sticky="nsew")

        # =======================
        # Configure size proportions
        # =======================
        # North and South heights
        # Logo: scaled with the DPI, but at most 14 % of the window height (on a laptop at
        # 200 % it would otherwise take a quarter of the window). Never below LOGO_SIZE.
        logo_scale = max(1.0, min(UI_SCALE, 0.14 * win_h / LOGO_SIZE[1]))
        self.logo_size = (int(LOGO_SIZE[0] * logo_scale), int(LOGO_SIZE[1] * logo_scale))
        # the banner is at least as tall as the logo (+20 px of padding)
        north_h = max(int(win_h * NORTH_RATIO), self.logo_size[1] + 20)
        self.root.grid_rowconfigure(0, minsize=north_h)  
        self.root.grid_rowconfigure(2, minsize=int(win_h * SOUTH_RATIO))  

        # Center frame takes all remaining space, divide it internally
        self.frame_center.grid_rowconfigure(0, weight=1)
        self.frame_center.grid_rowconfigure(1, weight=1)
        self.frame_center.grid_rowconfigure(2, weight=1)

        # Explicit heights inside center frame: set by _size_center_rows() once the banner
        # exists, from its real height
        self.frame_center.grid_columnconfigure(0, weight=1)

        # =======================
        # Inner frames in center
        # =======================
        self.frame_center_top = tk.Frame(self.frame_center)
        self.debug_frame(self.frame_center_top, "orange")
        self.frame_center_top.grid(row=0, column=0, sticky="nsew")

        ######################################################
        ##____________CENTER PANEL: BORDER LAYOUT____________###
        ######################################################
        # frame_center_middle es el panel de módulos
        #
        self.frame_center_middle = tk.Frame(self.frame_center)
        self.debug_frame(self.frame_center_middle, "violet")
        self.frame_center_middle.grid(row=1, column=0, sticky="nsew")

        self.frame_center_bottom = tk.Frame(self.frame_center)
        self.debug_frame(self.frame_center_bottom, "cyan")
        self.frame_center_bottom.grid(row=2, column=0, sticky="nsew")

        # =======================
        # Divide middle frame into three columns (modules)
        # =======================
        self.frame_center_middle.grid_columnconfigure(0, weight=1, uniform="module")
        self.frame_center_middle.grid_columnconfigure(1, weight=1, uniform="module")
        self.frame_center_middle.grid_columnconfigure(2, weight=1, uniform="module")
        self.frame_center_middle.grid_rowconfigure(0, weight=1)

        # Module frames
        module1_frame = tk.Frame(
            self.frame_center_middle,
            #relief="groove",  # borde
            #bd=2,              # grosor del borde
            highlightbackground=BASE_COLOR,
            highlightthickness=1
        )
        self.debug_frame(module1_frame, "salmon")  # solo colorea si DEBUG_LAYOUT = True
        module1_frame.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)

        module2_frame = tk.Frame(
            self.frame_center_middle,
            # relief="groove",
            # bd=2
            highlightbackground=BASE_COLOR,
            highlightthickness=1
        )
        self.debug_frame(module2_frame, "khaki")
        module2_frame.grid(row=0, column=1, sticky="nsew", padx=5, pady=5)

        module3_frame = tk.Frame(
            self.frame_center_middle,
            # relief="groove",
            # bd=2
            highlightbackground=BASE_COLOR,
            highlightthickness=1
        )
        self.debug_frame(module3_frame, "lightseagreen")
        module3_frame.grid(row=0, column=2, sticky="nsew", padx=5, pady=5)


        self.banner = TopBanner(
            parent=self.frame_north,
            logo_path=resolve_src_path(os.path.join("images", "logo_BBT_no_bg.png")),
            title_text="BEGIBRAINTOOL",
            bg=BANNER_BG,
            fg=TITLE_FG,
            logo_size=self.logo_size,
            on_run=lambda: self._on_run_clicked(self._snapshot_general_config()),
            get_time_estimate=lambda: self.compute_estimated_time(self.modules)
        )

        self.general_panel = GeneralConfigPanel(
            parent=self.frame_center_top,
            general_config_dict=self.general_config,
            tooltip_factory=self.create_tooltip,
            on_run=self._on_run_clicked,
            on_load=self.load_configuration_from_file,
            compute_time_fn=self.compute_estimated_time,
            on_language_change=self.refresh_all_language,
            screens=self.screens,
            screen_selection_dict=self.screen_selection,
            on_order=self.open_protocol_order,
            on_time=lambda minutes: self.banner.set_time(minutes)
        )

        # Bottom row: advanced options (narrower, 2 columns) | detected peripherals
        self.frame_center_bottom.grid_rowconfigure(0, weight=1)
        self.frame_center_bottom.grid_columnconfigure(0, weight=3, uniform="bottom_row")
        self.frame_center_bottom.grid_columnconfigure(1, weight=2, uniform="bottom_row")
        advanced_frame = tk.Frame(self.frame_center_bottom)
        self.debug_frame(advanced_frame, "lightcyan")
        advanced_frame.grid(row=0, column=0, sticky="nsew")
        peripherals_frame = tk.Frame(self.frame_center_bottom)
        self.debug_frame(peripherals_frame, "lavender")
        peripherals_frame.grid(row=0, column=1, sticky="nsew")

        # Advanced options panel (bottom left)
        self.advanced_panel = AdvancedOptionsPanel(
            parent=advanced_frame,
            config_dict=self.advanced_config,
            get_current_language=lambda: self.general_config["language"]["value"] or self.general_config["language"]["default"],
            tooltip_factory=self.create_tooltip,
            num_columns=2,
            fill_parent=True
        )

        # Detected peripherals panel (bottom right)
        self.peripherals_panel = PeripheralsPanel(
            parent=peripherals_frame,
            get_current_language=lambda: self.general_config["language"]["value"] or self.general_config["language"]["default"],
            on_update=lambda status: self.advanced_panel.set_peripherals(status)
        )

        # Create module panels dynamically
        self.module_panels = []
        lang_fn = lambda: (self.general_config["language"]["value"] or self.general_config["language"]["default"])

        module_frames = [module1_frame, module2_frame, module3_frame]

        for idx, (module_key, module_data) in enumerate(self.modules.items()):
            if idx >= len(module_frames):
                break
            panel = ModuleSelectionPanel(
                parent=module_frames[idx],
                module_key=module_key,
                module_data=module_data,
                get_current_language=lang_fn,
                tooltip_factory=self.create_tooltip,
                on_test_toggle=self.general_panel.update_time
            )

            self.module_panels.append(panel)

        self._size_center_rows(win_h)

    def _size_center_rows(self, win_h):
        """Split the height left by the banner (measured: the title font can make it taller
        than NORTH_RATIO) and the south row among the three centre rows."""
        self.root.update_idletasks()
        north_h = max(int(win_h * NORTH_RATIO), self.frame_north.winfo_reqheight())
        center_total_height = win_h - north_h - int(win_h * SOUTH_RATIO)  # height left after north & south
        self.frame_center.grid_rowconfigure(0, minsize=int(center_total_height * CENTER_TOP_RATIO))
        self.frame_center.grid_rowconfigure(1, minsize=int(center_total_height * CENTER_MIDDLE_RATIO))
        self.frame_center.grid_rowconfigure(2, minsize=int(center_total_height * CENTER_BOTTOM_RATIO))

    def debug_frame(self, frame, color="red"):
        """If DEBUG_LAYOUT is active, add border and background color to the frame."""
        if DEBUG_LAYOUT:
            frame.config(borderwidth=3, relief="solid")
            try:
                frame.config(background=color)
            except tk.TclError:
                print("ttk.Frame does not support background directly, switch to tk.Frame if needed")
                pass

    def create_tooltip(self, widget, text, gif_path=None):
        gif_path = resolve_src_path(gif_path)     # relative to src (or found by name)
        tooltip = None
        gif_frames = []
        gif_label = None
        gif_job = None

        def load_gif(path, screen_width):
            if path in GIF_CACHE:
                return GIF_CACHE[path]
            try:
                original = Image.open(path)
                w, h = original.size
                target_w = int(screen_width * TOOLTIP_GIF_SCALE)
                target_h = int(target_w * h / w)

                frames = [
                    ImageTk.PhotoImage(frame.resize((target_w, target_h), Image.LANCZOS))
                    for frame in ImageSequence.Iterator(original)
                ]
                GIF_CACHE[path] = frames
                return frames
            except Exception as e:
                print(f"[Tooltip GIF] Error cargando '{path}': {e}")
                return []

        pending = None   # after() job that will show the tooltip

        def enter(event):
            nonlocal pending
            if pending is None and tooltip is None:
                pending = widget.after(TOOLTIP_DELAY_MS, show)

        def show():
            nonlocal tooltip, gif_label, gif_frames, gif_job, pending
            pending = None
            if tooltip is not None or not widget.winfo_exists():
                return  # Ya está visible (previene múltiples)

            tooltip = tk.Toplevel(widget)
            tooltip.withdraw()
            tooltip.wm_overrideredirect(True)
            tooltip.config(bg="#ffffe0")

            frame = tk.Frame(tooltip, bg="#ffffe0", padx=6, pady=5)
            frame.pack()

            lbl = tk.Label(frame, text=text, bg="#ffffe0", justify="left",
                        anchor="w", wraplength=int(300 * UI_SCALE),
                        font=scaled_font(TOOLTIP_SIZE, "bold", family="tahoma"))
            lbl.pack(anchor="w")

            if gif_path and SHOW_GIF_TOOLTIPS:
                screen_w = widget.winfo_screenwidth()
                gif_frames = load_gif(gif_path, screen_w)
                if gif_frames:
                    gif_label = tk.Label(frame, bg="#ffffe0")
                    gif_label.pack(anchor="center", pady=(6, 2))

                    def animate(i=0):
                        nonlocal gif_job
                        if not gif_frames:
                            return
                        gif_label.config(image=gif_frames[i])
                        gif_job = gif_label.after(100, animate, (i + 1) % len(gif_frames))

                    animate()

            # Next to the widget, never on top of it (it would take the clicks)
            place_tooltip(tooltip, widget)
            tooltip.deiconify()

        def leave(event):
            nonlocal tooltip, gif_label, gif_job, pending

            if pending is not None:
                widget.after_cancel(pending)
                pending = None
            if tooltip:
                if gif_label and gif_job:
                    gif_label.after_cancel(gif_job)
                    gif_job = None
                tooltip.destroy()
                tooltip = None

        widget.bind("<Enter>", enter)
        widget.bind("<Leave>", leave)
        widget.bind("<ButtonPress>", leave, add="+")   # a click hides it (e.g. before a dialog)

        return None, None  # Ya no devolvemos elementos de UI

    def update_config_values(self, target: dict, source):
        """Merge seguro: respeta la estructura destino.
        - dict+dict -> merge recursivo
        - dict+escalar -> si 'value' en destino, asigna ahí
        - escalar -> ignora (no machacamos estructuras)
        """
        if not isinstance(source, dict):
            return

        def _merge(dst, src):
            for k, sv in src.items():
                if k not in dst:
                    # si quieres, puedes permitir claves nuevas:
                    # dst[k] = copy.deepcopy(sv)
                    continue

                tv = dst[k]

                if isinstance(tv, dict) and isinstance(sv, dict):
                    _merge(tv, sv)

                elif isinstance(tv, dict) and not isinstance(sv, dict):
                    # típico caso: en JSON guardaste sólo el valor
                    if "value" in tv:
                        tv["value"] = sv
                    else:
                        # no hay campo 'value': mejor no romper estructura
                        # dst[k] = tv  # no hacemos nada
                        pass

                else:
                    # ambos escalares, o dst escalar: puedes permitir overwrite
                    dst[k] = sv

        _merge(target, source)

    def _apply_protocol(self, data):
        """Merge a saved protocol (JSON of 'Guardar protocolo') into the three dictionaries."""
        self.update_config_values(self.general_config,  data.get("general_config", {}))
        self.update_config_values(self.advanced_config, data.get("advanced_config", {}))
        self.update_config_values(self.modules,         data.get("modules", {}))
        # test order: old protocols have none (default order); keep it valid
        order = self.general_config["protocol_order"]
        order["value"] = gui_config_manager.normalize_protocol_order(order.get("value"))

    def open_protocol_order(self):
        """Window to order the selected tests (button "Orden de las pruebas")."""
        ProtocolOrderWindow(self.root, self.general_config, self.modules,
                            lambda: self.general_config["language"]["value"]
                            or self.general_config["language"]["default"])

    def load_configuration_from_file(self):
        file_path = filedialog.askopenfilename(
            defaultextension=".json",
            filetypes=[("JSON files", "*.json")],
            title="Cargar protocolo (configuración de la GUI)"
        )
        if not file_path:
            return

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            # 1) merge seguro SOBRE self.*, no sobre gui_config_manager
            self._apply_protocol(data)

            # 2) refrescar UI
            self.general_panel._build()
            self.refresh_all_language()
            self.advanced_panel._build()
            for p in self.module_panels:
                p._build()

            messagebox.showinfo("Éxito", "Protocolo (configuración) cargado correctamente.")

        except Exception as e:
            messagebox.showerror("Error", f"No se pudo cargar el archivo:\n{e}")

    def compute_estimated_time(self,modules_dict):
        """
        Compute total estimated time from selected tests in modules.
        Returns total in minutes (int).
        """
        total = 0
        for module in modules_dict.values():
            for test in module.get("tests", {}).values():
                if test.get("selected", False):
                    total += int(test.get("estimated_time", 0))
        return total

    def refresh_all_language(self):
        for panel in self.module_panels:
            panel.refresh_language()
        self.advanced_panel.refresh_language()
        self.peripherals_panel.refresh_language()

    # def update_config_values(self, target_dict, source_dict):
    #     for key, value in source_dict.items():
    #         if key in target_dict:
    #             if isinstance(target_dict[key], dict) and isinstance(value, dict):
    #                 target_dict[key].update(value)
    #             else:
    #                 target_dict[key] = value
    
    def _snapshot_general_config(self):
        snap = {}
        for k, v in self.general_config.items():
            if isinstance(v, dict):
                snap[k] = v.get("value", v.get("default"))
            else:
                snap[k] = v
        return snap

    def run(self):
        """Lanza el mainloop y devuelve los diccionarios de configuracion.

        The monitor and window mode chosen are in self.screen_selection (remembered in
        config_data/last_screen_selection.json); the peripherals found when the GUI
        closed are in self.peripherals_status."""
        self.root.mainloop()
        self._finish()
        return self.general_config, self.advanced_config, self.modules

############################################################################################################################################################
##____________MAIN WINDOW____________####____________MAIN WINDOW____________####____________MAIN WINDOW____________####____________MAIN WINDOW____________##
############################################################################################################################################################
# gui = BegibraintoolGUI()
# general_config, advanced_config, modules = gui.run()
# print("General config:", general_config)
# print("Advanced config:", advanced_config)
# print("Modules:", modules)
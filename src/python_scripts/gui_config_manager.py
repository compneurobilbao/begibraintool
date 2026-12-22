import json
import os
import time
from tkinter import filedialog, messagebox

# Last protocol used, saved when the GUI closes (advanced option "remember_protocol").
# Next to the module (src/config_data), not relative to the working directory.
CONFIG_FILE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir,
                                            "config_data", "last_protocol_selection.json"))

# =============================================================================
# PROTOCOL ORDER
# =============================================================================
# Steps of the PROTOCOL loop of begiBrainDemo.psyexp (its `protocol_step` column) and the
# GUI test that enables each one: every loop runs only when its test is selected and
# protocol_step is its step. The order is chosen in the GUI ("Orden de las pruebas"),
# saved with the protocol in general_config["protocol_order"] and written for each session
# to <data>_protocol_order.csv, which the PROTOCOL loop reads. The default order is the
# pilot protocol (formerly CSV_protocol_config_files/protocols/protocol_pilot.xlsx).
# Each step appears once (no repetitions) and the steps of a module stay together.
PROTOCOL_STEPS = {
    "M1_PRETEST": ("module_1", "pretest"),
    "M1_BL1_SF": ("module_1", "test_1"),
    "M1_BL2_CONTRAST": ("module_1", "test_3"),
    "M1_BL3_COLOR": ("module_1", "test_2"),
    "M1_BL4_SEMANTIC_SF": ("module_1", "test_4"),
    "M1_BL5_SEMANTIC_CONTRAST": ("module_1", "test_5"),
    "M1_BL6_SEMANTIC_COLOR": ("module_1", "test_6"),
    "M2_RESTING_AND_FIXATION": ("module_2", "test_1"),
    "M2_FFT": ("module_2", "test_2"),
    "M2_SACCADES": ("module_2", "test_3"),
    "M2_SMOOTH_PURSUIT": ("module_2", "test_4"),
    "M2_STATIC_VS": ("module_2", "test_5"),
    "M2_DYNAMIC_VS": ("module_2", "test_6"),
    "M3_PUPILLOMETRY": ("module_3", "test_1"),
    "M3_AFFECTIVE_IMAGES": ("module_3", "test_2"),
}
DEFAULT_PROTOCOL_ORDER = list(PROTOCOL_STEPS)
PRETEST_STEP = "M1_PRETEST"
SEMANTIC_STEPS = ("M1_BL4_SEMANTIC_SF", "M1_BL5_SEMANTIC_CONTRAST", "M1_BL6_SEMANTIC_COLOR")
# blocks that read the participant's thresholds file written by the pre-test
THRESHOLD_STEPS = ("M1_BL1_SF", "M1_BL2_CONTRAST", "M1_BL3_COLOR") + SEMANTIC_STEPS
# not a test: runs just before the first selected semantic block (session_protocol_steps)
SEMANTIC_TUTORIAL_STEP = "M1_TUTORIAL_SEMANTIC"


def step_module(step):
    return PROTOCOL_STEPS[step][0]


def normalize_protocol_order(order):
    """Valid order: every step once and the steps of each module together. Unknown and
    repeated steps are dropped; modules keep the order of their first appearance; missing
    steps go at the end of their module and missing modules at the end, in default order."""
    seen, steps = set(), []
    for s in order or []:
        if s in PROTOCOL_STEPS and s not in seen:
            seen.add(s)
            steps.append(s)
    result = []
    for m in dict.fromkeys(step_module(s) for s in steps + DEFAULT_PROTOCOL_ORDER):
        result += [s for s in steps if step_module(s) == m]
        result += [s for s in DEFAULT_PROTOCOL_ORDER if step_module(s) == m and s not in seen]
    return result


def step_selected(step, mods):
    mk, tk = PROTOCOL_STEPS[step]
    return bool(mods[mk]["tests"][tk].get("selected"))


def selected_protocol_steps(order, mods):
    """Selected tests in the order they will run."""
    return [s for s in normalize_protocol_order(order) if step_selected(s, mods)]


def pretest_order_warning(order, mods):
    """Selected module 1 blocks that would run before the selected pre-test. They read the
    participant's thresholds file, which the pre-test writes, so they would use the
    thresholds of a previous visit or the standard values. Empty list: no problem."""
    sel = selected_protocol_steps(order, mods)
    if PRETEST_STEP not in sel:
        return []
    return [s for s in sel[:sel.index(PRETEST_STEP)] if s in THRESHOLD_STEPS]


def session_protocol_steps(order, mods):
    """Rows of the PROTOCOL loop for a session: every step in the chosen order (the loops
    of unselected tests do not run, as before) plus the semantic tutorial just before the
    first selected semantic block (the first semantic block if none is selected)."""
    steps = normalize_protocol_order(order)
    semantic = [s for s in steps if s in SEMANTIC_STEPS]
    target = next((s for s in semantic if step_selected(s, mods)), semantic[0])
    i = steps.index(target)
    return steps[:i] + [SEMANTIC_TUTORIAL_STEP] + steps[i:]



general_config = {
    "language": {
        "value": "en",
        "default": "en",
        "type": str,
        "options": ["en", "es", "eu"],
        "tooltip": {
            "es": "español",
            "en": "English",
            "eu": "Euskara"
        },
        "variable_display_name": {
            "es": "Idioma",
            "en": "Language",
            "eu": "Hizkuntza"
        }
    },
    "start_tutorial": {
        "value": None,
        "default": True,
        "type": bool,
        "variable_display_name": {
            "es": "Tutorial general",
            "en": "General use tutorial",
            "eu": "Tutorial orokorra"
        },
        "tooltip": {
            "es": "Tutorial del experimento genérico. Enseña a usar la botonera y a navegar por la interfaz al principio del experimento.",
            "en": "General experiment tutorial. Teaches how to use the buttons and navigate the interface at the beginning of the experiment.",
            "eu": "Esperimentu orokorreko tutoriala. Nola erabili botoiak eta nola nabigatu interfazea erakusten du esperimentua hasi aurretik."
        }
    },
    "test_tutorial": {
        "value": None,
        "default": True,
        "type": bool,
        "variable_display_name": {
            "es": "Tutorial específico",
            "en": "Specific tutorial",
            "eu": "Tutorial zehatza"
        },
        "tooltip": {
            "es": "Tutorial de los experimentos específicos (únicamente para los que tengan tutorial disponible).",
            "en": "Specific experiment tutorial (only for those with available tutorial).",
            "eu": "Esperimentu zehatzaren tutoriala (eskuragarri dagoen tutoriala dutenentzat bakarrik)."
        }
    },
    "protocol_order": {
        # list of PROTOCOL_STEPS; edited with the "Orden de las pruebas" window, not a field
        "value": list(DEFAULT_PROTOCOL_ORDER),
        "default": list(DEFAULT_PROTOCOL_ORDER),
        "type": list,
        "variable_display_name": {
            "es": "Orden de las pruebas",
            "en": "Test order",
            "eu": "Proben ordena"
        },
        "tooltip": {
            "es": "Orden en que se hacen las pruebas seleccionadas. Se guarda con el protocolo.",
            "en": "Order in which the selected tests run. Saved with the protocol.",
            "eu": "Hautatutako proben ordena. Protokoloarekin gordetzen da."
        }
    },
    # "modules": {
    #     "value": None,
    #     "default": "run all modules",
    #     "type": "radio_button",
    #     "options": ["run all modules", "select modules"],
    #     "variable_display_name": {
    #         "es": "Módulos",
    #         "en": "Modules",
    #         "eu": "Moduluak"
    #     },
    #     "tooltip": {
    #         "es": "",
    #         "en": "",
    #         "eu": ""
    #     }
    # },
 
}

advanced_config = {
    "feedback": {
        "value": False,
        "default": False,
        "type": bool,
        "options": [True, False],
        "tooltip": {
            "es": "Mostrar retroalimentación tras cada prueba",
            "en": "Show feedback after each test",
            "eu": "Eman atzeraelikadura proba bakoitzaren ondoren"
        },
        "variable_display_name": {
            "es": "Retroalimentación",
            "en": "Feedback",
            "eu": "Atzeraelikadura"
        }
    },
    "logs": {
        "value": False,
        "default": False,
        "type": bool,
        "options": [True, False],
        "tooltip": {
            "es": "Mostrar logs durante el experimento (para depuración)",
            "en": "Show logs during the experiment (for debugging)",
            "eu": "Erakutsi logak esperimentuan (debugging-erako)"
        },
        "variable_display_name": {
            "es": "Mostrar logs",
            "en": "Show logs",
            "eu": "Log-ak erakutsi"
        }
    },
    "full_screen_noise": {
        "value": False,
        "default": False,
        "type": bool,
        "options": [True, False],
        "tooltip": {
            "es": "Activar ruido a pantalla completa",
            "en": "Enable full screen noise",
            "eu": "Aktibatu pantaila osoko zarata"
        },
        "variable_display_name": {
            "es": "Ruido pantalla completa",
            "en": "Full screen noise",
            "eu": "Pantaila osoko zarata"
        }
    },
    # "gabor_texture": {
    #     "value": None,
    #     "default": "circle",
    #     "type": str,
    #     "options": ["circle", "gauss"],
    #     "tooltip": {
    #         "es": "Tipo de textura del estímulo Gabor",
    #         "en": "Type of Gabor stimulus texture",
    #         "eu": "Gabor estimuluaren testura mota"
    #     },
    #     "variable_display_name": {
    #         "es": "Textura Gabor",
    #         "en": "Gabor texture",
    #         "eu": "Gabor testura"
    #     }
    # },
    "pretest_standard_values": {
        "value": True,
        "default": True,
        "type": bool,
        "options": [True, False],
        "tooltip": {
            "es": "Usar valores estándar en el pretest",
            "en": "Use standard values in pretest",
            "eu": "Erabili balio estandarrak aurreprobako"
        },
        "variable_display_name": {
            "es": "Valores estándar en pretest",
            "en": "Standard pretest values",
            "eu": "Aurreprobaren balio estandarrak"
        }
    },
    "remember_protocol": {
        "value": False,
        "default": False,
        "type": bool,
        "options": [True, False],
        "tooltip": {
            "es": "Marcado: al pulsar Run se guarda el protocolo (tests, opciones e idioma) y la "
                  "próxima vez que se abra la GUI se carga automáticamente. Desmarcado: la GUI se "
                  "abre con los valores por defecto. La pantalla se recuerda aparte.",
            "en": "Ticked: when Run is pressed the protocol (tests, options and language) is saved "
                  "and loaded automatically the next time the GUI opens. Unticked: the GUI opens "
                  "with the default values. The screen is remembered separately.",
            "eu": "Markatuta: Run sakatzean protokoloa gordetzen da eta GUI hurrengoan irekitzean "
                  "automatikoki kargatzen da. Markatu gabe: balio lehenetsiak."
        },
        "variable_display_name": {
            "es": "Cargar último protocolo al abrir",
            "en": "Load last protocol at start",
            "eu": "Azken protokoloa kargatu irekitzean"
        }
    },
    "gazepoint_psychopy_recording": {
        "value": True,
        "default": True,
        "type": bool,
        "options": [True, False],
        "tooltip": {
            "es": "Graba Gazepoint desde PsychoPy (<datos>_gazepoint.csv y <datos>_events.csv) y escribe los marcadores de cada rutina en el campo USER de Gazepoint. Necesita Gazepoint Control abierto. Es una vía adicional: sigue grabando también con Gazepoint Analysis.",
            "en": "Record Gazepoint from PsychoPy (<data>_gazepoint.csv and <data>_events.csv) and write the marker of every routine into the Gazepoint USER field. Needs Gazepoint Control running. It is an additional path: keep recording with Gazepoint Analysis too.",
            "eu": "Grabatu Gazepoint PsychoPy-tik (<datuak>_gazepoint.csv eta <datuak>_events.csv). Gazepoint Control irekita behar du. Jarraitu Gazepoint Analysis-ekin ere grabatzen."
        },
        "variable_display_name": {
            "es": "Grabar Gazepoint desde PsychoPy",
            "en": "Record Gazepoint from PsychoPy",
            "eu": "Grabatu Gazepoint PsychoPy-tik"
        }
    },
    "dvs_recording": {
        "value": False,
        "default": False,
        "type": bool,
        "options": [True, False],
        "requires_peripheral": "dvs_camera",    # enabled only while the DVS camera is detected
        "tooltip": {
            "es": "Graba la sesión con la cámara DVS (Prophesee EVK4) además del eye tracker: "
                  "<datos>_dvs.raw (datos crudos), <datos>_dvs.csv (eventos x, y, p, t; se convierte "
                  "al terminar) y <datos>_dvs_sync.csv (reloj de la cámara frente al de PsychoPy). "
                  "Solo se puede marcar si el panel de periféricos detecta la cámara. Cierra Metavision "
                  "Studio antes de empezar.",
            "en": "Record the session with the DVS camera (Prophesee EVK4) as well as the eye tracker: "
                  "<data>_dvs.raw (raw data), <data>_dvs.csv (events x, y, p, t; converted at the end) "
                  "and <data>_dvs_sync.csv (camera clock vs PsychoPy clock). Only available while the "
                  "peripherals panel detects the camera. Close Metavision Studio before starting.",
            "eu": "Saioa DVS kamerarekin ere grabatzen du (Prophesee EVK4): <datuak>_dvs.raw, "
                  "<datuak>_dvs.csv eta <datuak>_dvs_sync.csv. Periferikoen panelak kamera detektatzen "
                  "badu bakarrik. Itxi Metavision Studio hasi aurretik."
        },
        "variable_display_name": {
            "es": "Grabar cámara DVS",
            "en": "Record DVS camera",
            "eu": "Grabatu DVS kamera"
        }
    },
    "dvs_bias_file": {
        "value": "",
        "default": "",
        "type": "bias_file",
        "inline_with": "dvs_recording",         # drawn in the row of dvs_recording, after it
        "tooltip": {
            "es": "Archivo de bias de la cámara DVS (opcional, formato de Metavision Studio). "
                  "Sin elegir: config_data/biases.bias. Clic para elegir otro.",
            "en": "Bias file of the DVS camera (optional, Metavision Studio format). "
                  "If none is chosen: config_data/biases.bias. Click to choose another one.",
            "eu": "DVS kameraren bias fitxategia (aukerakoa). Hautatu gabe: config_data/biases.bias."
        },
        "variable_display_name": {
            "es": "Bias",
            "en": "Bias",
            "eu": "Bias"
        }
    },
    # "tutorial": {
    #     "value": False,
    #     "default": False,
    #     "type": bool,
    #     "options": [True, False],
    #     "tooltip": {
    #         "es": "Mostrar tutorial inicial",
    #         "en": "Show initial tutorial",
    #         "eu": "Erakutsi hasierako tutoriala"
    #     },
    #     "variable_display_name": {
    #         "es": "Tutorial inicial",
    #         "en": "Initial tutorial",
    #         "eu": "Hasierako tutoriala"
    #     }
    # },
    "screen_width_cm": {
        "value": None,
        "default": 50.0,
        "type": float,
        "options": None,
        "tooltip": {
            "es": "Anchura util de la pantalla en cm - se debe medir la anchura de la imgen durante las pruebas de sf",
            "en": "Screen width in cm - should measure the width of the image during sf tests",
            "eu": "Pantailaren zabalera cm-tan - sf probetan irudiaren zabalera neurtu behar da"
        },
        "variable_display_name": {
            "es": "Ancho pantalla (cm)",
            "en": "Screen width (cm)",
            "eu": "Pantaila zabala (cm)"
        }
    },
    "distance_to_screen_cm": {
        "value": None,
        "default": 96.0,
        "type": float,
        "options": None,
        "tooltip": {
            "es": "Distancia del participante a la pantalla en cm",
            "en": "Participant distance to screen in cm",
            "eu": "Parte-hartzailearen distantzia pantailara cm-tan"
        },
        "variable_display_name": {
            "es": "Distancia a pantalla (cm)",
            "en": "Distance to screen (cm)",
            "eu": "Pantailarako distantzia (cm)"
        }
    },
    "screen_resolution_dpi": {
        "value": None,
        "default": 96,
        "type": int,
        "options": None,
        "tooltip": {
            "es": "Resolución de la pantalla en DPI",
            "en": "Screen resolution in DPI",
            "eu": "Pantailaren bereizmena DPI-tan"
        },
        "variable_display_name": {
            "es": "Resolución pantalla (DPI)",
            "en": "Screen resolution (DPI)",
            "eu": "Pantailaren bereizmena (DPI)"
        }
    },
}

modules = {
    "module_1": {
        "name": {
            "es": "VISIÓN ESPACIAL",
            "en": "SPATIAL VISION",
            "eu": "IKUSMEN ESPAZIALA"
        },
        "selected": False,
        "tests": {
            "pretest": {
                "name": {
                    "es": "Pre-estimar umbral individual",
                    "en": "Pre-estimate individual thresholds (SF,CV,CS)",
                    "eu": "Atalasearen pre-estimazioa"
                },
                "selected": False,
                "enabled": True,
                "estimated_time": 3,
                "tooltip": {
                    "es": "Estimación del umbral inicial",
                    "en": "Initial threshold estimation",
                    "eu": "Hasierako atalasearen estimazioa"
                },
                "config": {
                    "n_reversals_to_average": {
                        "value": 4,
                        "default": 4,
                        "type": int,
                        "variable_display_name": {
                            "es": "Reversiones para promediar",
                            "en": "Reversals to average",
                            "eu": "Batezbesteko itzulketak"
                        },
                    },
                    "stop_reversals": {
                        "value": 5,
                        "default": 5,
                        "type": int,
                        "variable_display_name": {
                            "es": "Reversiones para detener",
                            "en": "Stop after reversals",
                            "eu": "Gehienezko itzulketak"
                        },
                        "tooltip": {
                            "es": "Número de reversiones tras las cuales termina el test",
                            "en": "Number of reversals before stopping the test",
                            "eu": "Proba amaitzeko itzulketak"
                        }
                    },
                    "staircase_noise_duration": {
                        "value": 0.5,
                        "default": 0.5,
                        "type": float,
                        "variable_display_name": {
                            "es": "Duración del ruido",
                            "en": "Noise duration",
                            "eu": "Zarata iraupena"
                        },
                        "tooltip": {
                            "es": "Duración del ruido en segundos en el test de umbral",
                            "en": "Noise duration in seconds in the staircase test",
                            "eu": "Zarata iraupena atalase-proban"
                        }
                    }
                }
            },
            "test_1": {
                "name": {
                    "es": "Frecuencia espacial (SF)",
                    "en": "Spatial Frequency (SF)",
                    "eu": "Maiztasun espaziala (SF)"
                },
                "selected": False,
                "enabled": True,
                "estimated_time": 2,
                "tooltip": {
                    "es": "Medición de frecuencia espacial",
                    "en": "Spatial frequency measurement",
                    "eu": "Maiztasun espazialaren neurketa"
                }
            },
            "test_2": {
                "name": {
                    "es": "Visión cromática (CV)",
                    "en": "Color Vision (CV)",
                    "eu": "Kolore ikusmena (CV)"
                },
                "selected": False,
                "enabled": True,
                "estimated_time": 2,
                "tooltip": {
                    "es": "Evaluación de visión cromática",
                    "en": "Color vision evaluation",
                    "eu": "Kolore ikusmenaren ebaluazioa"
                },
                "config": {
                    "default_sf": {
                        "value": True,
                        "default": True,
                        "type": bool,
                        "options": [True, False],
                        "variable_display_name": {
                            "es": "Usar SF estándar",
                            "en": "Use standard SF",
                            "eu": "Erabili SF estandarra"
                        },
                        "tooltip": {
                            "es": "Si se habilita la opción la SF durante la prueba de color será la definida en el campo inferior. Si se deshabilita, se usará la SF obtenida en el pretest para la prueba de color.",
                            "en": "If enabled, the SF during the color test will be the one defined in the field below. If disabled, the SF obtained in the pretest will be used.",
                            "eu": "Aukera gaituta badago, kolore-proban erabiliko den SF beheko eremuan definitutako izango da. Desgaituta badago, aurreproban lortutako SF erabiliko da."
                        }
                    },

                    "gabor_sf": {
                        "value": 100,
                        "default": 100,
                        "type": int,
                        "variable_display_name": {
                            "es": "Frecuencia espacial",
                            "en": "Spatial frequency",
                            "eu": "Maiztasun espaziala"
                        },
                        "tooltip": {
                            "es": "Frecuencia espacial del parche para la prueba de contraste",
                            "en": "Spatial frequency of the patch for the contrast test",
                            "eu": "Kontraste-probarako txertaketaren maiztasun espaziala"
                        },
                    },
            },
            },
            "test_3": {
                "name": {
                    "es": "Sensibilidad al contraste (CS)",
                    "en": "Contrast Sensitivity (CS)",
                    "eu": "Kontrastearekiko sentikortasuna (CS)"
                },
                "selected": False,
                "enabled": True,
                "estimated_time": 2,
                "tooltip": {
                    "es": "Evaluación de sensibilidad al contraste",
                    "en": "Contrast sensitivity evaluation",
                    "eu": "Kontrastearekiko sentikortasunaren ebaluazioa"
                },
                "config": {
                    "default_sf": {
                        "value": True,
                        "default": True,
                        "type": bool,
                        "options": [True, False],
                        "variable_display_name": {
                            "es": "Usar SF estándar",
                            "en": "Use standard SF",
                            "eu": "Erabili SF estandarra"
                        },
                        "tooltip": {
                            "es": "Si se habilita la opción la SF durante la prueba de contraste será la definida en el campo inferior. Si se deshabilita, se usará la SF obtenida en el pretest.",
                            "en": "If enabled, the SF during the contrast test will be the one defined in the field below. If disabled, the SF obtained in the pretest will be used.",
                            "eu": "Aukera gaituta badago, kontraste-proban erabiliko den SF beheko eremuan definitutako izango da. Desgaituta badago, aurreproban lortutako SF erabiliko da."
                        }
                    },

                    "gabor_sf": {
                        "value": 100,
                        "default": 100,
                        "type": int,
                        "variable_display_name": {
                            "es": "Frecuencia espacial",
                            "en": "Spatial frequency",
                            "eu": "Maiztasun espaziala"
                        },
                        "tooltip": {
                            "es": "Frecuencia espacial del parche para la prueba de contraste",
                            "en": "Spatial frequency of the patch for the contrast test",
                            "eu": "Kontraste-probarako txertaketaren maiztasun espaziala"
                        },
                    },
            },
            },
            "test_4": {
                "name": {
                    "es": "Frecuencia espacial semántica",
                    "en": "Semantic SF",
                    "eu": "Maiztasun espazial semantikoa"
                },
                "selected": False,
                "enabled": True,
                "estimated_time": 3,
                "tooltip": {
                    "es": "Evaluación semántica de la frecuencia espacial",
                    "en": "Semantic spatial frequency evaluation",
                    "eu": "Maiztasun espazialaren ebaluazio semantikoa"
                }
            },
            "test_5": {
                "name": {
                    "es": "Sensibilidad al contraste semántica",
                    "en": "Semantic CS",
                    "eu": "Kontraste sentikortasun semantikoa"
                },
                "selected": False,
                "enabled": True,
                "estimated_time": 3,
                "tooltip": {
                    "es": "Evaluación semántica de la sensibilidad al contraste",
                    "en": "Semantic contrast sensitivity evaluation",
                    "eu": "Kontraste sentikortasunaren ebaluazio semantikoa"
                }
            },
            "test_6": {
                "name": {
                    "es": "Visión cromática semántica",
                    "en": "Semantic CV",
                    "eu": "Kolore ikusmen semantikoa"
                },
                "selected": False,
                "enabled": True,
                "estimated_time": 3,
                "tooltip": {
                    "es": "Evaluación semántica de la visión cromática",
                    "en": "Semantic color vision evaluation",
                    "eu": "Kolore ikusmenaren ebaluazio semantikoa"
                }
            }
        },
        "config":{
            "grating": {
                "grating_mask": {
                    "value": "gauss",
                    "default": "gauss",
                    "type": str,
                    "options": ["gauss", "circle"],
                    "variable_display_name": {
                        "es": "Máscara Gabor",
                        "en": "Gabor Mask",
                        "eu": "Gabor maskara"
                    },
                    "tooltip": {
                        "es": "Tipo de máscara para el estímulo Gabor",
                        "en": "Type of mask used for Gabor stimulus",
                        "eu": "Gabor estimuluaren maskara mota"
                    }
                },
                "grating_size": {
                    "value": [0.5, 0.5],
                    "default": [0.5, 0.5],
                    "type": list,
                    "variable_display_name": {
                        "es": "Tamaño del estímulo Gabor",
                        "en": "Gabor stimulus size",
                        "eu": "Gabor estimuluaren tamaina"
                    },
                    "tooltip": {
                        "es": "Tamaño (ancho, alto) del estímulo Gabor",
                        "en": "Size (width, height) of the Gabor stimulus",
                        "eu": "Gabor estimuluaren tamaina (zabalera, altuera)"
                    }
                }
            },
            "general_settings": {
                "stim_time": {
                    "value": 2.0,
                    "default": 2.0,
                    "type": float,
                    "variable_display_name": {
                        "es": "Duración del estímulo",
                        "en": "Stimulus duration",
                        "eu": "Estimuluaren iraupena"
                    },
                    "tooltip": {
                        "es": "Tiempo durante el cual se muestra el estímulo (segundos)",
                        "en": "Time the stimulus is shown (in seconds)",
                        "eu": "Estimuluaren bistaratze-denbora (segundotan)"
                    }
                },
                "response_time": {
                    "value": 0.5,
                    "default": 0.5,
                    "type": float,
                    "variable_display_name": {
                        "es": "Tiempo de respuesta",
                        "en": "Response time",
                        "eu": "Erantzun denbora"
                    },
                    "tooltip": {
                        "es": "Tiempo que tiene el usuario para responder tras desaparecer el estímulo",
                        "en": "Time the user has to respond after the stimulus disappears",
                        "eu": "Estimuluaren desagerpenaren ondoren erabiltzaileak erantzuteko duen denbora"
                    }
                },
                "noise_type": {
                    "value": 2,
                    "default": 2,
                    "type": int,
                    "options": [1, 2],
                    "variable_display_name": {
                        "es": "Tipo de ruido",
                        "en": "Noise type",
                        "eu": "Zarata mota"
                    },
                    "tooltip": {
                        "es": "1: ruido en toda la pantalla, 2: solo sobre el estímulo",
                        "en": "1: full screen noise, 2: only over the stimulus",
                        "eu": "1: pantaila osoan, 2: estimuluaren gainean soilik"
                    }
                },
                "noise_field_size": {
                    "value": [1.75, 1.0],
                    "default": [1.75, 1.0],
                    "type": list,
                    "variable_display_name": {
                        "es": "Tamaño del campo de ruido",
                        "en": "Noise field size",
                        "eu": "Zarata eremuaren tamaina"
                    },
                    "tooltip": {
                        "es": "Área (ancho, alto) en la que se genera el ruido visual",
                        "en": "Area (width, height) where visual noise is generated",
                        "eu": "Zarata bisuala sortzen den eremua (zabalera, altuera)"
                    }
                },
                "noise_dots": {
                    "value": 25000,
                    "default": 25000,
                    "type": int,
                    "variable_display_name": {
                        "es": "Cantidad de puntos de ruido",
                        "en": "Noise dot count",
                        "eu": "Zarata puntu kopurua"
                    },
                    "tooltip": {
                        "es": "Cantidad total de puntos de ruido generados en pantalla",
                        "en": "Total number of noise dots generated on screen",
                        "eu": "Pantailan sortutako zarata puntu kopurua"
                    }
                },
                "sf_images_cpd_ranges": {
                    "value": [(1, 3), (4, 6), (10, 18)],
                    "default": [(1, 3), (4, 6), (10, 18)],
                    "type": list,
                    "variable_display_name": {
                        "es": "Rangos de CPD (frecuencia espacial)",
                        "en": "CPD ranges (spatial frequency)",
                        "eu": "CPD barrutiak (maiztasun espaziala)"
                    },
                    "tooltip": {
                        "es": "Lista de tuplas con rangos de frecuencias espaciales (ciclos por grado) para las imágenes",
                        "en": "List of tuples with spatial frequency ranges (cycles per degree) for image filtering",
                        "eu": "Maiztasun espazialeko barrutiak (graduko zikloak) irudien iragazketarako"
                    }
                }
            }
        }
    },
    "module_2": {
        "name": {
            "es": "VISIÓN DINÁMICA + SEGUIMIENTO OCULAR",
            "en": "DYNAMIC VISION + EYE-TRACKING",
            "eu": "IKUSMEN DINAMIKOA + BEGIAREN JARRAIPENA"
        },
        "selected": False,
        "tests": {
            "test_1": {
                "name": {
                    "es": "Estabilidad de la fijación",
                    "en": "Fixation stability",
                    "eu": "Finkapenaren egonkortasuna"
                },
                "selected": False,
                "enabled": True,
                "estimated_time": 1,
                "tooltip": {
                    "es": "Estabilidad de la fijación",
                    "en": "Fixation stability",
                    "eu": "Finkapenaren egonkortasuna"
                },
                "config": {
                    "eye_tracking_resting_state_time": {
                        "value": 30,
                        "default": 30,
                        "type": int,
                        "variable_display_name": {
                            "es": "Duración del estado en reposo",
                            "en": "Resting state duration",
                            "eu": "Atseden-egoeraren iraupena"
                        },
                        "tooltip": {
                            "es": "Tiempo (en segundos) durante el cual el participante permanece en reposo observando un punto fijo",
                            "en": "Time (in seconds) the participant stays at rest watching a fixation point",
                            "eu": "Parte-hartzailea puntu bati begira atseden-egoeran dagoen denbora (segundotan)"
                        }
                    },
                    "eye_tracking_resting_state_background_color": {
                        "value": "black",
                        "default": "black",
                        "type": 'color',
                        "variable_display_name": {
                            "es": "Color de fondo",
                            "en": "Background color",
                            "eu": "Atzeko planoaren kolorea"
                        },
                        "tooltip": {
                            "es": "Color de fondo de la pantalla durante el estado de reposo",
                            "en": "Background color of the screen during resting state",
                            "eu": "Atseden-egoerako pantailaren atzeko planoaren kolorea"
                        }
                    }
                }

            },
            "test_2": {
                "name": {
                    "es": "Umbral de fusión de parpadeo",
                    "en": "Flicker fusion threshold",
                    "eu": "Keinu-fusio atalasea"
                },
                "selected": False,
                "enabled": True,
                "estimated_time": 2,
                "tooltip": {
                    "es": "Umbral de fusión de parpadeo",
                    "en": "Flicker fusion threshold",
                    "eu": "Keinu-fusio atalasea"
                }
            },
            "test_3": {
                "name": {
                    "es": "Sacádicos y antisacádicos (eye-tracking)",
                    "en": "Saccadic & antisaccadic (eye-tracking)",
                    "eu": "Mugimendu sakadiko eta antisakadikoak (eye-tracking)"
                },
                "selected": False,
                "enabled": True,
                "estimated_time": 3,
                "tooltip": {
                    "es": "Movimientos sacádicos y antisacádicos (eye-tracking)",
                    "en": "Saccadic & antisaccadic movements (eye-tracking)",
                    "eu": "Mugimendu sakadiko eta antisakadikoak (eye-tracking)"
                },
                "config": {
                    
                }
            },
            "test_4": {
                "name": {
                    "es": "Seguimiento suave (eye-tracking)",
                    "en": "Smooth pursuit (eye-tracking)",
                    "eu": "Jarraipen leuna (eye-tracking)"
                },
                "selected": False,
                "enabled": True,
                "estimated_time": 1.5,
                "tooltip": {
                    "es": "Seguimiento suave (eye-tracking)",
                    "en": "Smooth pursuit (eye-tracking)",
                    "eu": "Jarraipen leuna (eye-tracking)"
                },
                "gif_source": "images/gui_images/module_1_example_2_compressed.gif",   # relative to src
                "config": {
                    "defined_trajectory": {
                        "value": True,
                        "default": True,
                        "type": bool,
                        "variable_display_name": {
                            "es": "Trayectoria Predefinida (determinista)",
                            "en": "Predefined Trajectory (determinista)",
                            "eu": "-"
                        },
                        "tooltip": {
                            "es": "Si se habilita la opción todos los trials seguirán la misma trayectoria. Si la opción está desactivada la trayectoria será estocástica. La trayectoria se puede encontrar en CSV_protocol_config_files\module_2_test_4",
                            "en": "If this option is enabled, all trials will follow the same trajectory. If disables trajectory will be stocastic. You can find the trajectory file in CSV_protocol_config_files\module_2_test_4",
                            "eu": "Aukera autatuz gero, estimulua ibilbide berbera errepikatuko du saiakera guztietan."
                        }
                    },
                    "dot_size": {
                        "value": 0.01,
                        "default": 0.01,
                        "type": float,
                        "variable_display_name": {
                            "es": "Tamaño del punto principal (u)",
                            "en": "Main dot size (u)",
                            "eu": "Puntu nagusiaren tamaina (u)"
                        },
                        "tooltip": {
                            "es": "Tamaño del punto objetivo principal (en unidades de ventana)",
                            "en": "Size of the main target dot (in window units)",
                            "eu": "Helburuko puntu nagusiaren tamaina (leiho unitateetan)"
                        }
                    },
                    "enable_noise_dots": {
                        "value": True,
                        "default": True,
                        "type": bool,
                        "options": [True, False],
                        "variable_display_name": {
                            "es": "Activar puntos de ruido",
                            "en": "Enable noise dots",
                            "eu": "Aktibatu zarata puntuak"
                        },
                        "tooltip": {
                            "es": "Activar/desactivar los puntos de ruido que rodean al punto principal",
                            "en": "Enable/disable the noise dots surrounding the main dot",
                            "eu": "Aktibatu/desaktibatu puntu nagusiaren inguruko zarata puntuak"
                        }
                    },
                    "noise_dots_size": {
                        "value": 15,
                        "default": 15,
                        "type": float,
                        "variable_display_name": {
                            "es": "Tamaño de puntos de ruido (px)",
                            "en": "Noise dots size (px)",
                            "eu": "Zarata puntuen tamaina (px)"
                        },
                        "tooltip": {
                            "es": "Tamaño de los puntos de ruido (en píxeles) que rodean al punto principal",
                            "en": "Size of the noise dots (in pixel units) surrounding the main dot",
                            "eu": "Puntu nagusiaren inguruko zarata puntuen tamaina (px)"
                        }
                    },
                    "noise_dots_no": {
                        "value": 700,
                        "default": 700,
                        "type": int,
                        "variable_display_name": {
                            "es": "Número de puntos de ruido",
                            "en": "Noise dot count",
                            "eu": "Zarata puntu kopurua"
                        },
                        "tooltip": {
                            "es": "Número total de puntos de ruido en pantalla",
                            "en": "Total number of noise dots on screen",
                            "eu": "Pantailan dauden zarata puntu guztien kopurua"
                        }
                    },
                    "dot_speed": {
                        "value": 0.003,
                        "default": 0.003,
                        "type": float,
                        "variable_display_name": {
                            "es": "Velocidad del punto principal",
                            "en": "Main dot speed",
                            "eu": "Puntu nagusiaren abiadura"
                        },
                        "tooltip": {
                            "es": "Velocidad de desplazamiento del punto principal",
                            "en": "Movement speed of the main dot",
                            "eu": "Puntu nagusiaren mugimenduaren abiadura"
                        }
                    },
                    "noise_dots_speed": {
                        "value": 0.003,
                        "default": 0.003,
                        "type": float,
                        "variable_display_name": {
                            "es": "Velocidad de puntos de ruido",
                            "en": "Noise dots speed",
                            "eu": "Zarata puntuen abiadura"
                        },
                        "tooltip": {
                            "es": "Velocidad de desplazamiento de los puntos de ruido",
                            "en": "Movement speed of the noise dots",
                            "eu": "Zarata puntuen mugimenduaren abiadura"
                        }
                    },
                    "dot_color": {
                        "value": "white",
                        "default": "white",
                        "type": "color",
                        "variable_display_name": {
                            "es": "Color del punto principal",
                            "en": "Main dot color",
                            "eu": "Puntu nagusiaren kolorea"
                        },
                        "tooltip": {
                            "es": "Color del punto objetivo principal",
                            "en": "Color of the main target dot",
                            "eu": "Helburuko puntu nagusiaren kolorea"
                        }
                    },
                    "dot_border_color": {
                        "value": "red",
                        "default": "red",
                        "type": "color",
                        "variable_display_name": {
                            "es": "Color del borde del punto",
                            "en": "Dot border color",
                            "eu": "Puntuaren ertzaren kolorea"
                        },
                        "tooltip": {
                            "es": "Color del borde del punto principal",
                            "en": "Color of the border of the main dot",
                            "eu": "Puntu nagusiaren ertzaren kolorea"
                        }
                    },
                    "noise_dots_color": {
                        "value": "white",
                        "default": "white",
                        "type": "color",
                        "variable_display_name": {
                            "es": "Color de los puntos de ruido",
                            "en": "Noise dots color",
                            "eu": "Zarata puntuen kolorea"
                        },
                        "tooltip": {
                            "es": "Color de los puntos de ruido en la tarea",
                            "en": "Color of the noise dots in the task",
                            "eu": "Zarata puntuen kolorea atazan"
                        }
                    },
                    "noise_dots_lifetime": {
                        "value": 200,
                        "default": 200,
                        "type": int,
                        "variable_display_name": {
                            "es": "Vida útil de puntos de ruido",
                            "en": "Noise dots lifetime",
                            "eu": "Zarata puntuen iraupena"
                        },
                        "tooltip": {
                            "es": "Cuántos fotogramas vive cada punto de ruido antes de regenerarse",
                            "en": "How many frames each noise dot lives before being regenerated",
                            "eu": "Zarata puntu bakoitzak birsortu aurretik bizi dituen frame kopurua"
                        }
                    },
                    "background_color": {
                        "value": "black",
                        "default": "black",
                        "type": "color",
                        "variable_display_name": {
                            "es": "Color de fondo",
                            "en": "Background color",
                            "eu": "Atzeko planoaren kolorea"
                        },
                        "tooltip": {
                            "es": "Color de fondo de la pantalla durante la tarea",
                            "en": "Background color of the screen during the task",
                            "eu": "Ataza denbora pantailaren atzeko planoaren kolorea"
                        }
                    },
                    "field_size": {
                        "value": [1.4, 0.9],
                        "default": [1.4, 0.9],
                        "type": list,
                        "variable_display_name": {
                            "es": "Tamaño del campo visual",
                            "en": "Field size",
                            "eu": "Eremu ikusgaiaren tamaina"
                        },
                        "tooltip": {
                            "es": "Área visible donde se mueven los puntos",
                            "en": "Visible area where the dots move",
                            "eu": "Puntuak mugitzen diren ikus-eremua"
                        }
                    }
                }


            },
            "test_5": {
                "name": {
                    "es": "Búsqueda visual (eye-tracking)",
                    "en": "Visual search (eye-tracking)",
                    "eu": "Bilaketa bisuala (eye-tracking)"
                },
                "selected": False,
                "enabled": True,
                "estimated_time": 1,
                "tooltip": {
                    "es": "Búsqueda visual (eye-tracking)",
                    "en": "Visual search (eye-tracking)",
                    "eu": "Bilaketa bisuala (eye-tracking)"
                },
                "config": {
                    "show_gaze": {
                        "value": False,
                        "default": False,
                        "type": bool,
                        "variable_display_name": {
                            "es": "Mostrar mirada",
                            "en": "Show Gaze",
                            "eu": "-"
                        },
                        "tooltip": {
                            "es": "Si se habilita la opción y el eye tracker (GP3HD) está conectado se mostrará un marcador al usuario (feedback) de la ubicación de su mirada.",
                            "en": "If enabled and GP3 connected, gaze will be shown to the user.",
                            "eu": "-"
                        }
                    },
                    "visual_search_image_time": {
                        "value": 5.5,
                        "default": 5.5,
                        "type": float,
                        "variable_display_name": {
                            "es": "Duración de la imagen",
                            "en": "Image duration",
                            "eu": "Irudiaren iraupena"
                        },
                        "tooltip": {
                            "es": "Tiempo que la imagen de búsqueda visual permanece en pantalla (segundos)",
                            "en": "Time the visual search image remains on screen (seconds)",
                            "eu": "Bilaketa bisualaren irudia pantailan dagoen denbora (segundotan)"
                        }
                    },
                    "visual_search_wait_time": {
                        "value": 1.0,
                        "default": 1.0,
                        "type": float,
                        "variable_display_name": {
                            "es": "Tiempo de espera entre imágenes",
                            "en": "Wait time between images",
                            "eu": "Irudien arteko itxaron denbora"
                        },
                        "tooltip": {
                            "es": "Tiempo de espera entre la presentación de imágenes (segundos)",
                            "en": "Waiting time between image presentations (seconds)",
                            "eu": "Irudiak erakustearen arteko itxaron denbora (segundotan)"
                        }
                    }
                }

            },
            "test_6": {
                "name": {
                    "es": "Búsqueda visual dinámica(eye-tracking)",
                    "en": "Dynamic visual search (eye-tracking)",
                    "eu": "Bilaketa bisuala dinamikoa (eye-tracking)"
                },
                "selected": False,
                "enabled": True,
                "estimated_time": 1,
                "tooltip": {
                    "es": "Búsqueda visual con los discos rotando sobre sí mismos. Hay que encontrar el disco que rota en sentido contrario.",
                    "en": "Dynamic visual search with discs rotating on themselves. You have to find the disc that rotates in the opposite direction.",
                    "eu": "Bilaketa bisuala dinamikoa diskoak euren buruen inguruan biratzen. Aurkitu behar duzu norabide kontrakoan biratzen den diskoa."
                },
                "config": {
                    "visual_search_image_time": {
                        "value": 5.5,
                        "default": 5.5,
                        "type": float,
                        "variable_display_name": {
                            "es": "Duración de cada intento",
                            "en": "Trial duration",
                            "eu": "Iraupena"
                        },
                        "tooltip": {
                            "es": "Tiempo que los discos permanecen en pantalla (segundos)",
                            "en": "Time the visual search discs remain on screen (seconds)",
                            "eu": "Bilaketa bisualaren diskoak pantailan dagoen denbora (segundotan)"
                        }
                    },
                    "visual_search_wait_time": {
                        "value": 1.0,
                        "default": 1.0,
                        "type": float,
                        "variable_display_name": {
                            "es": "Tiempo de espera entre imágenes",
                            "en": "Wait time between images",
                            "eu": "Irudien arteko itxaron denbora"
                        },
                        "tooltip": {
                            "es": "Tiempo de espera entre la presentación de imágenes (segundos)",
                            "en": "Waiting time between image presentations (seconds)",
                            "eu": "Irudiak erakustearen arteko itxaron denbora (segundotan)"
                        }
                    },
                    "visual_search_rotation_speed": {
                        "value": 90,
                        "default": 90,
                        "type": int,
                        "variable_display_name": {
                            "es": "Velocidad de rotación (grados/segundos)",
                            "en": "Rotation speed (degrees/second)",
                            "eu": "Biraketa abiadura (gradu/segundo)"
                        },
                        "tooltip": {
                            "es": "Velocidad de rotación de los discos (grados por segundo)",
                            "en": "Rotation speed of the discs (degrees per second)",
                            "eu": "Diskoen biraketa abiadura (gradu segunduko)"
                        }
                    },
                    "visual_search_matrix_size": {
                        "value": [3, 3],
                        "default": [3, 3],
                        "type": list,
                        "variable_display_name": {
                            "es": "Tamaño de la matriz (filas, columnas)",
                            "en": "Matrix size (rows, columns)",
                            "eu": "Matrizearen tamaina (ilara, zutabe)"
                        },
                        "tooltip": {
                            "es": "Tamaño de la matriz de discos (número de filas y columnas)",
                            "en": "Matrix size (number of rows and columns)",
                            "eu": "Matrizearen tamaina (ilara eta zutabe kopurua)"
                        }
                    },
                    "disks_in_phase": {
                        "value": True,
                        "default": True,
                        "type": bool,
                        "variable_display_name": {
                            "es": "Discos en fase",
                            "en": "Disks in phase",
                            "eu": "Diskoak fasean"
                        },
                        "tooltip": {
                            "es": "Marcar la celda para que los discos giren todos en la misma fase. Lo contrario es que giren en fases aleatorias.",
                            "en": "Mark the cell for all disks to rotate in the same phase. The opposite is for them to rotate in random phases.",
                            "eu": "Markatu zelula disko guztiak fase berean biratzeko. Aurkakoa da fase aleatorioetan biratzea."
                        }
                    }
                }

            }
        }
    },
    "module_3": {
        "name": {
            "es": "PUPILOMETRÍA + RESPUESTA AUTONÓMICA",
            "en": "PUPILOMETRY + AUTONOMIC RESPONSE",
            "eu": "PUPILOMETRIA + ERANTZUN AUTONOMOA"
        },
        "selected": False,
        "tests": {
            "test_1": {
                "name": {
                    "es": "Estímulos elementales a campo completo",
                    "en": "Elementary full-field stimuli",
                    "eu": "Eremu osoko estimulu elementalak"
                },
                "selected": False,
                "enabled": True,
                "estimated_time": 20,
                "tooltip": {
                    "es": "Estímulos elementales a campo completo",
                    "en": "Elementary full-field stimuli",
                    "eu": "Eremu osoko estimulu elementalak"
                }
            },
            "test_2": {
                "name": {
                    "es": "Estímulos semánticos (emocionales y de miedo)",
                    "en": "Semantic (fearful & affective) stimuli",
                    "eu": "Estimulu semantikoak (beldurrezkoak eta afektiboak)"
                },
                "selected": False,
                "enabled": True,
                "estimated_time": 4,
                "tooltip": {
                    "es": "Estímulos semánticos (emocionales y de miedo)",
                    "en": "Semantic (fearful & affective) stimuli",
                    "eu": "Estimulu semantikoak (beldurrezkoak eta afektiboak)"
                },
                "config": {
                    "autonomic_response_basal_time": {
                        "value": 1.0,
                        "default": 1.0,
                        "type": float,
                        "variable_display_name": {
                            "es": "Tiempo basal (reposo)",
                            "en": "Basal time (rest)",
                            "eu": "Oinarrizko denbora (atsedena)"
                        },
                        "tooltip": {
                            "es": "Duración del periodo basal antes de mostrar la imagen (en segundos)",
                            "en": "Duration of the baseline period before the image is shown (in seconds)",
                            "eu": "Irudia erakutsi aurreko oinarrizko denboraren iraupena (segundotan)"
                        }
                    },
                    "autonomic_response_image_time": {
                        "value": 5.0,
                        "default": 5.0,
                        "type": float,
                        "variable_display_name": {
                            "es": "Tiempo de exposición de la imagen",
                            "en": "Image exposure time",
                            "eu": "Irudiaren bistaratze-denbora"
                        },
                        "tooltip": {
                            "es": "Tiempo que la imagen permanece en pantalla (en segundos)",
                            "en": "Time the image is shown on screen (in seconds)",
                            "eu": "Irudia pantailan bistaratzen den denbora (segundotan)"
                        }
                    },
                    "autonomic_response_recovery_time": {
                        "value": 1.0,
                        "default": 1.0,
                        "type": float,
                        "variable_display_name": {
                            "es": "Tiempo de recuperación",
                            "en": "Recovery time",
                            "eu": "Berreskuratze denbora"
                        },
                        "tooltip": {
                            "es": "Duración del periodo de recuperación tras la imagen (en segundos)",
                            "en": "Duration of the recovery period after the image (in seconds)",
                            "eu": "Irudiaren ondorengo berreskuratze-denboraren iraupena (segundotan)"
                        }
                    }
                }

            }
        }
    }
}

def extract_values(config_dict):
    """
    Recursively extract only 'value' fields from the nested config dictionaries.
    """
    if not isinstance(config_dict, dict):
        return config_dict
    result = {}
    for key, cfg in config_dict.items():
        if isinstance(cfg, dict):
            if "value" in cfg:
                result[key] = cfg["value"]
            else:
                result[key] = extract_values(cfg)
        else:
            result[key] = cfg
    return result

def protocol_values(general, advanced, mods):
    """Protocol as saved in JSON: only the 'value' fields of the three dictionaries."""
    return {
        "general_config": extract_values(general),
        "advanced_config": extract_values(advanced),
        "modules": extract_values(mods)
    }

def save_last_protocol(general, advanced, mods, path=None):
    """Write the protocol used in this session to CONFIG_FILE (same format as 'Guardar
    protocolo'). Written always: its advanced_config.remember_protocol decides at the next
    start whether it is loaded, so unticking the option also takes effect."""
    path = path or CONFIG_FILE
    data = protocol_values(general, advanced, mods)
    data["saved_at"] = time.strftime("%Y-%m-%d %H:%M")
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        os.replace(tmp, path)
    except OSError as e:
        print(f"Last protocol not saved ({path}): {e}")

def load_last_protocol(path=None):
    """Last protocol saved with remember_protocol ticked, or None."""
    path = path or CONFIG_FILE
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not data.get("advanced_config", {}).get("remember_protocol"):
        return None
    return data

def save_configuration_to_file():
    data_to_save = protocol_values(general_config, advanced_config, modules)

    file_path = filedialog.asksaveasfilename(
        defaultextension=".json",
        filetypes=[("JSON files", "*.json")],
        title="Guardar protocolo (configuración de la GUI)"
    )

    if file_path:
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data_to_save, f, indent=4, ensure_ascii=False)
            messagebox.showinfo("Éxito", "Protocolo (configuración) guardado correctamente.")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo guardar el archivo:\n{e}")

def update_config_values(config_dict, loaded_values):
    """
    Actualiza los valores 'value' de config_dict con los valores correspondientes de loaded_values.
    """
    for key, cfg in config_dict.items():
        if key in loaded_values:
            if isinstance(cfg, dict) and "value" in cfg:
                cfg["value"] = loaded_values[key]
            elif isinstance(cfg, dict):
                update_config_values(cfg, loaded_values[key])
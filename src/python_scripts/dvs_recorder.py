"""DVS camera (Prophesee EVK4) recording for begibraintool.

The camera records in its own process (``python dvs_recorder.py record ...``), started and
stopped by the experiment through :class:`DVSRecorder`. Decoding events takes a lot of CPU,
so it never runs in PsychoPy's process and never delays the frame loop.

Files next to the PsychoPy data file (<data> = PsychoPy data file name without extension):

* ``<data>_dvs.raw``           native event stream (Metavision RAW, lossless). It is the raw
                               data: open it with Metavision Studio or the SDK. Never delete it.
* ``<data>_dvs.bias``          bias values the camera had while recording (Metavision Studio
                               format), read back from the camera after applying the bias file.
* ``<data>_dvs_sync.csv``      one row per 10 ms slice of events: ``t_perf`` (host
                               time.perf_counter at reception), ``t_psychopy`` (the PsychoPy
                               clock of the _events/_gazepoint CSVs, once the experiment has
                               sent its offset), ``dvs_t_us`` (camera timestamp of the last
                               event of the slice) and ``n_events``. :func:`sync_model` and
                               :func:`dvs_to_psychopy` turn camera timestamps into PsychoPy
                               time (offset and drift of the camera clock).
* ``<data>_dvs.csv``           events ``x, y, p, t`` (t in camera µs, same base as the sync
                               file), converted from the RAW file after the session, in the
                               background, by the SDK's metavision_file_to_csv.exe. It appears
                               when the conversion has finished (``.part`` while it runs).
* ``<data>_dvs_recorder.log``  what the recorder did: biases, errors, events, conversion.

Bias file: Metavision Studio format, one ``value % name`` per line. The default is
config_data/biases.bias; the GUI can choose another one (advanced option dvs_bias_file).
The camera must be free: close Metavision Studio before the experiment.

Command line (used by DVSRecorder; also handy by hand):
    python dvs_recorder.py record --stem <path stem> [--bias <file>] [--no-csv]
    python dvs_recorder.py convert --raw <file.raw> [--csv <file.csv>]
    python dvs_recorder.py sync --sync <file_dvs_sync.csv>
"""
import argparse
import atexit
import csv
import ctypes
import os
import queue
import subprocess
import sys
import threading
import time

MV_ROOT = os.environ.get("MV_ROOT", r"C:\Program Files\Prophesee")
CSV_CONVERTER = os.path.join(MV_ROOT, "bin", "metavision_file_to_csv.exe")
DEFAULT_BIAS_FILE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir,
                                                  "config_data", "biases.bias"))
SLICE_US = 10000            # events are pulled in 10 ms slices (one sync row each)
START_TIMEOUT_S = 25.0      # opening the camera and applying biases
STOP_TIMEOUT_S = 30.0       # closing the RAW file

CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_BREAKAWAY_FROM_JOB = 0x01000000


# =============================================================================
# helpers (no SDK import: the GUI and the experiment import this module)
# =============================================================================
def sdk_available():
    return os.path.isdir(os.path.join(MV_ROOT, "lib", "python3", "site-packages"))


def _sdk_env():
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join([os.path.join(MV_ROOT, "bin"), os.path.join(MV_ROOT, "third_party", "bin"),
                                   env.get("PATH", "")])
    return env


def _setup_sdk():
    """Make the Metavision SDK Python modules and DLLs importable in this process."""
    sys.path.insert(0, os.path.join(MV_ROOT, "lib", "python3", "site-packages"))
    for d in (os.path.join(MV_ROOT, "bin"), os.path.join(MV_ROOT, "third_party", "bin")):
        if os.path.isdir(d):
            os.add_dll_directory(d)
    os.environ["PATH"] = _sdk_env()["PATH"]


def resolve_bias_file(path):
    """Bias file to use: `path` if given, else the default one. None if it does not exist."""
    path = path or DEFAULT_BIAS_FILE
    return os.path.abspath(path) if os.path.isfile(path) else None


def read_bias_file(path):
    """[(bias name, value)] from a Metavision Studio bias file ('value % name' per line)."""
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "%" not in line:
                continue
            value, name = line.split("%", 1)
            out.append((name.strip(), int(float(value.strip()))))
    return out


def metavision_studio_running():
    """True if Metavision Studio is open (it keeps the camera and the recording fails)."""
    try:
        import psutil
        for p in psutil.process_iter(["name"]):
            name = (p.info.get("name") or "").lower()
            if name.startswith("metavision studio") or name.startswith("metavision_studio"):
                return True
    except Exception:  # noqa: BLE001
        pass
    return False


def sync_model(sync_csv, window_s=5.0):
    """(intercept, slope) such that t_psychopy = intercept + slope * dvs_t_us / 1e6.

    Each slice arrives some time after its last event (USB transfer, slicing), never before:
    the slice with the least delay in each `window_s` window marks the lower envelope of
    t_psychopy - dvs_t, and a line through those points gives the offset and the drift of
    the camera clock against the PC clock (about 18 us per s on the lab EVK4, 2026-11-23:
    some 30 ms in half an hour). Residual delay of the slices: about 1.5 ms (max 2.6 ms).
    None if the file has no PsychoPy times."""
    import numpy as np
    t_ps, t_dvs = [], []
    with open(sync_csv, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["t_psychopy"] and row["dvs_t_us"]:
                t_ps.append(float(row["t_psychopy"]))
                t_dvs.append(float(row["dvs_t_us"]) / 1e6)
    if not t_ps:
        return None
    x, y = np.array(t_dvs), np.array(t_ps)
    d = y - x
    bins = np.floor((x - x[0]) / window_s).astype(int)
    keep = [np.flatnonzero(bins == b)[np.argmin(d[bins == b])] for b in np.unique(bins)]
    if len(keep) < 2:
        return float(np.min(d)), 1.0
    c1, c0 = np.polyfit(x[keep], d[keep], 1)            # d = c0 + c1 * x
    return float(c0), float(1.0 + c1)


def dvs_to_psychopy(dvs_t_us, sync_csv=None, model=None):
    """Camera timestamps (us; scalar or array, e.g. column t of <data>_dvs.csv) in PsychoPy
    time (s), the clock of the _events and _gazepoint CSVs."""
    import numpy as np
    intercept, slope = model or sync_model(sync_csv)
    return intercept + slope * np.asarray(dvs_t_us, dtype=float) / 1e6


def convert_to_csv(raw_path, csv_path=None, log=print):
    """RAW -> CSV (x, y, p, t; camera timestamps kept) with the SDK converter. The CSV is
    written as <csv>.part and renamed when complete. Returns the CSV path or None."""
    csv_path = csv_path or os.path.splitext(raw_path)[0] + ".csv"
    part = csv_path + ".part"
    if not os.path.isfile(CSV_CONVERTER):
        log(f"CSV not written: converter not found ({CSV_CONVERTER})")
        return None
    t0 = time.time()
    r = subprocess.run([CSV_CONVERTER, "-i", raw_path, "-o", part, "-d"], capture_output=True, text=True,
                       env=_sdk_env(), creationflags=CREATE_NO_WINDOW)
    if r.returncode != 0 or not os.path.isfile(part):
        log(f"CSV conversion failed (exit {r.returncode}): {(r.stdout + r.stderr).strip()[-500:]}")
        return None
    os.replace(part, csv_path)
    log(f"CSV written: {csv_path} ({os.path.getsize(csv_path) / 1e6:.1f} MB) in {time.time() - t0:.1f} s")
    return csv_path


# =============================================================================
# recorder process
# =============================================================================
class _Messages:
    """Status lines to the experiment (stdout) and to the log file."""

    def __init__(self, log_path):
        self.log = open(log_path, "a", encoding="utf-8")
        self.quiet = False   # after RAW_CLOSED the experiment may be gone: log only

    def __call__(self, kind, text=""):
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        self.log.write(f"{stamp} {kind} {text}\n")
        self.log.flush()
        if not self.quiet:
            try:
                print(f"{kind} {text}", flush=True)
            except (OSError, ValueError):
                self.quiet = True


class _Commands:
    """Commands from the experiment on stdin ("OFFSET <s>", "STOP"), read without blocking.

    A thread blocked reading stdin would, on Windows, also block every other access to that
    handle until a line arrives (some SDK imports query it): the recorder froze until the
    experiment sent something. So stdin is only peeked (PeekNamedPipe) between slices.
    `closed` becomes True when the experiment process has ended."""

    def __init__(self):
        self.console = sys.stdin is None or sys.stdin.isatty()   # run by hand: stop with Ctrl+C
        self.closed = False
        self.buf = b""
        if not self.console:
            import msvcrt
            self.fd = sys.stdin.fileno()
            self.handle = msvcrt.get_osfhandle(self.fd)

    def poll(self):
        if self.console or self.closed:
            return []
        avail = ctypes.c_ulong(0)
        if not ctypes.windll.kernel32.PeekNamedPipe(ctypes.c_void_p(self.handle), None, 0, None,
                                                    ctypes.byref(avail), None):
            self.closed = True                    # broken pipe: the experiment is gone
            return []
        if avail.value:
            data = os.read(self.fd, avail.value)
            if not data:
                self.closed = True
            self.buf += data
        *lines, self.buf = self.buf.split(b"\n")
        return [line.decode("utf-8", "replace").strip() for line in lines if line.strip()]


def _apply_biases(ll_biases, bias_file, say):
    if not bias_file:
        say("BIAS", "no bias file: camera defaults")
        return
    say("BIAS", f"file {bias_file}")
    for name, value in read_bias_file(bias_file):
        try:
            info = ll_biases.get_bias_info(name)
            if hasattr(info, "is_modifiable") and not info.is_modifiable():
                say("BIAS", f"{name}: read-only, kept at {ll_biases.get(name)} (file: {value})")
                continue
            ok = ll_biases.set(name, value)
            say("BIAS", f"{name} = {value}: {'set' if ok else 'REFUSED'} (camera now {ll_biases.get(name)})")
        except Exception as e:  # noqa: BLE001
            say("BIAS", f"{name} = {value}: ERROR {e}")


def _write_bias_snapshot(ll_biases, path):
    with open(path, "w", encoding="utf-8") as f:
        for name, value in ll_biases.get_all_biases().items():
            f.write(f"{value:<5}% {name}\n")


def record(stem, bias_file, to_csv=True):
    """Recorder process: open the camera, apply the biases, write the RAW file until STOP
    (or until the experiment process ends), then convert it to CSV."""
    say = _Messages(stem + "_dvs_recorder.log")
    say("STATUS", f"recorder process {os.getpid()} started")
    commands = _Commands()
    offset = None

    try:
        _setup_sdk()
        from metavision_core.event_io.raw_reader import initiate_device
        from metavision_core.event_io import EventsIterator
        say("STATUS", "opening the camera")
        device = initiate_device("", do_time_shifting=False)
    except Exception as e:  # noqa: BLE001
        say("ERROR", f"camera not opened ({type(e).__name__}: {e}). Is Metavision Studio open?")
        return 2

    raw_path = stem + "_dvs.raw"
    n_total, n_slices = 0, 0
    sync_file = None
    try:
        ll_biases = device.get_i_ll_biases()
        if ll_biases is not None:
            _apply_biases(ll_biases, bias_file, say)
            _write_bias_snapshot(ll_biases, stem + "_dvs.bias")
        stream = device.get_i_events_stream()
        stream.log_raw_data(raw_path)
        iterator = EventsIterator.from_device(device=device, delta_t=SLICE_US)
        height, width = iterator.get_size()
        sync_file = open(stem + "_dvs_sync.csv", "w", newline="", encoding="utf-8")
        sync = csv.writer(sync_file)
        sync.writerow(["t_perf", "t_psychopy", "dvs_t_us", "n_events"])
        say("READY", f"{raw_path} ({width}x{height})")
        t_start = time.perf_counter()
        stop = False
        for evs in iterator:
            now = time.perf_counter()
            for cmd in commands.poll():
                parts = cmd.split()
                if parts[0] == "STOP":
                    stop = True
                elif parts[0] == "OFFSET" and len(parts) == 2:
                    offset = float(parts[1])
                    say("SYNC", f"psychopy_minus_perf_counter = {offset:.6f}")
            n = int(evs.size)
            n_total += n
            n_slices += 1
            sync.writerow([f"{now:.6f}", f"{now + offset:.6f}" if offset is not None else "",
                           int(evs["t"][-1]) if n else "", n])
            if n_slices % 100 == 0:
                sync_file.flush()
            if stop or commands.closed:
                if commands.closed and not stop:
                    say("STATUS", "experiment process ended without STOP")
                break
        stream.stop_log_raw_data()
        duration = time.perf_counter() - t_start
        say("RAW_CLOSED", f"{raw_path}: {n_total} events in {duration:.1f} s "
                          f"({n_total / max(duration, 1e-9) / 1e6:.2f} Mev/s), {n_slices} slices")
    except Exception as e:  # noqa: BLE001
        say("ERROR", f"recording stopped ({type(e).__name__}: {e})")
        try:
            device.get_i_events_stream().stop_log_raw_data()
        except Exception:  # noqa: BLE001
            pass
        say("RAW_CLOSED", f"{raw_path} (after an error)")
    finally:
        if sync_file is not None:
            sync_file.close()
        say.quiet = True
        # release the camera before the (long) CSV conversion
        iterator = stream = ll_biases = device = None  # noqa: F841

    if to_csv and os.path.isfile(raw_path):
        convert_to_csv(raw_path, stem + "_dvs.csv", log=lambda m: say("CSV", m))
    return 0


# =============================================================================
# experiment side
# =============================================================================
class DVSRecorder:
    """Starts the recorder process, sends it the PsychoPy clock and stops it.

        dvs = DVSRecorder(bias_file)        # '' = config_data/biases.bias
        dvs.start(filename)                 # waits until the camera records (or fails)
        dvs.sync_clock(core.getTime)        # after ioHub has synced the clock (1st routine)
        dvs.stop()                          # End Experiment (also registered with atexit)

    If the camera cannot record, ``recording`` is False, ``status`` says why and the
    experiment goes on without DVS."""

    def __init__(self, bias_file="", python=None):
        self.bias_requested = bias_file or ""
        self.bias_file = resolve_bias_file(bias_file)
        self.python = python or sys.executable
        self.proc = None
        self.recording = False
        self.status = "off"
        self.raw_path = None
        self.offset = None
        self._lines = queue.Queue()
        self._stopped = False

    def _reader(self):
        for line in self.proc.stdout:
            self._lines.put(line.rstrip("\n"))
        self._lines.put(None)

    def _wait_for(self, kinds, timeout):
        """Next status line whose first word is in `kinds` (None if the process ended or
        the time ran out). Other lines are printed."""
        end = time.time() + timeout
        while time.time() < end:
            try:
                line = self._lines.get(timeout=0.1)
            except queue.Empty:
                continue
            if line is None:
                return None
            print("DVS recorder:", line)
            if line.split(" ", 1)[0] in kinds:
                return line
        return None

    def start(self, stem, timeout=START_TIMEOUT_S):
        if not sdk_available():
            self.status = f"failed: Metavision SDK not found in {MV_ROOT}"
            return False
        if self.bias_requested and self.bias_file is None:
            print(f"DVS: bias file not found ({self.bias_requested}); using the default one")
            self.bias_file = resolve_bias_file("")
        os.makedirs(os.path.dirname(os.path.abspath(stem)), exist_ok=True)
        cmd = [self.python, os.path.abspath(__file__), "record", "--stem", os.path.abspath(stem),
               "--bias", self.bias_file or ""]
        kwargs = dict(stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                      bufsize=1, encoding="utf-8", errors="replace")
        # no console window (it would take the focus from the experiment window); outside a
        # job if possible, so the CSV conversion can finish after the experiment closes
        try:
            self.proc = subprocess.Popen(cmd, creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
                                         | CREATE_BREAKAWAY_FROM_JOB, **kwargs)
        except OSError:
            self.proc = subprocess.Popen(cmd, creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP, **kwargs)
        threading.Thread(target=self._reader, daemon=True).start()
        atexit.register(self.stop)
        line = self._wait_for(("READY", "ERROR"), timeout)
        if line and line.startswith("READY"):
            self.recording = True
            self.raw_path = os.path.abspath(stem) + "_dvs.raw"
            self.status = "recording"
        else:
            self.status = "failed: " + (line.split(" ", 1)[1] if line else "no answer from the camera")
            self.stop()
        return self.recording

    def sync_clock(self, psychopy_clock):
        """Send offset = PsychoPy clock - time.perf_counter() (both read here, back to back)."""
        if not self.recording:
            return None
        t_ps = psychopy_clock()
        t_pf = time.perf_counter()
        self.offset = t_ps - t_pf
        self._send(f"OFFSET {self.offset:.9f}")
        return self.offset

    def _send(self, text):
        try:
            self.proc.stdin.write(text + "\n")
            self.proc.stdin.flush()
        except (OSError, ValueError, AttributeError):
            pass

    def stop(self, timeout=STOP_TIMEOUT_S):
        """Stop recording and wait until the RAW file is closed. The CSV conversion goes on
        in the recorder process after this returns."""
        if self.proc is None or self._stopped:
            return
        self._stopped = True
        self._send("STOP")
        if self.recording:
            line = self._wait_for(("RAW_CLOSED",), timeout)
            if line is None and self.proc.poll() is None:
                print("DVS recorder: no answer to STOP, terminating it")
                self.proc.kill()
        self.recording = False
        try:
            self.proc.stdin.close()
        except (OSError, ValueError):
            pass


# =============================================================================
if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record")
    r.add_argument("--stem", required=True)
    r.add_argument("--bias", default="")
    r.add_argument("--no-csv", action="store_true")
    c = sub.add_parser("convert")
    c.add_argument("--raw", required=True)
    c.add_argument("--csv", default=None)
    o = sub.add_parser("sync")
    o.add_argument("--sync", required=True)
    a = ap.parse_args()
    if a.cmd == "record":
        sys.exit(record(a.stem, a.bias or None, to_csv=not a.no_csv))
    elif a.cmd == "convert":
        _setup_sdk()
        sys.exit(0 if convert_to_csv(a.raw, a.csv) else 1)
    else:
        m = sync_model(a.sync)
        print("no PsychoPy times in the sync file" if m is None else
              f"t_psychopy = {m[0]:.6f} + {m[1]:.9f} * dvs_t_us / 1e6")

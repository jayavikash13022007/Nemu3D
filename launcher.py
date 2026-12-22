"""Windows GUI launcher for the local Nemu3D services."""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk
import urllib.error
import urllib.request
import webbrowser

API_URL = "http://127.0.0.1:8001/api/health"
WEB_URL = "http://127.0.0.1:5173"
REQUIRED_MODULES = ("fastapi", "uvicorn", "multipart", "pydicom", "numpy", "PIL", "onnxruntime")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
NEW_PROCESS_GROUP = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)


def root_dir() -> Path:
    return Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent


def port_busy(port: int) -> bool:
    with socket.socket() as sock:
        sock.settimeout(0.25)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def responds(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=1) as response:
            return response.status == 200
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def stop_process(process: subprocess.Popen | None) -> None:
    if process is None or process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
    else:
        process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()


def run_setup(command: list[str], cwd: Path, log: Path, label: str,
              set_status, stop_event: threading.Event) -> None:
    set_status(label)
    with log.open("a", encoding="utf-8") as output:
        process = subprocess.Popen(command, cwd=cwd, stdout=output, stderr=subprocess.STDOUT,
                                   stdin=subprocess.DEVNULL, creationflags=NO_WINDOW | NEW_PROCESS_GROUP)
        while process.poll() is None:
            if stop_event.wait(0.25):
                stop_process(process)
                raise InterruptedError("Startup cancelled")
        if process.returncode:
            raise RuntimeError(f"{label} failed. See {log} for details.")


def ensure_python(root: Path, logs: Path, set_status, stop_event: threading.Event) -> Path:
    venv_python = root / ".venv" / "Scripts" / "python.exe"
    if not venv_python.exists():
        launcher = shutil.which("py")
        if launcher:
            create = [launcher, "-3", "-m", "venv", str(root / ".venv")]
        else:
            launcher = shutil.which("python")
            if not launcher:
                raise RuntimeError("Python 3.10 or newer is needed for the backend. Install Python and run Nemu3D again.")
            create = [launcher, "-m", "venv", str(root / ".venv")]
        run_setup(create, root, logs / "setup.log", "Creating the Python environment…", set_status, stop_event)

    check = subprocess.run([str(venv_python), "-c", "import " + ",".join(REQUIRED_MODULES)], cwd=root,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
    if check.returncode:
        run_setup([str(venv_python), "-m", "pip", "install", "-r", str(root / "backend" / "requirements.txt")],
                  root, logs / "setup.log", "Installing backend packages…", set_status, stop_event)
    return venv_python


def ensure_frontend(root: Path, logs: Path, set_status, stop_event: threading.Event) -> None:
    npm = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm:
        raise RuntimeError("Node.js and npm are required. Install the current Node.js LTS release, then run Nemu3D again.")
    vite = root / "frontend" / "node_modules" / "vite" / "bin" / "vite.js"
    if not vite.exists():
        run_setup([os.environ.get("COMSPEC", "cmd.exe"), "/c", "npm.cmd", "install"],
                  root / "frontend", logs / "setup.log", "Installing website packages…", set_status, stop_event)


def wait_for(url: str, process: subprocess.Popen, timeout: float, stop_event: threading.Event) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and not stop_event.is_set():
        if process.poll() is not None:
            return False
        if responds(url):
            return True
        stop_event.wait(0.4)
    return False


class Launcher:
    def __init__(self):
        self.root = root_dir()
        self.logs = self.root / "logs"
        self.logs.mkdir(exist_ok=True)
        self.stop_event = threading.Event()
        self.process_lock = threading.Lock()
        self.processes: list[subprocess.Popen] = []
        self.closed = False

        self.window = tk.Tk()
        self.window.title("Nemu3D")
        self.window.geometry("440x220")
        self.window.resizable(False, False)
        self.window.protocol("WM_DELETE_WINDOW", self.stop)
        self.window.configure(bg="#10191d")

        ttk.Style(self.window).configure("Title.TLabel", font=("Segoe UI", 16, "bold"))
        ttk.Style(self.window).configure("Status.TLabel", font=("Segoe UI", 10))
        self.title = ttk.Label(self.window, text="Nemu3D", style="Title.TLabel")
        self.title.pack(anchor="w", padx=22, pady=(20, 4))
        self.status = tk.StringVar(value="Preparing the local services…")
        ttk.Label(self.window, textvariable=self.status, style="Status.TLabel", wraplength=395).pack(anchor="w", padx=22, pady=(3, 8))
        self.detail = tk.StringVar(value="The website will open when the backend and viewer are ready.")
        ttk.Label(self.window, textvariable=self.detail, wraplength=395, foreground="#748581").pack(anchor="w", padx=22, pady=(0, 10))

        row = ttk.Frame(self.window)
        row.pack(fill="x", padx=22, pady=8)
        self.open_button = ttk.Button(row, text="Open website", command=lambda: webbrowser.open(WEB_URL, new=2), state="disabled")
        self.open_button.pack(side="left")
        self.stop_button = ttk.Button(row, text="Stop services and close", command=self.stop)
        self.stop_button.pack(side="right")
        ttk.Label(self.window, text="Local research visualization · Not for clinical use", foreground="#647571").pack(anchor="w", padx=22)

        threading.Thread(target=self.start_services, daemon=True).start()

    def set_status(self, message: str) -> None:
        if not self.closed:
            try:
                self.window.after(0, self.status.set, message)
            except tk.TclError:
                pass

    def set_detail(self, message: str) -> None:
        if not self.closed:
            try:
                self.window.after(0, self.detail.set, message)
            except tk.TclError:
                pass

    def add_process(self, args: list[str], cwd: Path, logfile: Path) -> subprocess.Popen:
        if self.stop_event.is_set():
            raise InterruptedError("Startup cancelled")
        with self.process_lock:
            if self.stop_event.is_set():
                raise InterruptedError("Startup cancelled")
            output = logfile.open("a", encoding="utf-8")
            try:
                process = subprocess.Popen(args, cwd=cwd, stdin=subprocess.DEVNULL, stdout=output,
                                           stderr=subprocess.STDOUT, creationflags=NO_WINDOW | NEW_PROCESS_GROUP)
            finally:
                output.close()
            self.processes.append(process)
        return process

    def start_services(self) -> None:
        try:
            required = [self.root / "backend" / "api.py", self.root / "frontend" / "package.json",
                        self.root / "models" / "xray-bodypart-classifier" / "model.onnx",
                        self.root / "assets" / "z-anatomy" / "skeleton.glb",
                        self.root / "assets" / "z-anatomy" / "mesh_inventory.json"]
            missing = [str(path.relative_to(self.root)) for path in required if not path.exists()]
            if missing:
                raise RuntimeError("Project files missing beside Nemu3D.exe:\n" + "\n".join(missing))

            backend_busy, frontend_busy = port_busy(8001), port_busy(5173)
            if backend_busy and frontend_busy and responds(API_URL) and responds(WEB_URL):
                webbrowser.open(WEB_URL, new=2)
                self.set_status("Nemu3D is already running.")
                self.set_detail("Opened the running website. Its original launcher controls the services.")
                self.window.after(0, self.open_button.configure, {"state": "normal"})
                self.window.after(0, self.stop_button.configure, {"text": "Close"})
                return
            if backend_busy or frontend_busy:
                raise RuntimeError("Port 8001 or 5173 is already in use by another service. Close that service and try again.")

            python = ensure_python(self.root, self.logs, self.set_status, self.stop_event)
            ensure_frontend(self.root, self.logs, self.set_status, self.stop_event)
            if self.stop_event.is_set():
                raise InterruptedError("Startup cancelled")

            self.set_status("Starting the DICOM and AI service…")
            backend = self.add_process([str(python), "-m", "uvicorn", "backend.api:app", "--host", "127.0.0.1", "--port", "8001"],
                                      self.root, self.logs / "backend.log")
            if not wait_for(API_URL, backend, 120, self.stop_event):
                if self.stop_event.is_set(): raise InterruptedError("Startup cancelled")
                raise RuntimeError(f"Backend did not start. See {self.logs / 'backend.log'}.")

            self.set_status("Starting the website…")
            frontend = self.add_process([os.environ.get("COMSPEC", "cmd.exe"), "/c", "npm.cmd", "run", "dev", "--",
                                         "--host", "127.0.0.1", "--port", "5173", "--strictPort"],
                                        self.root / "frontend", self.logs / "frontend.log")
            if not wait_for(WEB_URL, frontend, 120, self.stop_event):
                if self.stop_event.is_set(): raise InterruptedError("Startup cancelled")
                raise RuntimeError(f"Website did not start. See {self.logs / 'frontend.log'}.")
            if self.stop_event.is_set():
                raise InterruptedError("Startup cancelled")
            webbrowser.open(WEB_URL, new=2)
            self.set_status("Nemu3D is running.")
            self.set_detail("Keep this window open while using the website. Use Stop services and close when finished.")
            self.window.after(0, self.open_button.configure, {"state": "normal"})
        except InterruptedError:
            self.stop_all()
        except Exception as exc:
            self.stop_all()
            if not self.stop_event.is_set():
                self.set_status("Nemu3D could not start.")
                self.set_detail(f"{exc}\n\nLogs: {self.logs}")
                self.window.after(0, self.stop_button.configure, {"text": "Close"})

    def stop_all(self) -> None:
        with self.process_lock:
            processes = list(reversed(self.processes))
            self.processes.clear()
        for process in processes:
            stop_process(process)

    def stop(self) -> None:
        if self.closed:
            return
        self.closed = True
        self.stop_event.set()
        try:
            self.status.set("Stopping local services…")
            self.stop_button.configure(state="disabled")
        except tk.TclError:
            pass
        def finish():
            self.stop_all()
            try:
                self.window.after(0, self.window.destroy)
            except tk.TclError:
                pass
        threading.Thread(target=finish, daemon=True).start()

    def run(self) -> None:
        self.window.mainloop()


def main() -> int:
    try:
        Launcher().run()
        return 0
    except Exception as exc:
        try:
            from tkinter import messagebox
            messagebox.showerror("Nemu3D could not start", str(exc))
        except Exception:
            pass
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

import base64, configparser, ctypes, hashlib, os, platform, psutil, pymysql, pystray, re, shutil, signal, socket, subprocess, sys, threading, time, tkinter as tk, win32api, winerror, win32event, winshell, zipfile, tempfile
from cryptography.fernet import Fernet,InvalidToken
from datetime import datetime
from PIL import Image
from tkinter import ttk, filedialog, messagebox, simpledialog
from zeroconf import Zeroconf, ServiceInfo, NonUniqueNameException
from pathlib import Path
import json
import urllib.request
import traceback
import webbrowser

if getattr(sys, "frozen", False):
    PROJECT_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))

PROJECT_NAME = os.path.basename(os.path.normpath(PROJECT_DIR))
LAUNCHER_CONFIG_PATH = os.path.join(PROJECT_DIR, "launcher.config")
SERVER_LOG_PATH = os.path.join(PROJECT_DIR, "server_logs")
SERVER_BACKUP_PATH = os.path.join(PROJECT_DIR, "server_backup")
ENV_PATH = os.path.join(PROJECT_DIR, ".env")
VERSION_PATH = os.path.join(PROJECT_DIR, ".version")
BOOT_TASK_NAME = "Server_PAQN"
INSTANCE_EVENT_PREFIX = "Global\\PAQNLauncherShow_"

class EnvFileNotFoundError(Exception):
    pass

class DBConfigUI:
    def __init__(self, root):
        self.root = root
        self.project_path = os.path.abspath(PROJECT_DIR)
        self.django_application=None
        self.secret_key=None
        self.database_name=None
        self.database_host=None
        self.database_port=None
        self.database_user=None
        self.database_password=None
        self.server_script=None
        self.server_host="127.0.0.1"
        self.server_port=None
        self.server_hostname=None
        try:
            self.getEnv()
        except EnvFileNotFoundError as e:
            try:
                result = ctypes.windll.user32.MessageBoxW(
                    0,
                    f"{e}\n\nWould you like to install the environment configuration?",
                    "Accounting System - .env Setup",
                    0x24 
                )
                if result == 6:
                    self.createEnv()
            except Exception:
                pass
            sys.exit(1)

        except ValueError as e:
            message = (
                f"{e}\n\n"
                "Please update .env file "
                "and restart the launcher."
            )
            try:
                ctypes.windll.user32.MessageBoxW(0, message, "Accounting System - Configuration Error", 0x10)
            except Exception:
                pass
            sys.exit(1)
        self.server_log = None
        if "--autostart" not in sys.argv:
            if not self.acquire_instance_lock():
                self.root.destroy()
                return

        self.project_name = PROJECT_NAME
        self.root.title(self.project_name)
        self.root.protocol("WM_DELETE_WINDOW", self.hide_window)
        self.tray_loading = False
        self.venv_exists = False
        self.cancel_setup = False

        self.config = configparser.ConfigParser()
        
        self.active_db = tk.StringVar()
        self.project_path = tk.StringVar()
        self.venv_path = tk.StringVar() 

        self.server_process = None
        self.server_pid = None
        self.server_error = ""

        self.create_widgets()
        self.load_config()
        if not self.project_path or not self.project_path.get():
            return

        if self.is_server_running():
            self.disable_controls()
            self.server_controls()

        os.makedirs(SERVER_LOG_PATH, exist_ok=True)
            
        self.root.after(500, self.check_auto_run)
                        
    def createEnv(self):
        env_path = os.path.join(
            os.path.dirname(sys.executable) if getattr(sys, "frozen", False)
            else os.path.dirname(os.path.abspath(__file__)),
            ".env"
        )

        try:
            if not os.path.exists(env_path):
                with open(env_path, "w", encoding="utf-8") as f:
                    f.write(
                        "DJANGO_APPLICATION=Accounting\n"
                        "DEFAULT_USER_PASSWORD=\n"
                        "SECRET_KEY=\n"
                        "SALT_KEY=\n"
                        "DATABASE_NAME=\n"
                        "DATABASE_HOST=\n"
                        "DATABASE_PORT=\n"
                        "DATABASE_USER=\n"
                        "DATABASE_PASSWORD=\n"
                        "SERVER_HOSTNAME=\n"
                        "ALLOWED_HOSTS=127.0.0.1,localhost\n"
                        "CSRF_TRUSTED_ORIGINS=http://127.0.0.1:8000,http://localhost:8000\n"
                        "CORS_ALLOWED_ORIGINS=\n"
                        "SERVER_SCRIPT=\n"
                    )
                self.show_info("Accounting System - .env Setup",
                               "File created within the folder.\n\n"
                               "Configure the .env and restart the launcher.")
        except Exception as e:
            self.show_error("Accounting System - .env Setup",f"Cannot create .env file, you must manually add it. \n{e}")

    def refreshEnv(self):
        self.getEnv()
        self.root.after(0, lambda: self.update_mysql_fields())

    def getEnv(self):
        env_path=ENV_PATH
        if not os.path.exists(env_path):
            raise EnvFileNotFoundError(f".env file not found: \n\n{env_path}")
        
        with open(env_path,"r",encoding="utf-8") as f:
            django_application=None
            default_user_password=None
            secret_key=None
            salt_key=None
            server_script=None
            server_hostname=None
            database_name=None
            database_host=None
            database_port=None
            database_user=None
            database_password=None
            for line in f:
                line=line.strip()
                if line.startswith("DJANGO_APPLICATION"):
                    django_application=line.split("=",1)[1].strip().strip('"').strip("'")
                if line.startswith("DEFAULT_USER_PASSWORD="):
                    default_user_password=line.split("=",1)[1].strip().strip('"').strip("'")
                if line.startswith("SECRET_KEY="):
                    secret_key=line.split("=",1)[1].strip().strip('"').strip("'")
                if line.startswith("SALT_KEY="):
                    salt_key=line.split("=",1)[1].strip().strip('"').strip("'")
                if line.startswith("SERVER_SCRIPT"):
                    server_script=line.split("=",1)[1].strip().strip('"').strip("'")
                if line.startswith("SERVER_HOSTNAME="):
                    server_hostname=line.split("=",1)[1].strip().strip('"').strip("'")
                if line.startswith("DATABASE_NAME"):
                    database_name=line.split("=",1)[1].strip().strip('"').strip("'")
                if line.startswith("DATABASE_HOST"):
                    database_host=line.split("=",1)[1].strip().strip('"').strip("'")
                if line.startswith("DATABASE_PORT"):
                    database_port=line.split("=",1)[1].strip().strip('"').strip("'")
                if line.startswith("DATABASE_USER"):
                    database_user=line.split("=",1)[1].strip().strip('"').strip("'")
                if line.startswith("DATABASE_PASSWORD"):
                    database_password=line.split("=",1)[1].strip().strip('"').strip("'")

            if not django_application:
                raise ValueError("Django application cannot be empty.")
            if not default_user_password:
                raise ValueError("Default user password cannot be empty.")
            if not salt_key:
                raise ValueError("Salt key cannot be empty.")
            if not server_script:
                raise ValueError("Server script cannot be empty.")
            
            self.django_application = django_application
            self.secret_key = secret_key
            self.server_hostname = server_hostname
            self.database_name=database_name
            self.database_host=database_host
            self.database_port=database_port
            self.database_user=database_user
            self.database_password=database_password
            self.server_script=server_script

    def acquire_instance_lock(self):
        project_key = hashlib.sha256(self.project_path.lower().encode("utf-8")).hexdigest()

        self.instance_mutex_name = f"Global\\PAQNLauncher_{project_key}"
        self.instance_event_name = f"{INSTANCE_EVENT_PREFIX}{project_key}"

        ERROR_ALREADY_EXISTS = 183

        self.instance_mutex = ctypes.windll.kernel32.CreateMutexW(
            None,
            False,
            self.instance_mutex_name
        )

        if not self.instance_mutex:
            return False

        if ctypes.windll.kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
            event = ctypes.windll.kernel32.OpenEventW(
                0x0002,
                False,
                self.instance_event_name
            )

            if event:
                ctypes.windll.kernel32.SetEvent(event)
                ctypes.windll.kernel32.CloseHandle(event)

            return False
    
        self.instance_event = ctypes.windll.kernel32.CreateEventW(
            None,
            False,
            False,
            self.instance_event_name
        )

        if not self.instance_event:
            ctypes.windll.kernel32.CloseHandle(self.instance_mutex)
            return False
    
        threading.Thread(target=self._instance_event_listener,daemon=True).start()
        return True

    def _instance_event_listener(self):
        WAIT_OBJECT_0 = 0

        while True:
            if not getattr(self, "instance_event", None):
                return

            result = ctypes.windll.kernel32.WaitForSingleObject(
                self.instance_event,
                0xFFFFFFFF
            )

            if result != WAIT_OBJECT_0:
                return

            self.root.after(0, self._show_existing_instance)

    def _show_existing_instance(self):
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.attributes("-topmost", True)
            self.root.after(100, lambda: self.root.attributes("-topmost", False))
            self.root.focus_force()

            if hasattr(self, "tray_icon") and self.tray_icon:
                try:
                    self.tray_icon.stop()
                except Exception:
                    pass

                self.tray_icon = None

        except Exception as e:
            self._append_log(f"[INSTANCE] Failed to show existing instance: {e}\n")

    def close_application(self):
        try:
            if getattr(self, "instance_event", None):
                ctypes.windll.kernel32.CloseHandle(self.instance_event)
                self.instance_event = None
        except Exception:
            pass

        try:
            if getattr(self, "instance_mutex", None):
                ctypes.windll.kernel32.CloseHandle(self.instance_mutex)
                self.instance_mutex = None
        except Exception:
            pass
        self.root.destroy()

    def on_close(self):
        self.toggle_server_off()
        self.close_application()
        
    def add_button(self, parent, text, command, **kwargs):
        options = {
            "relief": "flat",
            "bd": 0,
            "padx": 10,
            "pady": 5,
            "cursor": "hand2",
            "bg": "#e5e5e5",
            "activebackground": "#d5d5d5",
            "fg": "black"
        }
        options.update(kwargs)

        return tk.Button(
            parent,
            text=text,
            command=command,
            **options
        )
    
    def add_text(self, parent, textvariable=None, **kwargs):
        options = {
            "relief": "flat",
            "bd": 0,
            "highlightthickness": 0,
            "bg": "white",
            "fg": "black",
            "insertbackground": "black"
        }
        options.update(kwargs)

        return tk.Entry(
            parent,
            textvariable=textvariable,
            **options
        )
    
    def add_radio(self, parent, text, variable, value, command=None, **kwargs):
        options = {
            "relief": "flat",
            "bd": 0,
            "highlightthickness": 0,
            "bg": self.root.cget("bg"),
            "fg": "black",
            "activebackground": self.root.cget("bg"),
            "activeforeground": "black",
            "selectcolor": self.root.cget("bg"),
            "cursor": "hand2",
            "padx": 2,
            "pady": 0
        }
        options.update(kwargs)

        return tk.Radiobutton(
            parent,
            text=text,
            variable=variable,
            value=value,
            command=command,
            **options
        )

    def create_widgets(self):
        frame_toggle = ttk.Frame(self.root)
        frame_toggle.pack(fill="x", padx=10, pady=5)
        self.auto_run = tk.BooleanVar()
        self.auto_run_checkbox = tk.Checkbutton(frame_toggle,text="Auto Run on Startup",variable=self.auto_run,command=self.toggle_startup,relief="flat",bd=0,bg=self.root.cget("bg"),activebackground=self.root.cget("bg"),selectcolor=self.root.cget("bg"),cursor="hand2")
        self.auto_run_checkbox.pack(side="left", padx=5)
        self.run_button = self.add_button(frame_toggle, "Start", self.toggle_server,bg="#198754", fg="white",activebackground="#157347", activeforeground="white")
        self.run_button.pack(side="right", padx=5)
        self.restart_button = self.add_button(frame_toggle, "Restart", self.toggle_restart)
        self.restart_button.pack(side="right", padx=5)
        self.log_button = self.add_button(frame_toggle, "Show Logs", self.toggle_logs)
        self.log_button.pack(side="right", padx=5)
        self.update_button = self.add_button(frame_toggle, "Update", self.update)
        self.update_button.pack(side="right", padx=5)
        self.github_button = self.add_button(frame_toggle, "Github", self.github)
        self.github_button.pack(side="right", padx=5)

        frame_venv = ttk.Frame(self.root)
        frame_venv.pack(fill="x", padx=10, pady=5)
        ttk.Label(frame_venv, text="Venv Path:", width=15).pack(side="left")
        self.venv_entry = self.add_text(frame_venv, textvariable=self.venv_path)
        self.venv_entry.pack(side="left", fill="x", expand=True, padx=10)
        self.venv_entry.config(state="disabled")
        venv_btn_frame = ttk.Frame(frame_venv)
        venv_btn_frame.pack(side="right")
        self.venv_browse_button = self.add_button(venv_btn_frame, "Browse", self.browse_venv)
        self.venv_browse_button.pack(side="left", padx=5)
        self.venv_install_button = self.add_button(venv_btn_frame, "Create", self.install_venv)
        self.venv_install_button.pack(side="left", padx=5)
        
        frame_top = ttk.Frame(self.root)
        frame_top.pack(fill="x", pady=10)

        radio_frame = ttk.Frame(frame_top)
        radio_frame.pack(side="left", padx=10)
        self.mysql_radio = self.add_radio(radio_frame, "MySQL", self.active_db, "mysql", self.switch_mode)
        self.mysql_radio.pack(side="left", padx=5)
        self.sqlite_radio = self.add_radio(radio_frame, "SQLite3", self.active_db, "sqlite", self.switch_mode)
        self.sqlite_radio.pack(side="left", padx=5)

        self.frame_main = ttk.Frame(self.root)
        self.frame_main.pack(padx=10, pady=10)

        self.mysql_frame = ttk.Frame(self.frame_main, width=800, height=150)
        self.mysql_frame.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.mysql_frame.grid_propagate(False)
        self.mysql_frame.columnconfigure(0, weight=0)
        self.mysql_frame.columnconfigure(1, weight=1)

        self.mysql_fields = {}
        mysql_labels = ["Name", "User", "Host", "Port"]
        for i, field in enumerate(mysql_labels):
            ttk.Label(self.mysql_frame, text=field, width=20, anchor="w").grid(row=i, column=0, sticky="w")
            entry = self.add_text(self.mysql_frame, width=100)
            entry.grid(row=i, column=1, pady=2, sticky="ew")
            self.mysql_fields[field.lower()] = entry

        self.create_button = self.add_button(self.mysql_frame, "Create", self.create_mysql, width=25)
        self.create_button.grid(row=0, column=2, padx=5)

        self.export_button = self.add_button(self.mysql_frame, "Export to SQLite3", self.export_mysql, width=25)
        self.export_button.grid(row=1, column=2, padx=5)

        self.backup_button = self.add_button(self.mysql_frame, "Create Dump", self.export_mysql_dump, width=25)
        self.backup_button.grid(row=2, column=2, padx=5)

        self.restore_button = self.add_button(self.mysql_frame, "Restore Dump", self.restore_mysql_dump, width=25)
        self.restore_button.grid(row=3, column=2, padx=5)
    
        self.sqlite_frame = ttk.Frame(self.frame_main, width=800, height=150)
        self.sqlite_frame.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.sqlite_frame.grid_propagate(False)
        self.sqlite_frame.columnconfigure(0, weight=0)
        self.sqlite_frame.columnconfigure(1, weight=1)

        ttk.Label(self.sqlite_frame, text="Database", width=20).grid(row=0, column=0, sticky="w")
        self.sqlite_db_list = ttk.Combobox(self.sqlite_frame, width=100)
        self.sqlite_db_list.grid(row=0, column=1, pady=2, sticky="ew")

        self.remove_button = self.add_button(self.sqlite_frame, "Remove", self.remove_db)
        self.remove_button.grid(row=0, column=2, padx=3)
        self.rename_button = self.add_button(self.sqlite_frame, "Rename", self.rename_db)
        self.rename_button.grid(row=0, column=3, padx=3)
        self.upload_button = self.add_button(self.sqlite_frame, "Import", self.upload_db)
        self.upload_button.grid(row=0, column=4, padx=3)

        ttk.Label(self.sqlite_frame, text="Warning", width=20).grid(row=1, column=0, sticky="w")
        ttk.Label(self.sqlite_frame, text="Do not use SQLite3 as primary database.").grid(row=1, column=1, pady=10, sticky="w")

        self.log_frame = ttk.Frame(self.root)
        self.log_text = tk.Text(self.log_frame, height=30, state="disabled", bg="black", fg="green", font=("Consolas", 9))
        self.log_text.pack(fill="both", expand=True)

        self.switch_mode()

    def hide_window(self):
        if self.is_server_running():
            self.root.withdraw()
            self.show_tray_icon()
        else:
            confirmation = self.ask_yes_no(
                "Confirm Exit",
                "The server is not running.\n\n"
                "Are you sure you want to exit?",
                default="no"
            )
            if not confirmation:
                return

            self.close_application()

    def show_window(self, icon=None, item=None):
        self.root.after(0, self.root.deiconify)
        if hasattr(self, "tray_icon") and self.tray_icon:
            self.tray_icon.stop()
            self.tray_icon = None
    
    def toggle_logs(self,log=None):
        if log:
            try:
                if log == "open":
                    self.log_frame.pack(fill="both", expand=True, padx=10, pady=5)
                    self.log_button.config(text="Hide Logs")
                elif log == "close":
                    self.log_frame.pack_forget()
                    self.log_button.config(text="Show Logs")
            except Exception:
                pass
        else:
            if self.log_frame.winfo_ismapped():
                self.log_frame.pack_forget()
                self.log_button.config(text="Show Logs")
            else:
                self.log_frame.pack(fill="both", expand=True, padx=10, pady=5)
                self.log_button.config(text="Hide Logs")

    def github(self):
        webbrowser.open("https://github.com/zxcvasdfqwer1234/AccountingSystem")
    
    def check_update(self):
        repo = "zxcvasdfqwer1234/AccountingSystem"
        current_version = VERSION_PATH
        current = "Unknown"
        if os.path.exists(current_version):
            with open(current_version,"r",encoding="utf-8") as f:
                for line in f:
                    line=line.strip()
                    current = line

        try:
            request = urllib.request.Request(
                f"https://api.github.com/repos/{repo}/releases/latest",
                headers={"User-Agent": "AccountingSystem-Updater"}
            )

            with urllib.request.urlopen(request, timeout=15) as response:
                release = json.loads(response.read().decode("utf-8"))

            asset = next(
                (
                    item for item in release.get("assets", [])
                    if re.fullmatch(r"AccountingSystem_v(\d{8}_\d{6})\.zip", item["name"])
                ),
                None
            )

            if not asset:
                raise ValueError("No valid release ZIP found.")

            version = re.fullmatch(
                r"AccountingSystem_v(\d{8}_\d{6})\.zip",
                asset["name"]
            ).group(1)

            github_hash = asset.get("digest", "")

            if not re.fullmatch(r"sha256:[a-fA-F0-9]{64}", github_hash):
                raise ValueError("GitHub release does not contain a valid SHA256 digest.")

            if re.fullmatch(r"\d{8}_\d{6}", current):
                if int(version.replace("_", "")) <= int(current.replace("_", "")):
                    self._append_log("[UPDATE] Already up to date.\n")
                    return False

            self._append_log(f"[UPDATE] Installed version: {current or 'None'}\n")
            self._append_log(f"[UPDATE] Latest version: {version}\n")
            self._append_log("[UPDATE] New update available.\n")
            return True

        except Exception as e:
            self._append_log(f"[UPDATE CHECK ERROR] {e}\n")
            return False
        
    def update(self):
        latest = self.check_update()
        if not latest:
            self.show_info("Accounting System Updater","No updates available.")
            return
        
        confirmation = self.ask_yes_no(
            "Accounting System Updater",
            "An update will be installed.\n\n"
            "The server will be stopped and the launcher will close.\n"
            "Do you want to continue?")

        if not confirmation:
            return
        
        app_dir = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
        source_dir = sys._MEIPASS if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
        
        try:
            updater = os.path.join(source_dir, "update.bat")
            target = os.path.join(app_dir, "update.bat")

            shutil.copy2(updater, target)

            subprocess.Popen(
                ["cmd.exe", "/c", "start", "", "update.bat"],
                cwd=app_dir,
                creationflags=subprocess.CREATE_NEW_CONSOLE
            )

            self.on_close()
            sys.exit(0)

        except Exception as e:
            self.show_error("Updater Error", str(e))

    def disable_controls(self):
        self.run_button.config(
            bg="#ffc107",
            fg="black",
            activebackground="#e0a800",
            activeforeground="black",
            state="disabled",
            text="Wait"
            )
        self.toggle_logs("open")
        self.restart_button.config(state="disabled")
        self.venv_entry.config(state="disabled")
        self.venv_browse_button.config(state="disabled")
        self.venv_install_button.config(state="disabled")
        self.mysql_radio.config(state="disabled")
        self.sqlite_radio.config(state="disabled")

        for field in self.mysql_fields.values():
            field.config(state="disabled")

        self.sqlite_db_list.config(state="disabled")

        self.remove_button.config(state="disabled")
        self.rename_button.config(state="disabled")
        self.upload_button.config(state="disabled")

        self.create_button.config(state="disabled")
        self.export_button.config(state="disabled")
        self.backup_button.config(state="disabled")
        self.restore_button.config(state="disabled")

    def enable_controls(self):
        if self.is_server_running(): 
            self.server_controls()
            return

        self.run_button.config(
            bg="#198754",
            fg="white",
            activebackground="#157347",
            activeforeground="white",
            state="normal",
            text="Start"
            )
        self.toggle_logs("close")
        self.restart_button.config(state="disabled")
        self.venv_entry.config(state="disabled")
        self.venv_browse_button.config(state="normal")
        self.venv_install_button.config(state="normal")
        self.mysql_radio.config(state="normal")
        self.sqlite_radio.config(state="normal")

        for field in self.mysql_fields.values():
            field.config(state="disabled")

        self.sqlite_db_list.config(state="readonly")

        self.remove_button.config(state="normal")
        self.rename_button.config(state="normal")
        self.upload_button.config(state="normal")

        self.create_button.config(state="normal")
        self.export_button.config(state="normal")
        self.backup_button.config(state="normal")
        self.restore_button.config(state="normal")

    def server_controls(self):
        self.run_button.config(
            bg="#dc3545",
            fg="white",
            activebackground="#bb2d3b",
            activeforeground="white",
            state="normal",
            text="Stop"
            )
        self.toggle_logs("open")
        self.restart_button.config(state="normal")
        self.export_button.config(state="normal")
        self.backup_button.config(state="normal")
        self.root.title(
            f"{self.project_name} Server is running : "
            f"{self.server_script}"
        )

    def get_paths(self):
        project_dir = PROJECT_DIR
        
        if not project_dir:
            return None, None

        if not os.path.exists(os.path.join(project_dir, "manage.py")):
            return None, None

        django_application = self.django_application
        
        if not django_application:
            return None, None
        
        config_path = os.path.join(project_dir, "launcher.config")
        if not os.path.exists(config_path):
            open(config_path, "a").close()
        db_path = os.path.join(project_dir, "server_sqlite3")
        os.makedirs(db_path, exist_ok=True)

        return config_path, db_path
    
    def load_config(self):
        self.project_path.set(PROJECT_DIR)
        config_path, db_path = self.get_paths()

        if not config_path or not db_path:
            self.root.title("Project path is invalid")
            self.log_button.config(state="disabled")
            self.disable_controls()
            self.project_path = None
            self.update_button.config(text="Install")
            self.show_error("Error", 
                            "Project path is invalid or not yet installed. \n"
                            "Click install to install the project."
                            )
            return
        
        if not os.path.exists(config_path):
            return
        self.config.read(config_path)
         
        try:
            if "venv" in self.config:
                venv_path = self.config["venv"].get("venv_path", "")
                self.venv_path.set(venv_path)
                venv_python = os.path.join(venv_path,"Scripts","python.exe")
                if os.path.isfile(venv_python):
                    self.venv_exists = True
                    self.venv_install_button.config(text="Refresh")
                else:
                    self.venv_exists = False
                    self.venv_install_button.config(text="Create")

            active = "mysql"
            database_name = self.database_name
            if not database_name:
                database_name = ""
            self.mysql_fields["name"].delete(0, tk.END)
            self.mysql_fields["name"].insert(0, self.database_name)
            database_host = self.database_host
            if not database_host:
                database_host = ""
            self.mysql_fields["host"].delete(0, tk.END)
            self.mysql_fields["host"].insert(0, self.database_host)
            database_port = self.database_port
            if not database_port:
                database_port = ""
            self.mysql_fields["port"].delete(0, tk.END)
            self.mysql_fields["port"].insert(0, self.database_port)
            database_user = self.database_user
            if not database_user:
                database_user = ""
            self.mysql_fields["user"].delete(0, tk.END)
            self.mysql_fields["user"].insert(0, self.database_user)
            if "database" in self.config:
                active = self.config["database"].get("active", "mysql")
                sqlite_name = self.config["database"].get("sqlite","")
                if sqlite_name:
                    sqlite_file = os.path.join(db_path, sqlite_name)
                    if os.path.exists(sqlite_file):
                        self.sqlite_db_list.set(sqlite_name)
                        
            self.active_db.set(active)
            self.switch_mode()
        except Exception as e:
            self._append_log(f"[ERROR] : {e}\n")

    def save_config(self):
            if "database" not in self.config:
                self.config["database"] = {}
            self.config["database"]["active"] = self.active_db.get()
            config_path, db_path = self.get_paths()
                    
            if not config_path or not db_path:
                self.show_error("Error", "Project path is invalid")
                return
            try:
                if self.active_db.get() == "sqlite":
                    db_name = self.sqlite_db_list.get()
                    if not db_name:
                        self.show_error("Error", "No SQLite database selected")
                        return
                    sqlite_file = os.path.join(db_path, db_name)
                    if not os.path.exists(sqlite_file):
                        self.show_error("Error", f"SQLite database '{db_name}' not found")
                        return
                    
                    self.config["database"]["sqlite"] = db_name
                    
            except Exception as e:
                self.show_error("Error", str(e))
            finally:
                config_path, _ = self.get_paths()
                if config_path:
                    with open(config_path, "w") as f:
                        self.config.write(f)
                else:
                    self.show_error("Error", "Config path is invalid, cannot save.")

    def update_mysql_fields(self):
        database_name = self.database_name
        if not database_name:
            database_name = ""
        self.mysql_fields["name"].config(state="normal")
        self.mysql_fields["name"].delete(0, tk.END)
        self.mysql_fields["name"].insert(0, database_name)
        self.mysql_fields["name"].config(state="disabled")
        database_host = self.database_host
        if not database_host:
            database_host = ""
        self.mysql_fields["host"].config(state="normal")
        self.mysql_fields["host"].delete(0, tk.END)
        self.mysql_fields["host"].insert(0, database_host)
        self.mysql_fields["host"].config(state="disabled")
        database_port = self.database_port
        if not database_port:
            database_port = ""
        self.mysql_fields["port"].config(state="normal")
        self.mysql_fields["port"].delete(0, tk.END)
        self.mysql_fields["port"].insert(0, database_port)
        self.mysql_fields["port"].config(state="disabled")
        database_user = self.database_user
        if not database_user:
            database_user = ""
        self.mysql_fields["user"].config(state="normal")
        self.mysql_fields["user"].delete(0, tk.END)
        self.mysql_fields["user"].insert(0, database_user)
        self.mysql_fields["user"].config(state="disabled")
        
    def browse_venv(self):
        folder = filedialog.askdirectory(title="Select VENV root folder")
        if folder:
            self.venv_path.set(folder)

            ui_config = configparser.ConfigParser()
            ui_config.read(LAUNCHER_CONFIG_PATH)

            if "venv" not in ui_config:
                ui_config["venv"] = {}
            ui_config["venv"]["venv_path"] = folder

            with open(LAUNCHER_CONFIG_PATH, "w") as f:
                ui_config.write(f)

            self.load_config()
            return folder
        else:
            return None
        
    def install_venv(self, silent=False, boot=False):
        if not boot:
            self.disable_controls()

        def get_python_313():
            candidates = []

            for exe_name in ["python", "python3", "py"]:
                exe = shutil.which(exe_name)
                if exe and exe not in candidates:
                    candidates.append(exe)

            for path_dir in os.environ.get("PATH", "").split(os.pathsep):
                try:
                    for fname in os.listdir(path_dir):
                        if fname.lower().startswith("python") and fname.lower().endswith(".exe"):
                            full = os.path.join(path_dir, fname)
                            if os.path.isfile(full) and full not in candidates:
                                candidates.append(full)
                except Exception:
                    continue

            for exe in candidates:
                try:
                    out = subprocess.check_output(
                            [exe, "--version"],
                            text=True,
                            stderr=subprocess.STDOUT,
                            creationflags=subprocess.CREATE_NO_WINDOW).strip()
                    
                    if out.startswith("Python 3.13.5"):
                        return exe
                except Exception:
                    continue
            return None

        def check_venv(venv_python):
            if os.path.isfile(venv_python):
                try:
                    proc = subprocess.run(
                        [venv_python, "--version"],
                        capture_output=True,
                        text=True,
                        creationflags=subprocess.CREATE_NO_WINDOW
                    )
                    version = (proc.stdout.strip() or proc.stderr.strip())
                    if proc.returncode == 0 and version == "Python 3.13.5":
                        self._append_log(f"[OK] VENV Python is working: {version}\n")
                        return True
                except Exception as e:
                    self._append_log(f"[ERROR] VENV Python check failed: {e}\n")
                    return False
            return False
        
        def refresh_venv():
            try:
                self._append_log("[WAIT] Checking VENV...\n")
                venv_path = self.venv_path.get().strip()
                if not venv_path:
                    if boot:
                        self._append_log("[BOOT] VENV path is not configured. Startup stopped.\n")
                    else:
                        self.show_error("VENV","Please select a VENV folder first.")
                        self.enable_controls()
                    self.venv_exists = False
                    return
                
                venv_python = os.path.join(venv_path,"Scripts","python.exe")
                venv_working = check_venv(venv_python)
                
                if not venv_working:
                    self._append_log("[WAIT] Checking for Python 3.13.5...\n")
                    python_exe = get_python_313()

                    if not python_exe:
                        if boot:
                            self._append_log("[BOOT] Python 3.13.5 not found. Startup stopped.\n")
                            self.venv_exists = False
                            return
                        
                        if silent:
                            self.venv_install_button.config(text="Create")
                            self.venv_exists = False
                            self.enable_controls()
                            return
                        
                        self._append_log("[ERROR] Python 3.13.5 not found ...\n")
                        self.show_error("Python Error","Python 3.13.5 cannot be found.")
                        self.enable_controls()
                        self.venv_exists = False
                        return
                        
                    self._append_log(f"[OK] Found Python 3.13.5 at {python_exe}\n")

                    if not boot:
                        if silent:
                            self.venv_install_button.config(text="Create")
                            self.enable_controls()
                            self.venv_exists = False
                            return
                        
                        self.show_info("VENV","VENV not yet created.")
                        install_venv = self.ask_yes_no("VENV not found","Create VENV?")
                        if not install_venv:
                            self.show_info("VENV","Aborted creation of venv.")
                            self.enable_controls()
                            self.venv_exists = False
                            return
                    else:
                        self._append_log("[BOOT] VENV not found.\n")

                    try:
                        os.makedirs(venv_path,exist_ok=True)
                    except Exception as e:
                        self.show_error("VENV Error",f"Cannot create VENV directory:\n\n"f"{venv_path}\n\n{e}")
                        return False
                    self._append_log(f"[WAIT] Creating VENV at: {venv_path}...\n")
                    try:
                        proc = subprocess.Popen(
                            [python_exe,"-m","venv",venv_path],
                            stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT,
                            text=True,
                            bufsize=1,
                            creationflags=(
                                subprocess.CREATE_NO_WINDOW
                                if platform.system() == "Windows"
                                else 0
                            )
                        )
                        for line in iter(proc.stdout.readline, ""):
                            if not line:
                                break
                            self._append_log(line)
                        returncode = proc.wait()
                        if returncode != 0:
                            self._append_log(f"[ERROR] Failed to create VENV. "f"Exit code: {returncode}\n")
                            self.enable_controls()
                            self.venv_exists = False
                            return
                    except Exception as e:
                        self._append_log(f"[ERROR] Failed to create VENV: {e}\n")
                        self.show_error("VENV Error",str(e))
                        self.enable_controls()
                        self.venv_exists = False
                        return
                    
                    if not os.path.isfile(venv_python):
                        self._append_log("[ERROR] VENV Python not found after creation: "f"{venv_python}\n")
                        self.show_error("VENV Error","VENV creation failed.\n\n"f"Expected Python:\n{venv_python}")
                        self.enable_controls()
                        self.venv_exists = False
                        return
                    venv_working = check_venv(venv_python)
                    if not venv_working:
                        self._append_log("[ERROR] Failed to create VENV.n")
                        self.venv_exists = False
                        return
                    self._append_log(f"[OK] VENV ready: {venv_python}\n")
                
                self._append_log(f"[WAIT] Checking for requirements.txt\n")
                requirement_path = self.project_path.get().strip()
                django_application = self.django_application
                if not requirement_path or not django_application:
                    self._append_log("[ERROR] Project path is not configured.\n")
                    self.enable_controls()
                    self.venv_exists = False
                    return
                requirement_txt = os.path.join(requirement_path,"requirements.txt")
                if not os.path.isfile(requirement_txt):
                    if boot:
                        self._append_log("[BOOT] requirements.txt not found. Startup stopped.\n")
                    else:
                        self.show_info("Requirements.txt","Requirements.txt not found.")
                        self.enable_controls()
                    self.venv_exists = False
                    return
                self._append_log(f"[OK] Found requirements.txt\n")
                self._append_log("[WAIT] Checking installed dependencies...\n")
                proc = self.run_in_venv(["python","-m","pip","install","-r",f"'{requirement_txt}'"])
                if not proc:
                    self._append_log("[ERROR] Failed to check dependencies.\n")
                    self.enable_controls()
                    self.venv_exists = False
                    return
                proc.wait()
                if proc.returncode != 0:
                    self._append_log(f"[ERROR] Dependency installation failed. Exit code: {proc.returncode}\n")
                    self.enable_controls()
                    self.venv_exists = False
                    return
                self._append_log("[OK] Dependencies are ready.\n")
                self.enable_controls()
                self.venv_exists = True
                return

            except Exception as e:
                self.show_error("Error",str(e))
                self._append_log(f"[ERROR] {e}\n")
                self.enable_controls()
                self.venv_exists = False
                return
            
            finally:
                if boot:
                    self.toggle_server(boot=True)
                else:
                    self.refreshEnv()
                    self.load_config()
        threading.Thread(target=refresh_venv, daemon=True).start()

    @staticmethod
    def configure_startup(enable):
        exe = sys.executable
        script = os.path.abspath(sys.argv[0])
        boot_task_name = get_boot_task_name()

        if exe.lower().endswith(("python.exe", "pythonw.exe")):
            command = f'"{exe}" "{script}" --autostart'
        else:
            command = f'"{exe}" --autostart'

        if enable:
            args = [
                "schtasks",
                "/Create",
                "/TN", boot_task_name,
                "/TR", command,
                "/SC", "ONSTART",
                "/RU", "SYSTEM",
                "/RL", "HIGHEST",
                "/F"
            ]
        else:
            args = [
                "schtasks",
                "/Delete",
                "/TN", boot_task_name,
                "/F"
            ]

        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW
        )

        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or result.stdout.strip())
        
    def toggle_startup(self):
        enable = self.auto_run.get()

        if not is_admin():
            action = "--enable-startup" if enable else "--disable-startup"

            run_as_admin([
                os.path.abspath(sys.argv[0]),
                action
            ])

            self.root.after(1000, self.refresh_startup_state)
            return

        try:
            self.configure_startup(enable)

            actual_state = is_startup_configured()
            self.auto_run.set(actual_state)

            if actual_state:
                self._append_log("[OK] Server configured to start at Windows boot.\n")
            else:
                self._append_log("[OK] Boot startup disabled.\n")

        except Exception as e:
            self.auto_run.set(is_startup_configured())
            self.show_error("Startup Error",f"Could not configure boot startup:\n\n{e}")

    def refresh_startup_state(self):
        self.auto_run.set(is_startup_configured())

    def check_auto_run(self):        
        startup_enabled = is_startup_configured()
        self.auto_run.set(startup_enabled)
        
        server_running = self.is_server_running()
    
        if server_running:
            confirmation = self.ask_yes_no(
                "Server is running",
                f"Server is already running on {self.server_host}:{self.server_port}.\n\n"
                "To remove conflict, click no and modify run script in .env if not"
                )
            if not confirmation:
                sys.exit(1)
            self._append_log("[NOTICE] Server is already running.\n")
            self.disable_controls()
            self.server_controls()
            return

        if "--autostart" in sys.argv:
            if startup_enabled:
                self._append_log("[NOTICE] Server task detected.\n")
                self.install_venv(silent=True,boot=True)
                return
            else:
                self._append_log("[NOTICE] Server is not running.\n")
            return
        
        self.install_venv(silent=True)

    def run_in_venv(self, args, cwd=None, is_server=False, env=None, is_checking=False):
        self.server_error = ""
        venv_path = self.venv_path.get().strip()
        venv_scripts = os.path.join(venv_path, "Scripts")
        log_file = None

        if not venv_path or not os.path.exists(venv_scripts):
            self.show_error("Error", f"VENV path is invalid: {venv_path}")
            return None

        proc_env = env if env is not None else os.environ.copy()

        try:
            exe = args[0]

            if exe.lower() == "python":
                exe_path = os.path.join(venv_scripts, "python.exe")
            else:
                exe_path = os.path.join(venv_scripts, exe)

                if os.path.exists(exe_path + ".exe"):
                    exe_path += ".exe"
            cmd = [
                "powershell",
                "-NoProfile",
                "-Command",
                f"Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass; & '{exe_path}' {' '.join(args[1:])}"
            ]
            if is_server:
                self.prepare_server_log()
                log_file = open(self.server_log,"a",encoding="utf-8",buffering=1)

            proc = subprocess.Popen(
                cmd,
                cwd=cwd or self.project_path.get().strip(),
                stdout=log_file if is_server else subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                env=proc_env,
                creationflags=subprocess.CREATE_NO_WINDOW 
                if platform.system() == "Windows" else 0
            )

            if is_server:
                log_file.close()
            else:
                threading.Thread(target=lambda: self._capture_logs(proc, is_server, is_checking),daemon=True).start()

            return proc

        except Exception as e:
            if log_file:
                log_file.close()

            self.show_error("Error", str(e))
            self._append_log(f"[ERROR] : {e}1\n{traceback.format_exc()}\n")
            return None
            
    def run_in_exe(self, args, cwd=None, is_server=False, env=None, is_checking=False):
        proc_env = env if env is not None else os.environ.copy()
        try:                
            proc = subprocess.Popen(
                args,
                cwd=cwd or self.project_path.get().strip(),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                env=proc_env,
                creationflags=subprocess.CREATE_NO_WINDOW if platform.system() == "Windows" else 0
            )
            
            threading.Thread(target=lambda: self._capture_logs(proc, is_server, is_checking), daemon=True).start()
            return proc
        except Exception as e:
            self.show_error("Error", str(e))
            self._append_log(f"[ERROR] Failed to run: {e}\n")
            return None
        
    def get_server_pid(self):
        port = self.get_server_port()

        try:
            for conn in psutil.net_connections(kind="tcp"):
                if conn.laddr and conn.laddr.port == port and conn.status == psutil.CONN_LISTEN:
                    return conn.pid
        except Exception:
            pass

        return None

    def is_server_running(self):
        if self.server_process and self.server_process.poll() is None:
            return True

        host = self.get_server_host()
        port = self.get_server_port()

        self.server_host = host
        self.server_port = port
        
        if not port:
            return False

        check_host = "127.0.0.1" if host == "0.0.0.0" else host

        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.settimeout(0.5)
                return sock.connect_ex((check_host, port)) == 0
        except OSError:
            return False
        
    def is_port_available(self, port):
        host = self.get_server_host()
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind((host, port))
                return True
        except OSError:
            return False
        
    def get_server_host(self):
        script = self.server_script

        match = re.search(r"(?:--listen(?:=|\s+)|)([^:\s]+):\d+",script,re.IGNORECASE)

        if match:
            return match.group(1)

        return "127.0.0.1"

    def get_server_port(self):
        script = self.server_script

        match=re.search(r"(?:--listen(?:=|\s+)[^:]+:|--port(?:=|\s+)|:)(\d+)",script,re.IGNORECASE)

        if match:
            return int(match.group(1))

        return None

    def get_available_server_port(self, start_port=None):
        if start_port is None:
            start_port = self.get_server_port()

        port = start_port

        while not self.is_port_available(port):
            self._append_log(f"[WARN] Port {port} is already in use. Trying port {port + 1}...\n")
            port += 1

        return port

    def collect_static(self):
        project_dir = self.project_path.get().strip()
        django_application = self.django_application
        if not project_dir or not django_application:
            return False

        settings_path = os.path.join(project_dir, django_application, "settings.py")
        if not os.path.exists(settings_path):
            self.show_error("Error", "Project settings not found")
            return False
                    
        with open(settings_path, "r", encoding="utf-8") as f:
            content = f.read()

        match = re.search(r"STATIC_COLLECT\s*=\s*(True|False|true|false)", content)

        if not match:
            return False

        return match.group(1) == "True"

    def check_migrations(self, project_dir, env=None):
        self._append_log("[WAIT] Checking database migrations...\n")

        proc = self.run_in_venv(["python", "manage.py", "migrate", "--check"], cwd=project_dir, env=env, is_checking=True)

        if not proc:
            self._append_log("[ERROR] Failed to check migrations.\n")
            return False

        proc.wait()

        if self.server_error:
            self._append_log(self.server_error)
            return False

        if proc.returncode == 0:
            self._append_log("[OK] Database migrations are up to date.\n")
            return True
        
        self._append_log("[WARN] Unapplied migrations detected.\n")
        self._append_log("[WAIT] Running migrations...\n")

        proc = self.run_in_venv(["python", "manage.py", "migrate", "--noinput"], cwd=project_dir, env=env, is_checking=True)

        if not proc:
            self._append_log("[ERROR] Failed to start migration.\n")
            return False

        proc.wait()

        if proc.returncode != 0:
            self._append_log(f"[ERROR] Migration failed. Exit code: {proc.returncode}\n")
            return False

        self._append_log("[OK] Database migrations completed.\n")
        return True
    
    def mdns_server(self,port,call):
        if call == "refresh":
            if not self.is_server_running() or not getattr(self, "mdns", None):
                self.mdns_server(None,"stop")
                self.mdns_refresh_id = None
                return
            call = "restart"
        if call in ["start","restart"]:
            try:
                local_ips = self.get_local_ips()
                if not self.server_hostname:
                    raise ValueError(f"Hostname not set in .env file.\nConnect to server using local ipv4 address on port {port}.\n{local_ips}")
                
                if call == "restart":
                    current_ips = [socket.inet_ntoa(ip) for ip in self.mdns_service.addresses]
                    if set(current_ips) == set(local_ips):
                        self.mdns_refresh_id = self.root.after(10000,lambda: self.mdns_server(port,"refresh"))
                        return
                    self.mdns.unregister_service(self.mdns_service)
                else:
                    if getattr(self, "mdns", None):
                        self.mdns_server(None, "stop")
                    self.mdns = Zeroconf()
                self.mdns_service = ServiceInfo(
                    "_http._tcp.local.",
                    f"{self.server_hostname}._http._tcp.local.",
                    addresses=[socket.inet_aton(ip) for ip in local_ips],
                    port=port,
                    server=f"{self.server_hostname}.local.",
                    properties={"path": "/"},
                )
                try:
                    self.mdns.register_service(self.mdns_service)
                except NonUniqueNameException:
                    for attempt in range(5):
                        self._append_log(f"[mDNS] {self.server_hostname}.local is already registered on the network. Retrying ({attempt + 1}/5)...\n")
                        try:
                            self.mdns.unregister_service(self.mdns_service)
                        except Exception:
                            pass

                        try:
                            self.mdns.register_service(self.mdns_service)
                            break
                        except NonUniqueNameException:
                            if attempt == 4:
                                self._append_log(f"[mDNS] Unable to register {self.server_hostname}.local after 5 attempts. Check whether another host is using the same hostname\n")
                                self.mdns_refresh_id = self.root.after(10000,lambda: self.mdns_server(port,"refresh"))
                                return
                self._append_log(f"[mDNS] {self.server_hostname}.local on port {port} -> {', '.join(local_ips)}\n")
                self.mdns_refresh_id = self.root.after(10000,lambda: self.mdns_server(port,"refresh"))
            except ValueError as e:
                self.mdns = None
                self.mdns_service = None
                self._append_log(f"[mDNS WARNING] {e}\n")
            except Exception as e:
                self.mdns = None
                self.mdns_service = None
                self._append_log(f"[mDNS ERROR] {e}\n")

        if call == "stop":
            if getattr(self, "mdns_refresh_id", None):
                try:
                    self.root.after_cancel(self.mdns_refresh_id)
                except Exception:
                    pass
                finally:
                    self.mdns_refresh_id = None

            mdns = getattr(self, "mdns", None)
            service = getattr(self, "mdns_service", None)

            self.mdns = None
            self.mdns_service = None

            if mdns:
                if service:
                    try:
                        mdns.unregister_service(service)
                    except Exception as e:
                        self._append_log(f"[mDNS UNREGISTER ERROR] {e}\n")

                try:
                    mdns.close()
                except Exception as e:
                    self._append_log(f"[mDNS CLOSE ERROR] {e}\n")

            return

    def get_local_ips(self):
        ips = set()

        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]

            if not ip.startswith("127."):
                ips.add(ip)

        return list(ips)
    
    def toggle_restart(self):
        confirm = self.ask_yes_no("Restart Server","Confirm Restart Server?",default="no")
        if not confirm:
            return
        self.toggle_server_off()
        self.refreshEnv()
        self.toggle_server(restart=True)

    def toggle_server(self,boot=False,restart=False):
        if not boot:
            self.tray_loading = True
            self.root.after(0, self.refresh_tray_menu)

        if not self.is_server_running():
            if not boot and not restart:
                confirm = self.ask_yes_no("Start Server","Confirm Start Server?")
                if not confirm:
                    return

            def run_server():
                self.save_config()
                
                project_dir = self.project_path.get().strip()
                run_cmd = self.server_script
                venv = self.venv_exists
                django_application = f"{self.django_application}.settings"

                if boot:
                    if not project_dir or not os.path.exists(os.path.join(project_dir, "manage.py")):
                        self._append_log("[BOOT] Project path is invalid. Startup stopped.\n")
                        return

                    if not run_cmd:
                        self._append_log("[BOOT] Run script is empty. Startup stopped.\n")
                        return

                    if not venv:
                        self._append_log("[BOOT] VENV check failed. Startup stopped.\n")
                        return

                    if not django_application:
                        self._append_log("[BOOT] Cannot determine django application name in .env file. Startup stopped.\n")
                        return

                else:
                    self.disable_controls()
                    if not project_dir or not os.path.exists(os.path.join(project_dir, "manage.py")):
                        self.show_error("Error", "Project path is invalid.")
                        self.cancel_server()
                        return

                    if not run_cmd:
                        self.show_error("Error", "Run script is empty.")
                        self.cancel_server()
                        return

                    if not venv:
                        self.show_error("Error", "VENV doesn't exists.")
                        self.cancel_server()
                        return

                    if not django_application:
                        self.show_error("Error", "Cannot determine django application name in .env file.")
    
                os.environ.pop("TEMP_DB", None)

                env = os.environ.copy()
                env["PYTHONUNBUFFERED"] = "1"
                env["DJANGO_SETTINGS_MODULE"] = django_application

                if boot:
                    if not self.check_migrations(project_dir, env):
                        self._append_log("[BOOT] Migration check failed. Startup stopped.\n")
                        return
                else:
                    if not self.check_migrations(project_dir, env):
                        self.show_error(
                            "Migration Error",
                            "Database migrations could not be completed.\n\n"
                            "The server will not start."
                        )
                        self.cancel_server()
                        return

                self._append_log("[SERVER] Starting server\n")

                cmd = run_cmd.split()
                requested_port = self.get_server_port()
                self.server_port = self.get_available_server_port(requested_port)
                self.server_host = self.get_server_host()

                if self.server_port != requested_port:
                        self._append_log(f"[SERVER] Port {requested_port} is already in used. Django Server will use port {self.server_port}.\n")

                        run_cmd = re.sub(
                            rf":{requested_port}\b",
                            f":{self.server_port}",
                            run_cmd
                        )

                        cmd = run_cmd.split()

                self._append_log(f"[SERVER] Server starting on port {self.server_port}...\n")

                if self.collect_static():
                    self._append_log("[SERVER] Running Collect Static...\n")

                    proc = self.run_in_venv(["python", "manage.py", "collectstatic", "--noinput"], cwd=project_dir, env=env)

                    if not proc:
                        self._append_log(f"[ERROR] Collect static failed.\n")
                        self._append_log(f"[SERVER ERROR] Failed to start server.\n")
                        self.cancel_server()
                        return
                    
                    proc.wait()
                    if proc.returncode != 0:
                        self._append_log(f"[ERROR] Collect static failed. Exit code: {proc.returncode}\n")
                        self._append_log(f"[SERVER ERROR] Failed to start server.\n")
                        self.cancel_server()
                        return

                self.server_process = self.run_in_venv(cmd, cwd=project_dir, env=env, is_server=True)

                if self.server_process:
                    self.mdns_server(self.server_port,"start")
                    self.server_controls()
                    self.tray_loading = False
                    self.root.after(0, self.refresh_tray_menu)
                    self._append_log("[SERVER] Server has started.\n")
                else:
                    self.toggle_server_off()
            threading.Thread(target=run_server, daemon=True).start()
        else:
            if self.is_server_running():
                if boot:
                    self._append_log("[SERVER] Server already running.\n")
                    return

                confirm = self.ask_yes_no("Stop Server","Confirm Stop Server?",default="no")

                if not confirm:
                    return

                self.toggle_server_off()

    def toggle_server_off(self):
        try:
            self.mdns_server(None,"stop")
            pid = self.server_process.pid if self.server_process else self.get_server_pid()

            if pid:
                self._append_log("[SERVER] Stopping server...\n")
                try:
                    pid = int(pid)
                    parent = psutil.Process(pid)
                                        
                    processes = [parent] + parent.children(recursive=True)

                    for process in processes:
                        try:
                            process.terminate()
                        except (psutil.NoSuchProcess, psutil.AccessDenied):
                            pass

                    gone, still_alive = psutil.wait_procs(processes, timeout=3)
                    for process in still_alive:
                        process.kill()

                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
                except (TypeError, ValueError):
                    self._append_log("[SERVER ERROR] Invalid server PID, cannot stop the server.\n")
                    self.show_error("Error", f"Invalid server PID: {pid}")
                    return

                if self.is_server_running():
                    self._append_log("[SERVER ERROR] Cannot stop the server.\n")
                    self.show_error("Error", "Cannot stop the server. \n\n Try to kill task in cmd with admin privileges. \n\n run in admin cmd \n\n netstat -ano | findstr 'port' \n\n taskkill /F /PID 'pid of the server' \n\n\n *replace port with actual port used by the server without ''.")
                    self._append_log("[ADMIN] Requesting admin privileges.\n")
                    if ctypes.windll.shell32.IsUserAnAdmin() == 0:
                        result = ctypes.windll.shell32.ShellExecuteW(
                            None,
                            "runas",
                            "cmd.exe",
                            f'/c taskkill /F /PID {pid}',
                            None,
                            1
                        )
                        if result <= 32:
                            self._append_log("[ADMIN] Administrator request was cancelled or failed.\n")
                            return
                
                    if self.is_server_running():
                        self._append_log("[SERVER ERROR] Cannot stop the server despite having admin privileges.\n")
                        self.show_error("Error", f"Cannot stop the server. \n\n")
                        return

                self.cancel_server()
                self._append_log("[SERVER] Server stopped.\n")

        except Exception as e:
            self.tray_loading = False
            self.root.after(0, self.refresh_tray_menu)
            self.show_error("Error", str(e))
    
    def cancel_server(self,boot=False):
        self.cancel_setup = True
        self.server_process = None
        self.tray_loading = False
        self.server_pid = None
        if not boot:
            self.root.title(f"{self.project_name} Server")
            self.root.after(0, self.refresh_tray_menu)
            self.enable_controls()
            self.run_button.config(
                bg="#198754",
                fg="white",
                activebackground="#157347",
                activeforeground="white",
                text="Start"
                )
            self.toggle_logs("close")

    def _capture_logs(self, proc, is_server=False, is_checking=False):
        log_file = None

        try:
            while True:
                data = proc.stdout.readline()

                if data:
                    lower=data.lower()

                    if "can't connect to mysql server" in lower or "connection refused" in lower:
                        self._append_log(data)
                        self.server_error = "[ERROR] Cannot connect to database.\n"

                    elif "access denied for user" in lower:
                        self._append_log(data)
                        self.server_error = "[ERROR] Database credentials are invalid.\n"

                    elif "unknown database" in lower:
                        self._append_log(data)
                        self.server_error = "[ERROR] Database does not exist.\n"

                    elif "traceback (most recent call last)" in lower:
                        self._append_log(data)
                        self.server_error = "[ERROR] Django encountered an error.\n"

                    elif "django.core.exceptions" in lower:
                        self._append_log(data)
                        self.server_error = "[ERROR] Django error occurred.\n"

                    elif "django.core.management.base.commanderror" in lower:
                        self._append_log(data)
                        self.server_error = "[ERROR] Django command failed.\n"

                    elif "modulenotfounderror" in lower:
                        self._append_log(data)
                        self.server_error = "[ERROR] Python module is missing.\n"

                    elif "importerror" in lower:
                        self._append_log(data)
                        self.server_error = "[ERROR] Python import error.\n"

                    elif "syntaxerror" in lower:
                        self._append_log(data)
                        self.server_error = "[ERROR] Python syntax error.\n"

                    elif "operationalerror" in lower:
                        self._append_log(data)
                        self.server_error = "[ERROR] Database operation failed.\n"

                    elif "migration" in lower and "error" in lower:
                        self._append_log(data)
                        self.server_error = "[ERROR] Database migration failed.\n"

                    elif "error:" in lower or "error " in lower:
                        self._append_log(data)
                        self.server_error = "[ERROR] Django command failed.\n"

                    else:
                        if is_checking:
                            self._append_log(data)

                elif proc.poll() is not None:
                    break

                else:
                    time.sleep(0.05)

        except Exception as e:
            self._append_log(f"[ERROR] Log capture failed: {e}\n")

        finally:
            if log_file:
                log_file.close()

        if is_server:
            if self.is_server_running():
                self.root.title(f"{self.project_name} Server is running : {self.server_script}")
                self.tray_loading = False
                self.root.after(0, self.refresh_tray_menu)

    def create_server_log(self):
        os.makedirs(SERVER_LOG_PATH, exist_ok=True)
        now = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        self.server_log = os.path.join(SERVER_LOG_PATH,f"server_{now}.log")
        with open(self.server_log, "a", encoding="utf-8"):
            pass
        return self.server_log

    def find_current_server_log(self):
        try:
            logs = [
                os.path.join(SERVER_LOG_PATH, f)
                for f in os.listdir(SERVER_LOG_PATH)
                if f.startswith("server_")
                and f.endswith(".log")
            ]

            if not logs:
                return None

            return max(logs, key=os.path.getmtime)

        except Exception as e:
            self._append_log(f"[ERROR] Failed to find server log: {e}\n")
            return None

    def prepare_server_log(self):
        if self.is_server_running():
            log = self.find_current_server_log()

            if log:
                self.server_log = log
                return

        self.create_server_log()

    def _tail_server_log(self):
        def capture():
            try:
                with open(self.server_log, "r", encoding="utf-8", errors="replace") as f:
                    while True:
                        data = f.read()

                        if data:
                            self._append_log(data)
                        elif not self.is_server_running():
                            break
                        else:
                            time.sleep(0.05)

            except Exception as e:
                self._append_log(f"[ERROR] Failed to read server log: {e}\n")

        threading.Thread(target=capture, daemon=True).start()

    def _append_log(self, text):
        self.log_text.config(state="normal")
        self.log_text.insert("end", text)
        self.log_text.see("end")
        self.log_text.config(state="disabled")

    def switch_mode(self):
        active = self.active_db.get().strip().lower()

        if active not in ("mysql", "sqlite"):
            self.mysql_radio.deselect()
            self.sqlite_radio.deselect()

            self.mysql_frame.grid_remove()
            self.sqlite_frame.grid_remove()
            return

        if active == "mysql":
            self.sqlite_frame.grid_remove()
            self.mysql_frame.grid()

        elif active == "sqlite":
            self.mysql_frame.grid_remove()
            self.sqlite_frame.grid(row=0, column=0, columnspan=2, sticky="w")

            self.refresh_sqlite_list()
        
    def refresh_sqlite_list(self):
        _, db_path = self.get_paths()
        os.makedirs(db_path, exist_ok=True)
        dbs = [f for f in os.listdir(db_path) if f.endswith(".db")]
        dbs.sort()
        self.sqlite_db_list["values"] = dbs
        current = self.sqlite_db_list.get()
        if current not in dbs:
            self.sqlite_db_list.set("")
        self.sqlite_db_list.update_idletasks()

    def create_mysql(self):        
        confirmation = self.ask_string(
            "Confirm create database",
            "Type CREATE to continue:"
        )

        if confirmation != "CREATE":
            self.show_info("Cancelled","Cancelled creating database.\n\n""Confirmation text did not match.")
            return

        def run_create():
            try:
                venv = self.venv_exists
                if not venv:
                    self._append_log("[INFO] MySQL creation stopped.\n")
                    self.cancel_server()
                    return
                db_name = self.database_name
                user = self.database_user
                host = self.database_host
                port = int(self.database_port) if self.database_port else None
                self.disable_controls()
                conn = pymysql.connect(host=host, user=user, password=self.database_password, port=port)
                cursor = conn.cursor()
                cursor.execute("SHOW DATABASES LIKE %s",(db_name,))
                exists = cursor.fetchone()
                if exists:
                    self._append_log(f"[INFO] Database {db_name} already exists. Skipping creation.\n")
                    self.show_info("Database Exists", f"MySQL database '{db_name}' already exists.")
                    cursor.close()
                    conn.close()
                else:
                    cursor.execute(
                        f"CREATE DATABASE `{db_name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
                    )
                    conn.commit()
                    cursor.close()
                    conn.close()
                    self._append_log(f"[OK] Database {db_name} created.\n")
                    self.add_database("NEW")
            except Exception as e:
                self.show_error("Error", str(e))
                self._append_log(f"[ERROR] {e}\n")
            self.enable_controls()
        threading.Thread(target=run_create, daemon=True).start()

    def add_database(self,temp_db):
        os.environ["TEMP_DB"] = temp_db
        env = os.environ.copy()
        django_application = f"{self.django_application}.settings"
        if not django_application:
            self._append_log("[ERROR] Failed to determined django application name. Check .env file.")
            return False
        env["DJANGO_SETTINGS_MODULE"] = django_application
        self._append_log("[WAIT] Starting migration process...\n")
        proc = self.run_in_venv(["python", "manage.py", "migrate"], cwd=self.project_path.get().strip(), env=env, is_checking=True)
        if not proc:
            self._append_log("[ERROR] Failed to start pip.\n")
            return False
        proc.wait()
        if proc:
            self._append_log("[OK] Migration finished.\n")
        self._append_log("[WAIT] Checking for a existing user, will add one if none...\n")
        proc = self.run_in_venv(["python", "manage.py", "createsuperuser", "--noinput", "--username=admin", "--email=admin@gmail.com"], cwd=self.project_path.get().strip(), env=env, is_checking=True)
        if not proc:
            self._append_log("[ERROR] Failed to start pip.\n")
            return False
        proc.wait()
        self._append_log("[INFO] Adding admin user, Default username and password = 'admin'\n")
        proc = self.run_in_venv(["python", "manage.py", "shell", "-c", "\"from django.contrib.auth import get_user_model; User = get_user_model(); u = User.objects.filter(username='admin').first(); u.set_password('admin'); u.save()\""], cwd=self.project_path.get().strip(), env=env, is_checking=True)
        if not proc:
            self._append_log("[ERROR] Failed to start pip.\n")
            return False
        proc.wait()

    def export_mysql(self):
        confirmation = self.ask_string( 
            "Export MySQL database to SQLite3",
            "This will create a complete export of the selected MySQL database.\n\n"
            "The file will be encrypted and stored in the selected folder.\n\n"
            "Type EXPORT to continue:"
        )

        if confirmation != "EXPORT":
            self.show_info("Cancelled","MySQL export cancelled.\n\nConfirmation text did not match.")
            return

        venv_path = self.venv_path.get().strip()
        exe_path = os.path.join(venv_path, "Scripts", "mysql2sqlite.exe")
        if not venv_path or not os.path.exists(exe_path):
            self.show_error("Error", "VENV path is invalid or mysql2sqlite.exe missing")
            return
        
        folder = filedialog.askdirectory(title="Select folder to save SQLite DB")
        if not folder:
            return
        
        sqlpassword = self.ask_string("SQLite3 Password", "Create sqlite3 password:", show="*")
        if sqlpassword is None:
            return

        def run_export():
            backup_file = None
            sqlite_file = None
            temp_zip = None

            try:
                db_name = self.database_name
                user = self.database_user
                host = self.database_host
                port = int(self.database_port) if self.database_port else None
                if not db_name:
                    self.show_error("Error","MySQL database name is required.")
                    return

                if not user:
                    self.show_error("Error","MySQL username is required.")
                    return

                self.disable_controls()
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                sqlite_file = os.path.join(folder, f"sqlite_{timestamp}.db")
                temp_zip = os.path.join(folder,f"sqlite_{timestamp}.zip")
                backup_file = os.path.join(folder, f"sqlite_{timestamp}.paqn3")
                self._append_log(f"[WAIT] Exporting '{db_name}'...\n")

                cmd = [
                    exe_path,
                    "-d", db_name,
                    "-u", user,
                    "--mysql-password", self.database_password,
                    "-h", host,
                    "-P", str(port),
                    "-f", sqlite_file,
                    "-K",
                    "-V"
                ]
                
                os.environ.pop("TEMP_DB", None)
                env = os.environ.copy()
                proc = self.run_in_exe(cmd, cwd=folder, env=env)
                if not proc: 
                    raise RuntimeError("Failed to start mysql2sqlite.")

                for line in iter(proc.stdout.readline, ''):
                    if not line:
                        break
                    self._append_log(line)
                if proc.wait() != 0 or not os.path.exists(sqlite_file): 
                    raise RuntimeError( "MySQL to SQLite3 conversion failed." )

                self._append_log( f"[OK] SQLite DB created: {sqlite_file}\n" ) 
                self._append_log( "[WAIT] Compressing SQLite database...\n" )

                with zipfile.ZipFile(
                    temp_zip,
                    "w",
                    compression=zipfile.ZIP_DEFLATED,
                    compresslevel=9) as archive:
                        archive.write(sqlite_file,arcname=os.path.basename(sqlite_file))

                self._append_log("[WAIT] Encrypting exported archive...\n")
                with open(temp_zip, "rb") as f:
                    zip_data = f.read()

                encrypted_data = self.encrypt_archive(zip_data,sqlpassword)
                with open(backup_file, "wb") as f:
                    f.write(encrypted_data)

                if os.path.exists(sqlite_file):
                    os.remove(sqlite_file)

                if os.path.exists(temp_zip):
                    os.remove(temp_zip)

                self._append_log(f"[OK] Encrypted file created: "f"{backup_file}\n")
                self.show_info("Export Complete",f"Export completed successfully.\n\n"f"Database:\n{db_name}\n\n"f"SQLite3:\n{backup_file}")


            except Exception as e:
                self._append_log(f"[ERROR] Export failed: {e}\n")
                for file_path in [sqlite_file, temp_zip]:
                    try:
                        if file_path and os.path.exists(file_path):
                            os.remove(file_path)
                    except Exception:
                        pass
                self.show_error("Export Failed", str(e))
            finally:
                self.enable_controls()
        threading.Thread(target=run_export, daemon=True).start()

    def export_mysql_dump(self):        
        confirmation = self.ask_string(
            "Confirm MySQL Dump",
            "This will create a complete dump of the selected MySQL database.\n\n"
            "The dump will be encrypted and stored in the backup folder.\n\n"
            "Type DUMP to continue:"
        )
        
        if confirmation != "DUMP":
            self.show_info("Cancelled","MySQL dump cancelled.\n\nConfirmation text did not match.")
            return
        
        sqlpassword = self.ask_string("Dump Password", "Create dump password:", show="*")
        if sqlpassword is None:
            return
                
        project_dir = self.project_path.get().strip()

        if not project_dir:
            self.show_error("Error","Project path is not configured.")
            return

        folder = SERVER_BACKUP_PATH
        os.makedirs(folder, exist_ok=True)
        
        def run_export():
            backup_file = None
            sql_file = None
            temp_zip = None

            try:                
                db_name = self.database_name
                user = self.database_user
                host = self.database_host
                port = int(self.database_port) if self.database_port else None
                if not db_name:
                    self.show_error("Error","MySQL database name is required.")
                    return

                if not user:
                    self.show_error("Error","MySQL username is required.")
                    return

                self.disable_controls()
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                sql_file = os.path.join(folder,f"sqldump_{timestamp}.sql")
                temp_zip = os.path.join(folder,f"sqldump_{timestamp}.zip")
                backup_file = os.path.join(folder, f"sqldump_{timestamp}.paqn")
                self._append_log(f"[WAIT] Creating MySQL dump for '{db_name}'...\n")

                dump_cmd = [
                    "mysqldump",
                    f"--host={host}",
                    f"--port={port}",
                    f"--user={user}",
                    db_name
                ]
                os.environ.pop("TEMP_DB", None)
                env = os.environ.copy()
                env["MYSQL_PWD"] = self.database_password
                with open(sql_file, "w", encoding="utf-8") as out:
                    proc = subprocess.Popen(
                        dump_cmd,
                        stdout=out,
                        stderr=subprocess.PIPE,
                        text=True,
                        env=env,
                        creationflags=subprocess.CREATE_NO_WINDOW
                    )
                    _, stderr = proc.communicate()
                
                if proc.returncode != 0:
                    self._append_log(f"[WAIT] {dump_cmd}\n")
                    self._append_log(f"[ERROR] MySQL dump failed. {stderr}\n")
                    if os.path.exists(sql_file):
                        os.remove(sql_file)
                        self.show_error("Dump Failed",f"MySQL dump failed.\n\n{stderr}")
                        return
                    
                self._append_log(f"[OK] SQL dump created: {sql_file}\n")
                self._append_log("[WAIT] Compressing SQL dump...\n")

                with zipfile.ZipFile(
                    temp_zip,
                    "w",
                    compression=zipfile.ZIP_DEFLATED,
                    compresslevel=9) as archive:
                        archive.write(sql_file,arcname=os.path.basename(sql_file))

                self._append_log("[WAIT] Encrypting dump archive...\n")
                
                with open(temp_zip, "rb") as f:
                    zip_data = f.read()

                encrypted_data = self.encrypt_archive(zip_data,sqlpassword)
                with open(backup_file, "wb") as f:
                    f.write(encrypted_data)

                if os.path.exists(sql_file):
                    os.remove(sql_file)

                if os.path.exists(temp_zip):
                    os.remove(temp_zip)

                self._append_log(f"[OK] Encrypted dump created: {backup_file}\n")

                self.show_info("Dump Complete",f"MySQL dump completed successfully.\n\n"f"Database:\n{db_name}\n\n"f"Dump:\n{backup_file}")

            except Exception as e:
                self._append_log(f"[ERROR] Export failed: {e}\n")
                for file_path in [sql_file, temp_zip]:
                    try:
                        if file_path and os.path.exists(file_path):
                            os.remove(file_path)
                    except Exception:
                        pass
                self.show_error("Dump Failed",str(e))
            finally:
                self.enable_controls()
        threading.Thread(target=run_export, daemon=True).start()

    def restore_mysql_dump(self):
        dump_file = filedialog.askopenfilename(
            title="Select SQL Dump File",
            filetypes=[
                ("Backup", "*.paqn"),
                ("ZIP files", "*.zip"),
                ("SQL files", "*.sql"), 
                ("All files", "*.*")
                ])

        if not dump_file:
            return

        sqlpassword = self.ask_string("Dump Password", "Enter dump password:", show="*")
        if sqlpassword is None:
            return
        
        confirmation = self.ask_string(
            "Confirm MySQL Restore",
            "WARNING:\n\n"
            "Restoring this dump may modify or replace existing data "
            "inside the selected MySQL database.\n\n"
            "If the database already contains data, that data may "
            "be affected by the SQL dump.\n\n"
            "Type RESTORE to continue:"
        )

        if confirmation != "RESTORE":
            self.show_info("Cancelled","MySQL restore cancelled.\n\n""Confirmation text did not match.")
            return

        project_dir = self.project_path.get().strip()
        if not project_dir:
            self.show_error("Error","Project path is not configured.")
            return
        
        def run_restore():
            extracted_dir = None
            sql_file = None

            try:
                db_name = self.database_name
                user = self.database_user
                host = self.database_host
                port = int(self.database_port) if self.database_port else None
                if not db_name:
                    self.show_error("Error","MySQL database name is required.")
                    return

                if not user:
                    self.show_error("Error","MySQL username is required.")
                    return            

                self.disable_controls()
                self._append_log(f"[WAIT] Preparing restore for database '{db_name}'...\n")
                
                extension = os.path.splitext(dump_file)[1].lower()

                if extension == ".paqn":

                    self._append_log("[INFO] Encrypted archive detected.\n")

                    with open(dump_file,"rb") as f:
                        encrypted_data = f.read()

                    try:
                        zip_data = self.decrypt_archive(encrypted_data,sqlpassword)

                    except Exception:
                        self._append_log("[ERROR] Dump decryption failed.\n")

                        self.show_error(
                            "Restore Failed",
                            "Unable to decrypt the dump.\n\n"
                            "The MySQL password may be incorrect, "
                            "or the dump may be invalid."
                        )
                        return

                    extracted_dir = tempfile.mkdtemp(prefix="restore_")
                    temp_zip = os.path.join(extracted_dir,"dump.zip")

                    with open(temp_zip,"wb") as f:
                        f.write(zip_data)

                    with zipfile.ZipFile(temp_zip,"r") as archive:
                        archive.extractall(extracted_dir)

                    sql_files = [
                        os.path.join(extracted_dir,name)
                        for name in os.listdir(extracted_dir)
                        if name.lower().endswith(".sql")
                    ]

                    if not sql_files:
                        raise ValueError("No SQL dump was found inside the archive.")

                    sql_file = sql_files[0]
                    self._append_log(f"[OK] SQL dump extracted: {sql_file}\n")

                elif extension == ".zip":
                    self._append_log("[INFO] ZIP archive detected.\n")
                    extracted_dir = tempfile.mkdtemp(prefix="restore_")

                    with zipfile.ZipFile(dump_file,"r") as archive:
                        archive.extractall(extracted_dir)

                    sql_files = [
                        os.path.join(extracted_dir,name)
                        for name in os.listdir(extracted_dir)
                        if name.lower().endswith(".sql")
                    ]

                    if not sql_files:
                        raise ValueError("No SQL dump was found inside the ZIP archive.")

                    sql_file = sql_files[0]

                elif extension == ".sql":
                    self._append_log("[INFO] Plain SQL dump detected.\n")
                    sql_file = dump_file

                else:
                    raise ValueError("Unsupported dump file.\n\n""Select an .paqn, .zip, or .sql file.")
                
                self._append_log("[WAIT] Checking MySQL database...\n")
                conn = pymysql.connect(
                        host=host,
                        user=user,
                        password=self.database_password,
                        port=port,
                        autocommit=True
                    )
                
                cursor = conn.cursor()
                cursor.execute("SHOW DATABASES LIKE %s",(db_name,))
                exists = cursor.fetchone()

                if exists:
                    self._append_log(f"[OK] Database '{db_name}' already exists.\n")
                else:
                    self._append_log(f"[INFO] Database '{db_name}' does not exist.\n")
                    self._append_log("[WAIT] Creating blank database...\n")
                    cursor.execute(f"CREATE DATABASE `{db_name}` "f"CHARACTER SET utf8mb4 "f"COLLATE utf8mb4_unicode_ci")
                    self._append_log(f"[OK] Database '{db_name}' created.\n")

                cursor.close()
                conn.close()

                self._append_log(f"[WAIT] Restoring SQL dump into '{db_name}'...\n")

                restore_cmd = [
                    "mysql",
                    f"--host={host}",
                    f"--port={port}",
                    f"--user={user}",
                    db_name
                ]

                os.environ.pop("TEMP_DB", None)
                env = os.environ.copy()
                env["MYSQL_PWD"] = self.database_password
                with open(sql_file, "r", encoding="utf-8") as infile:
                    proc = subprocess.Popen(
                        restore_cmd,
                        stdin=infile,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        env=env,
                        creationflags=subprocess.CREATE_NO_WINDOW
                    )
                    output, _ = proc.communicate()
                if output:
                    self._append_log(output + "\n")
                if proc.returncode != 0:
                    self._append_log(f"[ERROR] MySQL restore failed. Exit code: {proc.returncode}\n")
                    self.show_error("Restore Failed","MySQL restore failed.\n\n"f"Exit code: {proc.returncode}\n\n"f"{output}")

                    return
                self._append_log("[OK] MySQL restore completed successfully.\n")
                self.show_info("Restore Complete",f"MySQL restore completed successfully.\n\n"f"Database:\n{db_name}\n\n"f"Dump:\n{os.path.basename(dump_file)}")

            except pymysql.MySQLError as e:
                self._append_log(f"[ERROR] MySQL error: {e}\n")
                self.show_error("MySQL Error",str(e))
            except Exception as e:
                self.show_error("Error", str(e))
                self._append_log(f"[ERROR] Restore failed: {e}\n")
            finally:
                if extracted_dir:
                    try:
                        shutil.rmtree(extracted_dir,ignore_errors=True)
                    except Exception:
                        pass
                self.enable_controls()
        threading.Thread(target=run_restore, daemon=True).start()

    def remove_db(self):
        config_path, db_path = self.get_paths()
        if not config_path or not db_path:
            self.show_error("Error", "Project path is invalid")
            return

        db = self.sqlite_db_list.get()
        if not db:
            return

        confirm_text = self.ask_string(
            "Confirm Delete SQLite3 Database",
            f"To confirm deletion, type the database name:\n\n{db}\n\nThis action cannot be undone."
        )

        if confirm_text != db:
            self.show_info("Cancelled", "Database deletion aborted. Name did not match.")
            return

        try:
            os.remove(os.path.join(db_path, db))
            self.refresh_sqlite_list()
            self.show_info("Deleted", f"Database '{db}' has been deleted.")
        except Exception as e:
            self.show_error("Error", str(e))

    def rename_db(self):
        config_path, db_path = self.get_paths()
        if not config_path or not db_path:
            self.show_error("Error", "Project path is invalid")
            return
        db = self.sqlite_db_list.get()
        if not db:
            return
        confirm = self.ask_yes_no("Confirm Rename SQLite3 Database",f"Are you sure you want to rename:\n\n{db}?\n\nThis action cannot be undone.")
        if not confirm:
            return
        try:
            new_name = self.ask_string("Rename", "New name:")
            if new_name:
                if not new_name.endswith(".db"):
                    new_name += ".db"
                if os.path.exists(os.path.join(db_path, new_name)):
                    self.show_error("Error", f"Database already exists:\n\n{new_name}")
                    return
                os.rename(os.path.join(db_path, db), os.path.join(db_path, new_name))
                self.refresh_sqlite_list()
        except Exception as e:
            self.show_error("Error", str(e))
    
    def upload_db(self):
        config_path, db_path = self.get_paths()
        if not config_path or not db_path:
            self.show_error("Error", "Project path is invalid")
            return
        file = filedialog.askopenfilename(filetypes=[
            ("SQLite3", "*.paqn3"),
            ("DB Files", "*.db")
            ])
        if not file:
            return
        
        sqlpassword = self.ask_string("SQLite3 Password", "Enter created sqlite3 password:", show="*")
        if sqlpassword is None:
            return
        
        if os.path.exists(os.path.join(db_path, os.path.basename(file))):
            self.show_error("Error", f"Database already exists:\n\n{os.path.basename(file)}")
            return
        confirm = self.ask_yes_no("Confirm Import SQLite3 Database",f"Are you sure you want to import:\n\n{file}?\n\nThis action cannot be undone.")
        if not confirm:
            return
        
        extracted_dir = None
        sql_file = None

        try:
            extension = os.path.splitext(file)[1].lower()
            if extension == ".paqn3":
                self._append_log("[INFO] Encrypted archive detected.\n")

                with open(file,"rb") as f:
                    encrypted_data = f.read()

                try:
                    zip_data = self.decrypt_archive(encrypted_data,sqlpassword)

                except Exception:
                    self._append_log("[ERROR] SQLite3 decryption failed.\n")

                    self.show_error(
                        "Restore Failed",
                        "Unable to decrypt the file.\n\n"
                        "The SQLite3 password may be incorrect, "
                        "or the file may be invalid."
                    )
                    return
                
                extracted_dir = tempfile.mkdtemp(prefix="restore_")
                temp_zip = os.path.join(extracted_dir,"sqlite3.zip")
                
                with open(temp_zip,"wb") as f:
                    f.write(zip_data)

                with zipfile.ZipFile(temp_zip,"r") as archive:
                    archive.extractall(extracted_dir)

                sql_files = [
                    os.path.join(extracted_dir,name)
                    for name in os.listdir(extracted_dir)
                    if name.lower().endswith(".db")
                ]
                if not sql_files:
                    raise ValueError("No SQLite3 file was found inside the archive.")

                sql_file = sql_files[0]
                self._append_log(f"[OK] SQLite3 extracted: {sql_file}\n")
                
            elif extension == ".db":
                sql_file = file
            else:
                raise ValueError("Unsupported sqlite3 file.\n\n""Select an .paqn3 or .db file.")

            destination = os.path.join(db_path, os.path.basename(sql_file))

            if os.path.exists(destination):
                number = 1
                base, ext = os.path.splitext(destination)
                while os.path.exists(f"{base} ({number}){ext}"): 
                    number += 1

                destination = f"{base} ({number}){ext}" 

                self._append_log( f"[INFO] SQLite3 file already existed. File renamed to: {destination}\n" )

            shutil.copy(sql_file, destination)
            self.refresh_sqlite_list()
            
            if os.path.exists(destination):
                self.show_info("Success", "SQLite3 successfully imported.")
            else:
                self.show_error("Error", "Failed to import sqlite3.")
            return
        except Exception as e:
            self.show_error("Error", str(e))
    
    def load_encryption(self,password,mode="encrypt"):        
        try:
            if not password:
                return password
            
            if not self.secret_key:
                self._append_log(f"[WARNING] : Secret key not added in .env file.\n")
                return password
            
            digest = hashlib.sha256(self.secret_key.encode()).digest()
            fernet_key = base64.urlsafe_b64encode(digest)
            cipher = Fernet(fernet_key)
            if mode == "encrypt":
                return cipher.encrypt(password.encode()).decode()
            elif mode == "decrypt":
                return cipher.decrypt(password.encode()).decode()
            else:
                raise Exception("Mode must be 'encrypt' or 'decrypt'")
        except InvalidToken:
            self._append_log(f"[ERROR] : Encryption key mismatch.\n")
            return None, None
        except Exception as e:
            self._append_log(f"[ERROR]: {e}\n")
            return None, None

    def encrypt_archive(self, data, mysql_password):
        combined_key = (mysql_password).encode()
        digest = hashlib.sha256(combined_key).digest()
        fernet_key = base64.urlsafe_b64encode(digest)
        cipher = Fernet(fernet_key)
        return cipher.encrypt(data)

    def decrypt_archive(self, encrypted_data, mysql_password):
        combined_key = ( mysql_password).encode()
        digest = hashlib.sha256(combined_key).digest()
        fernet_key = base64.urlsafe_b64encode(digest)
        cipher = Fernet(fernet_key)
        return cipher.decrypt(encrypted_data)

    def create_tray_image(self):        
        logo_path = resource_path("logo.png")
        image = Image.open(logo_path)
        return image

    def show_tray_icon(self):
        if hasattr(self, "tray_icon") and self.tray_icon:
            return
        image = self.create_tray_image()
        def get_menu_status(active_name,db_name):
            if self.is_server_running():
                if self.tray_loading:
                    status_label = "Trying to stop the server"
                    status_name = f"{active_name} - {db_name}"
                    status_script = self.server_script
                    toggle_item = pystray.MenuItem("Please wait...",None,enabled=False)
                else:
                    status_label = "Server is running"
                    status_name = f"{active_name} - {db_name}"
                    status_script = self.server_script
                    toggle_item = pystray.MenuItem("Stop Server", self.tray_toggle_server)
            else:
                if self.tray_loading:
                    status_label = "Trying to run the server"
                    status_name = f"{active_name} - {db_name}"
                    status_script = self.server_script
                    toggle_item = pystray.MenuItem("Please wait...",None,enabled=False)
                else:
                    status_label = "Server is not running"
                    status_name = f"{active_name} - {db_name}"
                    status_script = self.server_script
                    toggle_item = pystray.MenuItem("Start Server", self.tray_toggle_server)
            return status_label,status_name,status_script,toggle_item
        
        def menu_builder():
            active = self.config["database"].get("active", "Unknown")
            if active == "mysql":
                status_label,status_name,status_script,toggle_item = get_menu_status("MySQL",self.database_name)
            elif active == "sqlite":
                sqlite_name = self.config["database"].get("sqlite",None)
                if sqlite_name:
                    status_label,status_name,status_script,toggle_item = get_menu_status("SQLite3",sqlite_name)
                else:
                    status_label = "Cannot Start Server"
                    status_name = "SQLite3 - Unknown Database Name"
                    status_script = self.server_script
                    toggle_item = pystray.MenuItem("Configure Server", self.show_window)
            else:
                status_label,status_name,status_script,toggle_item = get_menu_status(None,None)
                status_label = "Cannot Start Server"
                status_name = "Unknown Database"
                status_script = self.server_script
                toggle_item = pystray.MenuItem("Configure Server", self.show_window)
            return (
                pystray.MenuItem(status_label, None, enabled=False),
                pystray.MenuItem(status_script,None, enabled=False),
                pystray.MenuItem(status_name, None, enabled=False),
                toggle_item,
                pystray.MenuItem("Open", self.show_window),
                pystray.MenuItem("Exit", self.exit_app)
            )
        self.tray_icon = pystray.Icon("app", image, "Server", pystray.Menu(menu_builder))
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def refresh_tray_menu(self):
        try:
            if hasattr(self, "tray_icon") and self.tray_icon:
                self.tray_icon.update_menu()
        except Exception as e:
            self._append_log(f"[TRAY] Failed to refresh tray menu: {e}\n")

    def tray_toggle_server(self, icon=None, item=None):
        if self.is_server_running():
            confirm = self.ask_yes_no("Stop Server","Confirm Stop Server?")
            if not confirm:
                return
            self.toggle_server_off()
        else:
            self.toggle_server()

    def exit_app(self, icon=None, item=None):
        if hasattr(self, "tray_icon") and self.tray_icon:
            if self.is_server_running():
                confirm = self.ask_yes_no("Server is still running.","Confirm Exit?",default="no")
                if not confirm:
                    return
            self.tray_icon.stop()
        self.root.after(0, self.on_close)

    def ask_string(self, title, prompt, show=None):
        result = simpledialog.askstring(
            title,
            prompt,
            parent=self.root,
            show=show)
        return result
    
    def show_info(self, title, message):
        return messagebox.showinfo(title,message,parent=self.root)

    def show_error(self, title, message):
        return messagebox.showerror(title,message,parent=self.root)

    def show_warning(self, title, message):
        return messagebox.showwarning(title,message,parent=self.root)

    def ask_yes_no(self, title, message, default="yes"):
        return messagebox.askyesno(title,message,parent=self.root,default=default)

    def confirm(self, msg): 
        return self.ask_yes_no("Confirm", msg)

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

def get_boot_task_name():
    project_key = hashlib.sha256(os.path.abspath(PROJECT_DIR).lower().encode("utf-8")).hexdigest()

    return f"{BOOT_TASK_NAME}_{project_key}"

def is_startup_configured():
    result = subprocess.run(
        [
            "schtasks",
            "/Query",
            "/TN", get_boot_task_name()
        ],
        capture_output=True,
        text=True,
        creationflags=subprocess.CREATE_NO_WINDOW
    )

    return result.returncode == 0

def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False

def run_as_admin(args):
    ctypes.windll.shell32.ShellExecuteW(
        None,
        "runas",
        sys.executable,
        " ".join(f'"{arg}"' for arg in args),
        None,
        1
    )

if __name__ == "__main__":
    if "--enable-startup" in sys.argv:
        if not is_admin():
            run_as_admin([
                os.path.abspath(sys.argv[0]),
                "--enable-startup"
            ])
        else:
            DBConfigUI.configure_startup(True)

        sys.exit(0)

    if "--disable-startup" in sys.argv:
        if not is_admin():
            run_as_admin([
                os.path.abspath(sys.argv[0]),
                "--disable-startup"
            ])
        else:
            DBConfigUI.configure_startup(False)

        sys.exit(0)

    root = tk.Tk()
    app = DBConfigUI(root)

    if "--autostart" in sys.argv:
        root.withdraw()

    root.mainloop()
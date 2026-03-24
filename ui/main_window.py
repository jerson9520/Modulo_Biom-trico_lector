import tkinter as tk
from tkinter import ttk, messagebox
from core.sync_service import BiometricSyncService


class MainWindow(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("Sincronizador Biométrico")
        self.geometry("1000x700")
        self.resizable(True, True)

        self.sync_service = BiometricSyncService(base_dir="data")

        self.create_widgets()
        self.load_config_to_ui()

    def create_widgets(self):
        config_frame = ttk.LabelFrame(self, text="Configuración")
        config_frame.pack(fill="x", padx=10, pady=10)

        ttk.Label(config_frame, text="Base URL").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.base_url_var = tk.StringVar()
        ttk.Entry(config_frame, textvariable=self.base_url_var, width=40).grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(config_frame, text="Usuario").grid(row=0, column=2, padx=5, pady=5, sticky="w")
        self.username_var = tk.StringVar()
        ttk.Entry(config_frame, textvariable=self.username_var, width=20).grid(row=0, column=3, padx=5, pady=5)

        ttk.Label(config_frame, text="Contraseña").grid(row=1, column=0, padx=5, pady=5, sticky="w")
        self.password_var = tk.StringVar()
        ttk.Entry(config_frame, textvariable=self.password_var, show="*", width=40).grid(row=1, column=1, padx=5, pady=5)

        ttk.Label(config_frame, text="Employee No").grid(row=1, column=2, padx=5, pady=5, sticky="w")
        self.employee_var = tk.StringVar()
        ttk.Entry(config_frame, textvariable=self.employee_var, width=20).grid(row=1, column=3, padx=5, pady=5)

        ttk.Label(config_frame, text="Max Results").grid(row=2, column=0, padx=5, pady=5, sticky="w")
        self.max_results_var = tk.StringVar(value="30")
        ttk.Entry(config_frame, textvariable=self.max_results_var, width=15).grid(row=2, column=1, padx=5, pady=5, sticky="w")

        ttk.Label(config_frame, text="XML Mode").grid(row=2, column=2, padx=5, pady=5, sticky="w")
        self.xml_mode_var = tk.StringVar(value="valid_today")
        ttk.Combobox(
            config_frame,
            textvariable=self.xml_mode_var,
            values=["valid_today", "incremental"],
            state="readonly",
            width=18
        ).grid(row=2, column=3, padx=5, pady=5)

        actions_frame = ttk.LabelFrame(self, text="Acciones")
        actions_frame.pack(fill="x", padx=10, pady=10)

        ttk.Button(actions_frame, text="Guardar configuración", command=self.save_config_from_ui).pack(side="left", padx=5, pady=5)
        ttk.Button(actions_frame, text="Probar conexión", command=self.test_connection).pack(side="left", padx=5, pady=5)
        ttk.Button(actions_frame, text="Consultar marcaciones", command=self.run_sync).pack(side="left", padx=5, pady=5)
        ttk.Button(actions_frame, text="Enviar pendientes", command=self.send_pending).pack(side="left", padx=5, pady=5)

        status_frame = ttk.LabelFrame(self, text="Estado")
        status_frame.pack(fill="x", padx=10, pady=10)

        self.status_label = ttk.Label(status_frame, text="Listo")
        self.status_label.pack(anchor="w", padx=5, pady=5)

        logs_frame = ttk.LabelFrame(self, text="Logs")
        logs_frame.pack(fill="both", expand=True, padx=10, pady=10)

        self.log_text = tk.Text(logs_frame, height=20)
        self.log_text.pack(fill="both", expand=True, padx=5, pady=5)

    def write_log(self, message):
        self.log_text.insert("end", message + "\n")
        self.log_text.see("end")

    def load_config_to_ui(self):
        try:
            config = self.sync_service.load_config()
            self.base_url_var.set(config.get("base_url", ""))
            self.username_var.set(config.get("username", ""))
            self.password_var.set(config.get("password", ""))
            self.employee_var.set(config.get("employee_no", ""))
            self.max_results_var.set(config.get("max_results", "30"))
            self.xml_mode_var.set(config.get("xml_mode", "valid_today"))
            self.write_log("Configuración cargada correctamente")
        except Exception as e:
            self.write_log("Error cargando configuración: {}".format(str(e)))

    def save_config_from_ui(self):
        try:
            config_data = self.build_config_from_ui()
            result = self.sync_service.save_config(config_data)
            self.write_log(result)
            self.status_label.config(text=result)
            messagebox.showinfo("Configuración", result)
        except Exception as e:
            self.write_log(str(e))
            messagebox.showerror("Error", str(e))

    def test_connection(self):
        try:
            config_data = self.build_config_from_ui()
            result = self.sync_service.test_connection_with_config(config_data)
            self.write_log(result)
            self.status_label.config(text=result)
            messagebox.showinfo("Conexión", result)
        except Exception as e:
            self.write_log(str(e))
            messagebox.showerror("Error", str(e))

    def run_sync(self):
        try:
            config_data = self.build_config_from_ui()
            self.sync_service.save_config(config_data)

            result = self.sync_service.run_sync_with_config(config_data)
            self.write_log(result)
            self.status_label.config(text=result)
            messagebox.showinfo("Sincronización", result)
        except Exception as e:
            self.write_log(str(e))
            messagebox.showerror("Error", str(e))

    def send_pending(self):
        try:
            result = self.sync_service.send_pending()
            self.write_log(result)
            messagebox.showinfo("Nube", result)
        except Exception as e:
            self.write_log(str(e))
            messagebox.showerror("Error", str(e))

    def build_config_from_ui(self):
        return {
            "base_url": self.base_url_var.get().strip(),
            "username": self.username_var.get().strip(),
            "password": self.password_var.get().strip(),
            "employee_no": self.employee_var.get().strip(),
            "max_results": self.max_results_var.get().strip(),
            "xml_mode": self.xml_mode_var.get().strip(),
            "cloud_enabled": "false",
            "destination_url": "",
            "content_type": "application/xml",
            "request_timeout": "30",
        }        
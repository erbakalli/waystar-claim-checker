"""Waystar interface with automation controls and output file shortcuts."""
import tkinter as tk
from tkinter import ttk

from kantime_engine import FieldType
from kantime_engine.state import LifecycleState
from kantime_engine.ui.window import EngineWindow


class WaystarWindow(EngineWindow):
    def _build(self):
        super()._build()
        # Keep the engine's controller bindings, with the compact Cigna layout.
        controls = self.open_button.master.master
        old_buttons = self.open_button.master
        old_shortcuts = self.output_file_button.master
        progress = self.progress.master
        buttons = tk.Frame(controls, bg=self.BG)
        buttons.pack(fill=tk.X, pady=(4, 12), before=progress)
        for name, label, command, color in (
            ("open_button", "Open Browser", self._prepare, self.PRIMARY),
            ("start_button", "Start Automation", self._start, self.SUCCESS),
            ("export_button", "Export Results", self._export, "#475569"),
            ("stop_button", "End Automation", self.controller.stop, self.ERROR),
            ("output_file_button", "Open Output File", self._open_output_file, "#475569"),
        ):
            button = self._button(buttons, label, command, color)
            button.configure(font=("Segoe UI", 10, "bold"), width=1, padx=10, pady=7)
            setattr(self, name, button)
            if name != "export_button":
                button.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8) if name != "output_file_button" else 0)
        old_buttons.destroy()
        old_shortcuts.destroy()

        self.extensions_frame.grid_columnconfigure(0, weight=1)
        self.stats_frame.grid(in_=self.extensions_frame, row=0, column=0, sticky="ew", pady=(12, 12))
        self.stats_frame.tkraise()
        toolbar = tk.Frame(self.extensions_frame, bg=self.BG)
        toolbar.grid(row=0, column=1, sticky="e", pady=(12, 12))
        for name, label, command in (
            ("log_button", "Open Logs", self._open_log),
            ("new_run_button", "New run", self._new_run),
        ):
            button = tk.Button(toolbar, text=label, command=command, font=("Segoe UI", 9),
                               width=10, padx=2, pady=4, cursor="hand2")
            button.pack(side=tk.LEFT, padx=(6, 0))
            setattr(self, name, button)
        # The shared engine updates this reference; the folder shortcut stays hidden.
        self.output_button = tk.Button(toolbar)
        self.settings_button = tk.Button(
            toolbar, text="\u2699", command=self._open_settings,
            font=("Segoe UI Symbol", 13), fg=self.MUTED, bg=self.BG,
            activebackground=self.BG, relief=tk.FLAT, bd=0, width=3, cursor="hand2",
        )
        self.settings_button.pack(side=tk.LEFT, padx=(8, 0))
        self.lifecycle_var = tk.StringVar(value="Ready to open browser")
        tk.Label(progress, textvariable=self.lifecycle_var, bg=self.SURFACE,
                 fg=self.MUTED, font=("Segoe UI", 9), anchor="w").pack(fill=tk.X, pady=(2, 0))
        self.set_state(self.controller.state.value)
        self.set_progress(0, 0, "Waiting to start...")
        # Cigna uses the normal text color for the short introduction.
        for child in self.form.master.grid_slaves(row=1, column=0):
            child.configure(fg=self.TEXT)

    def _refresh_new_run(self, state=None):
        state = state or self.controller.state.value
        selected = "workbook" in self._field_vars and bool(self._field_vars["workbook"].get())
        allowed = state in {LifecycleState.IDLE.value, LifecycleState.READY.value, LifecycleState.FAILED.value}
        self.new_run_button.configure(state="normal" if selected and allowed else "disabled")

    def _open_settings(self):
        existing = getattr(self, "_settings_window", None)
        if existing is not None and existing.winfo_exists():
            existing.lift()
            return
        dialog = self._settings_window = tk.Toplevel(self.root)
        dialog.title("Settings")
        dialog.transient(self.root)
        dialog.resizable(False, False)
        dialog.configure(bg=self.BG, padx=18, pady=16)
        tk.Label(dialog, text="Browser", bg=self.BG, font=("Segoe UI", 10)).pack(anchor="w")
        browser_field = next(field for field in self.application.spec.automation.fields
                             if field.key == "browser_mode")
        self.settings_browser_combo = ttk.Combobox(
            dialog, textvariable=self._field_vars["browser_mode"], values=browser_field.choices,
            state="readonly", width=38, style="Engine.TCombobox",
        )
        self.settings_browser_combo.pack(fill=tk.X, pady=(6, 12))
        tk.Label(dialog, text="Use my open Edge: enable remote debugging at\n"
                 "edge://inspect/#remote-debugging, then click Open Browser.",
                 bg=self.BG, fg=self.MUTED, justify=tk.LEFT, font=("Segoe UI", 9)).pack(anchor="w")
        busy = self.controller.state not in {LifecycleState.IDLE, LifecycleState.READY, LifecycleState.FAILED}
        self.settings_browser_combo.configure(state="disabled" if busy else "readonly")
        tk.Button(dialog, text="Close", command=dialog.destroy, width=10).pack(anchor="e", pady=(16, 0))

    def _render_statistics(self, values):
        for child in self.stats_frame.winfo_children():
            child.destroy()
        text = " | ".join(f"{label}: {value}" for label, value in values.values())
        tk.Label(self.stats_frame, text=text or "Rows: \u2014", bg=self.BG,
                 fg=self.TEXT, font=("Segoe UI", 9), anchor="w").pack(anchor="w")

    def _new_run(self):
        if self.controller.state not in {LifecycleState.IDLE, LifecycleState.READY, LifecycleState.FAILED}:
            return
        self._field_vars["workbook"].set("")
        self._clear_log()
        self.set_progress(0, 0, "Select an input file for a new run.")
        self.lifecycle_var.set("New run")

    def set_progress(self, current, total, detail=""):
        super().set_progress(current, total, detail)
        percent = 100 * min(max(current, 0), total) / total if total > 0 else 0
        self._schedule(lambda: self.progress_percent.set(f"{percent:.1f}% ({current}/{total})" if total else "0%"))

    def _build_activity_display(self, lower):
        self.current_claim_var = tk.StringVar(value="Waiting to start")
        heading = tk.Frame(lower, bg=self.BG)
        heading.grid(row=1, column=0, sticky="ew", pady=(0, 5))
        tk.Label(
            heading, text="Current Claim", font=("Segoe UI", 9),
            bg=self.BG, fg=self.TEXT,
        ).pack(side=tk.LEFT)
        self.loading_frame = tk.Frame(heading, bg=self.BG)
        self.loading_canvas = tk.Canvas(
            self.loading_frame, width=22, height=22, bg=self.BG,
            highlightthickness=0, bd=0,
        )
        self.loading_canvas.pack(side=tk.LEFT, padx=(0, 6))
        self.loading_canvas.create_oval(3, 3, 19, 19, outline=self.BORDER, width=3)
        self._loading_arc = self.loading_canvas.create_arc(
            3, 3, 19, 19, start=0, extent=100, style=tk.ARC,
            outline=self.PRIMARY, width=3,
        )
        tk.Label(self.loading_frame, text="Loading...", font=("Segoe UI", 9),
                 bg=self.BG, fg=self.MUTED).pack(side=tk.LEFT)
        self._loading_after = None
        self._loading_angle = 0
        self._loading_active = False
        self.current_claim_label = tk.Label(
            lower, textvariable=self.current_claim_var,
            font=("Segoe UI", 11), bg=self.SURFACE, fg="#0066A5",
            anchor="w", justify=tk.LEFT, wraplength=690, padx=12, pady=14,
        )
        self.current_claim_label.grid(row=2, column=0, sticky="new")
        def resize_text(event):
            for label in lower.grid_slaves(row=0, column=0) + [self.current_claim_label]:
                label.configure(wraplength=max(240, event.width - 24))
        lower.bind("<Configure>", resize_text)

    def log(self, message, level="info"):
        # Detailed events remain in the execution file; show only the active claim.
        if message.startswith("Opening claim:"):
            self._schedule(lambda: self.current_claim_var.set(message.strip()))

    def _clear_log(self):
        self.current_claim_var.set("Waiting to start")

    def finish_progress(self, current, total, *, stopped=False, complete=False):
        super().finish_progress(current, total, stopped=stopped, complete=complete)
        self._schedule(lambda: self.current_claim_var.set("Stopped" if stopped else "Finished"))

    def _populate_application(self):
        self.payer_var.set("Automatic")
        super()._populate_application()

    def _prepare(self):
        # Open Browser must also work before an Excel file has been selected.
        self.controller.open_browser({"agency": self.agency_var.get(), "payer": self.payer_var.get(),
                                      "browser_mode": self._field_vars["browser_mode"].get()})

    def set_export_recovery(self, available):
        """Offer export retries without requiring another portal automation run."""
        def apply():
            self._export_recovery_available = available
            if available:
                self.export_button.pack(side="left", padx=6, before=self.stop_button)
                self._update_export_recovery_state(self.controller.state.value)
            else:
                self.export_button.pack_forget()

        self._schedule(apply)

    def _update_export_recovery_state(self, state):
        if getattr(self, "_export_recovery_available", False):
            allowed = {LifecycleState.IDLE.value, LifecycleState.READY.value,
                       LifecycleState.FAILED.value}
            self.export_button.configure(state="normal" if state in allowed else "disabled")

    def set_state(self, state):
        super().set_state(state)
        def apply():
            self._update_export_recovery_state(state)
            self._update_loading(state)
            if hasattr(self, "lifecycle_var"):
                self.lifecycle_var.set("Ready" if state == LifecycleState.IDLE.value else state.replace("_", " ").capitalize())
                self._refresh_new_run(state)
                if hasattr(self, "settings_browser_combo") and self.settings_browser_combo.winfo_exists():
                    self.settings_browser_combo.configure(state="disabled" if state in {
                        LifecycleState.PREPARING.value, LifecycleState.RUNNING.value,
                        LifecycleState.EXPORTING.value, LifecycleState.STOPPING.value,
                    } else "readonly")
        self._schedule(apply)

    def _update_loading(self, state):
        if not hasattr(self, "loading_frame"):
            return
        busy = state in {LifecycleState.PREPARING.value, LifecycleState.RUNNING.value,
                         LifecycleState.EXPORTING.value, LifecycleState.STOPPING.value}
        self._loading_active = busy
        if busy:
            self.loading_frame.pack(side=tk.RIGHT)
            if self._loading_after is None:
                self._animate_loading()
        else:
            if self._loading_after is not None:
                self.root.after_cancel(self._loading_after)
                self._loading_after = None
            self.loading_frame.pack_forget()

    def _animate_loading(self):
        self._loading_after = None
        if not self._loading_active:
            return
        self._loading_angle = (self._loading_angle - 24) % 360
        self.loading_canvas.itemconfigure(self._loading_arc, start=self._loading_angle)
        self._loading_after = self.root.after(60, self._animate_loading)

    def _on_close(self):
        self._update_loading(LifecycleState.IDLE.value)
        super()._on_close()

    def _render_fields(self, fields):
        previous = {key: variable.get() for key, variable in self._field_vars.items()}
        for child in self.dynamic_form.winfo_children():
            child.destroy()
        self._field_vars = {}
        self.field_widgets = {}
        self.dynamic_form.grid_columnconfigure(0, minsize=158)
        style = ttk.Style(self.root)
        for name in ("Waystar.TEntry", "Waystar.TSpinbox"):
            style.configure(name, padding=(8, 5), borderwidth=1,
                            fieldbackground=self.SURFACE, foreground=self.TEXT,
                            bordercolor="#9CA3AF", lightcolor=self.SURFACE,
                            darkcolor=self.SURFACE, insertcolor=self.TEXT)
            style.map(name, fieldbackground=[("readonly", self.SURFACE)],
                      bordercolor=[("focus", self.PRIMARY)],
                      foreground=[("readonly", self.TEXT)])
        style.configure("Waystar.TSpinbox", arrowsize=12)
        for row, field in enumerate(fields):
            variable = tk.StringVar(value=str(previous.get(field.key, field.default)))
            self._field_vars[field.key] = variable
            if field.key == "browser_mode":
                continue
            label = tk.Label(self.dynamic_form, text=field.label, font=("Segoe UI", 9),
                             bg=self.BG, fg=self.TEXT, anchor="w")
            label.grid(row=row, column=0, sticky="w", padx=(0, 12), pady=6)
            if field.field_type == FieldType.POSITIVE_INTEGER:
                widget = ttk.Spinbox(self.dynamic_form, from_=1, to=1000000,
                                     textvariable=variable, font=("Segoe UI", 10),
                                     style="Waystar.TSpinbox")
            elif field.field_type in {FieldType.FILE, FieldType.DIRECTORY}:
                display = tk.StringVar(value=variable.get() or "Click to select an input file")
                def update_display(*_args, source=variable, target=display):
                    target.set(source.get() or "Click to select an input file")
                    self._refresh_new_run()
                variable.trace_add("write", update_display)
                widget = ttk.Entry(self.dynamic_form, textvariable=display,
                                   font=("Segoe UI", 10), state="readonly",
                                   cursor="hand2", style="Waystar.TEntry")
                select = lambda _event, item=field, var=variable: self._browse(item, var)
                widget.bind("<Button-1>", select)
                widget.bind("<Return>", select)
                widget.bind("<space>", select)
                label.configure(text=field.label + " (click to select)", cursor="hand2")
                label.bind("<Button-1>", select)
            else:
                widget = ttk.Entry(self.dynamic_form, textvariable=variable,
                                   font=("Segoe UI", 10), style="Waystar.TEntry")
            widget.grid(row=row, column=1, columnspan=2, sticky="ew", pady=6)
            self.field_widgets[field.key] = widget
        self._refresh_new_run()

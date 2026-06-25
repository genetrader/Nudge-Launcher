from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from .config import ModelEntry, load_config, save_config, upsert_model
from .discovery import probe_openai_models
from .renderer import launch_batch, write_batch


class NudgeLauncherApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Nudge Launcher")
        self.geometry("980x620")
        self.minsize(820, 520)
        self.config_data = load_config()
        self.selected_model_id = tk.StringVar()
        self.selected_harness_id = tk.StringVar(value=self.config_data.settings.default_harness_id)
        self.endpoint_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Ready")
        self._build()
        self.refresh_lists()

    def _build(self) -> None:
        root = ttk.Frame(self, padding=12)
        root.pack(fill=tk.BOTH, expand=True)

        top = ttk.Frame(root)
        top.pack(fill=tk.X)
        ttk.Label(top, text="Endpoint").pack(side=tk.LEFT)
        ttk.Entry(top, textvariable=self.endpoint_var).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=8)
        ttk.Button(top, text="Probe/Add", command=self.add_endpoint).pack(side=tk.LEFT)

        body = ttk.PanedWindow(root, orient=tk.HORIZONTAL)
        body.pack(fill=tk.BOTH, expand=True, pady=12)

        left = ttk.Frame(body)
        body.add(left, weight=3)
        ttk.Label(left, text="Models").pack(anchor=tk.W)
        self.model_list = tk.Listbox(left, exportselection=False)
        self.model_list.pack(fill=tk.BOTH, expand=True)
        self.model_list.bind("<<ListboxSelect>>", self.on_model_select)

        right = ttk.Frame(body)
        body.add(right, weight=2)
        ttk.Label(right, text="Harness").pack(anchor=tk.W)
        self.harness_combo = ttk.Combobox(right, textvariable=self.selected_harness_id, state="readonly")
        self.harness_combo.pack(fill=tk.X, pady=(0, 12))

        options = ttk.LabelFrame(right, text="Selected Model")
        options.pack(fill=tk.X)
        self.model_detail = ttk.Label(options, text="No model selected", justify=tk.LEFT)
        self.model_detail.pack(anchor=tk.W, padx=8, pady=8)
        self.nudge_enabled = tk.BooleanVar(value=True)
        self.loop_guard = tk.BooleanVar(value=True)
        ttk.Checkbutton(options, text="Launch nudge watchdog with this model", variable=self.nudge_enabled, command=self.save_selected_options).pack(anchor=tk.W, padx=8)
        ttk.Checkbutton(options, text="Include loop guard in nudges", variable=self.loop_guard, command=self.save_selected_options).pack(anchor=tk.W, padx=8, pady=(0, 8))

        actions = ttk.Frame(right)
        actions.pack(fill=tk.X, pady=12)
        ttk.Button(actions, text="Render Script", command=self.render_selected).pack(side=tk.LEFT)
        ttk.Button(actions, text="Launch", command=self.launch_selected).pack(side=tk.LEFT, padx=8)

        ttk.Label(root, textvariable=self.status_var).pack(anchor=tk.W)

    def refresh_lists(self) -> None:
        self.model_list.delete(0, tk.END)
        for model in self.config_data.models:
            flag = "N" if model.nudge.enabled else "-"
            self.model_list.insert(tk.END, f"[{flag}] {model.name}  {model.endpoint}")
        self.harness_combo["values"] = [h.id for h in self.config_data.harnesses]
        if self.config_data.harnesses and not self.selected_harness_id.get():
            self.selected_harness_id.set(self.config_data.harnesses[0].id)

    def add_endpoint(self) -> None:
        endpoint = self.endpoint_var.get().strip()
        if not endpoint:
            messagebox.showinfo("Endpoint", "Enter a local or API endpoint first.")
            return
        self.status_var.set(f"Probing {endpoint}...")
        self.update_idletasks()
        result = probe_openai_models(endpoint, timeout=4.0)
        if not result.ok:
            messagebox.showerror("Probe failed", result.error)
            self.status_var.set("Probe failed")
            return
        for model in result.models:
            upsert_model(self.config_data, model)
        save_config(self.config_data)
        self.refresh_lists()
        self.status_var.set(f"Added {len(result.models)} model(s) from {result.endpoint}")

    def on_model_select(self, _event=None) -> None:
        model = self.selected_model()
        if not model:
            return
        self.selected_model_id.set(model.id)
        self.nudge_enabled.set(model.nudge.enabled)
        self.loop_guard.set(model.nudge.loop_guard)
        self.model_detail.config(
            text=f"{model.name}\nmodel: {model.model_id}\nendpoint: {model.endpoint}\nctx: {model.context_window:,}"
        )

    def selected_model(self) -> ModelEntry | None:
        selection = self.model_list.curselection()
        if not selection:
            return None
        index = int(selection[0])
        if index >= len(self.config_data.models):
            return None
        return self.config_data.models[index]

    def selected_harness(self):
        harness_id = self.selected_harness_id.get()
        return next((h for h in self.config_data.harnesses if h.id == harness_id), None)

    def save_selected_options(self) -> None:
        model = self.selected_model()
        if not model:
            return
        model.nudge.enabled = self.nudge_enabled.get()
        model.nudge.loop_guard = self.loop_guard.get()
        upsert_model(self.config_data, model)
        save_config(self.config_data)
        self.refresh_lists()

    def render_selected(self):
        model = self.selected_model()
        harness = self.selected_harness()
        if not model or not harness:
            messagebox.showinfo("Render", "Select a model and harness first.")
            return None
        path = write_batch(self.config_data, model, harness)
        self.status_var.set(f"Rendered {path}")
        return path

    def launch_selected(self) -> None:
        path = self.render_selected()
        if path:
            launch_batch(path)


def main() -> None:
    app = NudgeLauncherApp()
    app.mainloop()


if __name__ == "__main__":
    main()


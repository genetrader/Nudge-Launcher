from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from .config import (
    ApiProvider,
    HarnessDefinition,
    ModelEntry,
    load_config,
    remove_api_provider,
    remove_harness,
    save_config,
    slugify,
    upsert_api_provider,
    upsert_harness,
    upsert_model,
)
from .discovery import probe_openai_models
from .harness_discovery import find_harness_candidates, harness_from_executable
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
        self.selected_provider_id = tk.StringVar()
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

        launch_box = ttk.LabelFrame(right, text="Launch Target")
        launch_box.pack(fill=tk.X)
        ttk.Label(launch_box, text="Harness").pack(anchor=tk.W, padx=8, pady=(8, 0))
        self.harness_combo = ttk.Combobox(launch_box, textvariable=self.selected_harness_id, state="readonly")
        self.harness_combo.pack(fill=tk.X, padx=8, pady=(0, 8))

        options = ttk.LabelFrame(right, text="Selected Model")
        options.pack(fill=tk.X, pady=8)
        self.model_detail = ttk.Label(options, text="No model selected", justify=tk.LEFT)
        self.model_detail.pack(anchor=tk.W, padx=8, pady=8)
        self.nudge_enabled = tk.BooleanVar(value=True)
        self.loop_guard = tk.BooleanVar(value=True)
        ttk.Checkbutton(options, text="Launch nudge watchdog with this model", variable=self.nudge_enabled, command=self.save_selected_options).pack(anchor=tk.W, padx=8)
        ttk.Checkbutton(options, text="Include loop guard in nudges", variable=self.loop_guard, command=self.save_selected_options).pack(anchor=tk.W, padx=8, pady=(0, 8))

        actions = ttk.Frame(right)
        actions.pack(fill=tk.X, pady=12)
        ttk.Button(actions, text="Render Script", width=14, command=self.render_selected).pack(side=tk.LEFT)
        ttk.Button(actions, text="Launch", width=10, command=self.launch_selected).pack(side=tk.LEFT, padx=8)

        manage = ttk.Notebook(right)
        manage.pack(fill=tk.BOTH, expand=True, pady=(0, 8))
        self._build_provider_tab(manage)
        self._build_harness_tab(manage)

        ttk.Label(root, textvariable=self.status_var).pack(anchor=tk.W)

    def _build_provider_tab(self, notebook: ttk.Notebook) -> None:
        tab = ttk.Frame(notebook, padding=8)
        notebook.add(tab, text="APIs")
        self.provider_list = tk.Listbox(tab, height=5, exportselection=False)
        self.provider_list.pack(fill=tk.BOTH, expand=True)
        actions = ttk.Frame(tab)
        actions.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(actions, text="Add API", command=self.add_api_provider).pack(side=tk.LEFT)
        ttk.Button(actions, text="Remove", command=self.remove_selected_provider).pack(side=tk.LEFT, padx=8)

    def _build_harness_tab(self, notebook: ttk.Notebook) -> None:
        tab = ttk.Frame(notebook, padding=8)
        notebook.add(tab, text="Harnesses")
        self.harness_list = tk.Listbox(tab, height=5, exportselection=False)
        self.harness_list.pack(fill=tk.BOTH, expand=True)
        self.harness_list.bind("<<ListboxSelect>>", self.on_harness_list_select)
        actions = ttk.Frame(tab)
        actions.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(actions, text="Add Harness", command=self.add_harness).pack(side=tk.LEFT)
        ttk.Button(actions, text="Find Folder", command=self.find_harnesses_in_folder).pack(side=tk.LEFT, padx=8)
        ttk.Button(actions, text="Remove", command=self.remove_selected_harness).pack(side=tk.LEFT)

    def refresh_lists(self) -> None:
        self.model_list.delete(0, tk.END)
        for model in self.config_data.models:
            flag = "N" if model.nudge.enabled else "-"
            self.model_list.insert(tk.END, f"[{flag}] {model.name}  {model.endpoint}")
        self.harness_combo["values"] = [h.id for h in self.config_data.harnesses]
        if self.config_data.harnesses and not self.selected_harness_id.get():
            self.selected_harness_id.set(self.config_data.harnesses[0].id)
        if hasattr(self, "provider_list"):
            self.provider_list.delete(0, tk.END)
            for provider in self.config_data.api_providers:
                envs = ",".join(provider.api_key_envs) or "no-key"
                self.provider_list.insert(tk.END, f"{provider.id}  {provider.base_url}  {envs}")
        if hasattr(self, "harness_list"):
            self.harness_list.delete(0, tk.END)
            for harness in self.config_data.harnesses:
                flag = "N" if harness.supports_nudge else "-"
                custom = "known" if harness.known else "custom"
                self.harness_list.insert(tk.END, f"[{flag}] {harness.id}  {custom}  {harness.command_template}")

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

    def on_harness_list_select(self, _event=None) -> None:
        selection = self.harness_list.curselection()
        if not selection:
            return
        index = int(selection[0])
        if index < len(self.config_data.harnesses):
            self.selected_harness_id.set(self.config_data.harnesses[index].id)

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

    def add_api_provider(self) -> None:
        name = simpledialog.askstring("API Provider", "Provider name", parent=self)
        if not name:
            return
        provider_id = simpledialog.askstring("API Provider", "Provider id", initialvalue=slugify(name), parent=self)
        if not provider_id:
            return
        base_url = simpledialog.askstring("API Provider", "Base URL, usually ending in /v1", parent=self)
        if not base_url:
            return
        envs_raw = simpledialog.askstring(
            "API Provider",
            "API key environment variable names, comma-separated",
            initialvalue="OPENAI_API_KEY",
            parent=self,
        )
        context_raw = simpledialog.askstring(
            "API Provider",
            "Default context window",
            initialvalue="131072",
            parent=self,
        )
        try:
            context_window = int(context_raw or "131072")
        except ValueError:
            messagebox.showerror("API Provider", "Context window must be a number.")
            return
        provider = ApiProvider(
            id=slugify(provider_id),
            name=name,
            base_url=base_url.strip(),
            api_key_envs=[item.strip() for item in (envs_raw or "").split(",") if item.strip()],
            default_context_window=context_window,
        )
        upsert_api_provider(self.config_data, provider)
        save_config(self.config_data)
        self.refresh_lists()
        self.status_var.set(f"Saved API provider {provider.id}")

    def remove_selected_provider(self) -> None:
        selection = self.provider_list.curselection()
        if not selection:
            return
        provider = self.config_data.api_providers[int(selection[0])]
        if not messagebox.askyesno("Remove API", f"Remove API provider {provider.id}?"):
            return
        remove_api_provider(self.config_data, provider.id)
        save_config(self.config_data)
        self.refresh_lists()
        self.status_var.set(f"Removed API provider {provider.id}")

    def add_harness(self) -> None:
        name = simpledialog.askstring("Harness", "Harness name", parent=self)
        if not name:
            return
        harness_id = simpledialog.askstring("Harness", "Harness id", initialvalue=slugify(name), parent=self)
        if not harness_id:
            return
        command = simpledialog.askstring(
            "Harness",
            'Command template. Available fields: {provider}, {model_id}, {extra_args}',
            initialvalue='pi --provider "{provider}" --model "{model_id}" {extra_args}',
            parent=self,
        )
        if not command:
            return
        working_dir = simpledialog.askstring("Harness", "Working directory, optional", initialvalue="", parent=self) or ""
        supports_nudge = messagebox.askyesno("Harness", "Should this harness support Pi-Nudge-Watchdog launch?")
        harness = HarnessDefinition(
            id=slugify(harness_id),
            name=name,
            label=name[:4],
            command_template=command.strip(),
            working_dir=working_dir.strip(),
            known=False,
            supports_nudge=supports_nudge,
        )
        upsert_harness(self.config_data, harness)
        save_config(self.config_data)
        self.selected_harness_id.set(harness.id)
        self.refresh_lists()
        self.status_var.set(f"Saved harness {harness.id}")

    def find_harnesses_in_folder(self) -> None:
        folder = filedialog.askdirectory(parent=self, title="Find harness executables")
        if not folder:
            return
        candidates = find_harness_candidates(folder)
        if not candidates:
            messagebox.showinfo("Find Harnesses", "No known harness executables were found in that folder.")
            return
        labels = "\n".join(f"{c.harness_id}: {c.executable}" for c in candidates)
        if not messagebox.askyesno("Find Harnesses", f"Add these harnesses?\n\n{labels}"):
            return
        added = 0
        for candidate in candidates:
            name = f"{candidate.harness_id} custom"
            harness = harness_from_executable(name, candidate.executable, supports_nudge=candidate.harness_id != "codex")
            harness.id = self._unique_harness_id(harness.id)
            upsert_harness(self.config_data, harness)
            added += 1
        save_config(self.config_data)
        self.refresh_lists()
        self.status_var.set(f"Added {added} harness candidate(s)")

    def remove_selected_harness(self) -> None:
        selection = self.harness_list.curselection()
        if not selection:
            return
        harness = self.config_data.harnesses[int(selection[0])]
        if not messagebox.askyesno("Remove Harness", f"Remove harness {harness.id}?"):
            return
        remove_harness(self.config_data, harness.id)
        save_config(self.config_data)
        self.refresh_lists()
        self.status_var.set(f"Removed harness {harness.id}")

    def _unique_harness_id(self, base_id: str) -> str:
        existing = {h.id for h in self.config_data.harnesses}
        if base_id not in existing:
            return base_id
        suffix = 2
        while f"{base_id}-{suffix}" in existing:
            suffix += 1
        return f"{base_id}-{suffix}"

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

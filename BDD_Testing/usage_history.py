"""
usage_history.py — persistent analysis-session history (FR-008).

Records one JSON record per analysis session and lets an analyst review activity
over time. Session record fields (FR-008-02):

    session_id, analyst_id, project_path, timestamp, total_steps,
    total_smells, smells_by_type, mapping_accuracy, duration_seconds

Capabilities:
  - record_session()            append a session (FR-008-01); atomic write.
  - list_sessions() / view      tabular summary, newest first (FR-008-03).
  - filter_by_smell()           only sessions where a smell type occurred (FR-008-04).
  - trend()                     change in total smells between the two most recent
                                sessions for the same project (FR-008-05).
  - clear(confirm=True)         manual, confirmed truncation only — history is
                                NEVER deleted automatically (FR-008-06).

Human-readable JSON (FR-008-07). Robust: a corrupt history file is backed up
once and replaced with an empty one (with a warning); a non-writable directory
makes recording a non-fatal no-op (UC-008 alternate flow).
"""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

DEFAULT_HISTORY_PATH = "history.json"


@dataclass
class SessionRecord:
    project_path: str
    total_steps: int = 0
    total_smells: int = 0
    smells_by_type: Dict[str, int] = field(default_factory=dict)
    mapping_accuracy: float = 0.0          # coverage % (ground-truth accuracy in Sprint 9)
    duration_seconds: float = 0.0
    analyst_id: str = "anonymous"
    session_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    # What was run: "Smell analysis", "Upload", "Re-analysis" or "Mapping".
    # Older records have no kind; they were all mapping runs.
    kind: str = "Mapping"
    source: str = ""                       # e.g. "Project: BDD_Testing" or "Upload: my-specs"
    total_specs: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def build_session_record(summary: Dict[str, Any], project_path: str,
                         analyst_id: str = "anonymous",
                         duration_seconds: float = 0.0,
                         timestamp: Optional[str] = None) -> SessionRecord:
    """Build a SessionRecord from a report_generator CLI summary dict."""
    rec = SessionRecord(
        project_path=project_path,
        total_steps=int(summary.get("total_steps", 0)),
        total_smells=int(summary.get("total_smells", 0)),
        smells_by_type=dict(summary.get("smells_by_type", {})),
        mapping_accuracy=float(summary.get("mapping_coverage", 0.0)),
        duration_seconds=round(float(duration_seconds), 3),
        analyst_id=analyst_id,
    )
    if timestamp:
        rec.timestamp = timestamp
    return rec


class HistoryManager:
    def __init__(self, path: str = DEFAULT_HISTORY_PATH):
        self.path = path

    # ---------- persistence ----------
    def load_sessions(self) -> List[Dict[str, Any]]:
        """Return all session records; tolerant of a missing/corrupt file."""
        if not os.path.exists(self.path):
            return []
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                raw = f.read()
            if not raw.strip():
                return []
            data = json.loads(raw)
            if isinstance(data, list):
                return data
            if isinstance(data, dict) and isinstance(data.get("sessions"), list):
                return data["sessions"]
            raise ValueError("unexpected history shape")
        except (OSError, json.JSONDecodeError, ValueError) as e:
            print(f"[WARN] history file unreadable ({e}); starting a fresh history.")
            self._backup_broken()
            return []

    def _backup_broken(self):
        try:
            broken = self.path + ".broken"
            if os.path.exists(self.path) and not os.path.exists(broken):
                os.replace(self.path, broken)
        except OSError:
            pass

    def _save(self, sessions: List[Dict[str, Any]]) -> bool:
        try:
            directory = os.path.dirname(os.path.abspath(self.path))
            os.makedirs(directory, exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(sessions, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
            return True
        except OSError as e:
            print(f"[WARN] could not write history to {self.path} ({e}); "
                  "continuing without recording this session.")
            return False

    # ---------- FR-008-01: record ----------
    def record_session(self, record: SessionRecord) -> bool:
        sessions = self.load_sessions()
        sessions.append(record.to_dict())
        return self._save(sessions)

    # ---------- FR-008-03: view ----------
    def list_sessions(self, project_path: Optional[str] = None,
                      newest_first: bool = True) -> List[Dict[str, Any]]:
        sessions = self.load_sessions()
        if project_path is not None:
            sessions = [s for s in sessions if s.get("project_path") == project_path]
        sessions = sorted(sessions, key=lambda s: s.get("timestamp", ""),
                          reverse=newest_first)
        return sessions

    @staticmethod
    def format_table(sessions: List[Dict[str, Any]]) -> str:
        if not sessions:
            return "(no sessions recorded)"
        head = f"{'Timestamp':<26} {'Session':<13} {'Steps':>5} {'Smells':>6} {'Cov%':>6}  Project"
        lines = [head, "-" * len(head)]
        for s in sessions:
            lines.append(
                f"{str(s.get('timestamp',''))[:25]:<26} "
                f"{str(s.get('session_id','')):<13} "
                f"{int(s.get('total_steps',0)):>5} "
                f"{int(s.get('total_smells',0)):>6} "
                f"{float(s.get('mapping_accuracy',0)):>6.1f}  "
                f"{s.get('project_path','')}"
            )
        return "\n".join(lines)

    # ---------- FR-008-04: filter by smell ----------
    def filter_by_smell(self, smell_type: str,
                        project_path: Optional[str] = None) -> List[Dict[str, Any]]:
        return [s for s in self.list_sessions(project_path)
                if int((s.get("smells_by_type") or {}).get(smell_type, 0)) > 0]

    # ---------- FR-008-05: trend ----------
    def trend(self, project_path: str, kind: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Change in total smells between the two most recent sessions of the
        same kind for a project (a smell analysis counts specification smells,
        a mapping run counts mapping smells, so the two are never compared).
        `kind` defaults to the kind of the latest session. None if fewer than
        two such sessions exist."""
        sessions = self.list_sessions(project_path, newest_first=True)
        if sessions:
            kind = kind or sessions[0].get("kind", "Mapping")
            same = ("Smell analysis", "Upload", "Re-analysis") if kind != "Mapping" else ("Mapping",)
            sessions = [s for s in sessions if s.get("kind", "Mapping") in same]
        if len(sessions) < 2:
            return None
        latest, previous = sessions[0], sessions[1]
        delta = int(latest.get("total_smells", 0)) - int(previous.get("total_smells", 0))
        return {
            "project_path": project_path,
            "kind": latest.get("kind", "Mapping"),
            "latest_session": latest.get("session_id"),
            "previous_session": previous.get("session_id"),
            "latest_smells": int(latest.get("total_smells", 0)),
            "previous_smells": int(previous.get("total_smells", 0)),
            "delta": delta,
            "direction": "increased" if delta > 0 else "decreased" if delta < 0 else "unchanged",
        }

    # ---------- FR-008-06: clear (manual + confirmed only) ----------
    def clear(self, confirm: bool = False) -> bool:
        """Truncate history to empty. Requires confirm=True — history is never
        cleared automatically."""
        if not confirm:
            print("[INFO] clear() requires confirm=True; history left intact.")
            return False
        return self._save([])


# ---------------- CLI ----------------
def _main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description="BDD analysis usage history (FR-008)")
    p.add_argument("--history", default=DEFAULT_HISTORY_PATH, help="history.json path")
    sub = p.add_subparsers(dest="cmd", required=True)

    v = sub.add_parser("view", help="list past sessions (newest first)")
    v.add_argument("--project", default=None)

    fl = sub.add_parser("filter", help="sessions where a smell type occurred")
    fl.add_argument("smell_type")
    fl.add_argument("--project", default=None)

    tr = sub.add_parser("trend", help="smell delta between two latest sessions")
    tr.add_argument("project")

    cl = sub.add_parser("clear", help="clear history (needs --yes)")
    cl.add_argument("--yes", action="store_true")

    args = p.parse_args(argv)
    mgr = HistoryManager(args.history)

    if args.cmd == "view":
        print(mgr.format_table(mgr.list_sessions(args.project)))
    elif args.cmd == "filter":
        print(mgr.format_table(mgr.filter_by_smell(args.smell_type, args.project)))
    elif args.cmd == "trend":
        t = mgr.trend(args.project)
        print("Not enough sessions for a trend (need >= 2)." if t is None
              else f"Total smells {t['direction']} by {abs(t['delta'])} "
                   f"({t['previous_smells']} -> {t['latest_smells']}).")
    elif args.cmd == "clear":
        mgr.clear(confirm=args.yes)
        if args.yes:
            print("History cleared.")


if __name__ == "__main__":
    _main()

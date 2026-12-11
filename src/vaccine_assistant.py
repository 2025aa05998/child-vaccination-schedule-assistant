"""Group 148 conversational assistant using a clearly synthetic schedule."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
import json
from pathlib import Path
import re
from typing import Any

try:
    from src.mock_service import MockHistoryService, MockServiceError
except ModuleNotFoundError:
    from mock_service import MockHistoryService, MockServiceError

ROOT = Path(__file__).resolve().parents[1]
SCHEDULE_PATH = ROOT / "data" / "sample_schedule.json"


@dataclass
class Session:
    child_name: str | None = None
    birth_date: date | None = None
    doses: dict[tuple[str, str], date] = field(default_factory=dict)
    pending: dict[str, Any] | None = None
    focused_dose: tuple[str, str] | None = None
    transcript: list[dict[str, str]] = field(default_factory=list)


class VaccineAssistant:
    """Rule-based dialogue manager and mock record service."""

    def __init__(self, schedule_path: Path = SCHEDULE_PATH, service: MockHistoryService | None = None):
        self.schedule = json.loads(schedule_path.read_text())
        self.session = Session()
        self.service = service or MockHistoryService()

    @staticmethod
    def _parse_date(value: str) -> date | None:
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
            try:
                return datetime.strptime(value.strip(), fmt).date()
            except ValueError:
                pass
        return None

    def _extract(self, text: str) -> dict[str, Any]:
        result: dict[str, Any] = {}
        name = re.search(r"(?:child(?:'s)? name is|child is|name is)\s+([A-Za-z][A-Za-z -]*)", text, re.I)
        if name:
            result["child_name"] = name.group(1).strip().rstrip(".,")
        birth = re.search(r"(?:born|birth(?:day)?|dob)\s*(?:is|:)?\s*(\d{4}-\d\d-\d\d|\d\d[-/]\d\d[-/]\d{4})", text, re.I)
        if birth:
            result["birth_date"] = self._parse_date(birth.group(1))
            result["birth_raw"] = birth.group(1)
        dose = re.search(r"\b(HepB|DTaP|IPV|Hib|PCV|Rotavirus)\s*(?:dose\s*)?(\d+)\s*(?:on|date(?:d)?\s*(?:is|:)?|=)\s*(\d{4}-\d\d-\d\d|\d\d[-/]\d\d[-/]\d{4})", text, re.I)
        if dose:
            result["vaccine"] = next((x["name"] for x in self.schedule["vaccines"] if x["name"].lower() == dose.group(1).lower()), dose.group(1))
            result["dose"] = dose.group(2)
            result["dose_date"] = self._parse_date(dose.group(3))
            result["dose_raw"] = dose.group(3)
        else:
            unsupported = re.search(r"\b([A-Za-z][A-Za-z0-9]*)\s*(?:dose\s*)?(\d+)\s*(?:on|date(?:d)?\s*(?:is|:)?|=)\s*(\d{4}-\d\d-\d\d|\d\d[-/]\d\d[-/]\d{4})", text, re.I)
            if unsupported:
                result["vaccine"] = unsupported.group(1)
                result["dose"] = unsupported.group(2)
                result["dose_date"] = self._parse_date(unsupported.group(3))
                result["dose_raw"] = unsupported.group(3)
        if "vaccine" not in result and self.session.focused_dose:
            correction = re.search(r"(?:change|correct|make)\s+(?:the\s+date\s+|it\s+)?(?:to\s+)?(\d{4}-\d\d-\d\d|\d\d[-/]\d\d[-/]\d{4})(?:\s+instead)?", text, re.I)
            if correction:
                result["vaccine"], result["dose"] = self.session.focused_dose
                result["dose_date"] = self._parse_date(correction.group(1))
                result["dose_raw"] = correction.group(1)
        return result

    def due(self, as_of: date | None = None) -> list[dict[str, Any]]:
        if not self.session.birth_date:
            return []
        day = as_of or date.today()
        due = []
        for item in self.schedule["vaccines"]:
            key = (item["name"], item["dose"])
            if int(item["dose"]) > 1 and (item["name"], str(int(item["dose"]) - 1)) not in self.session.doses:
                continue
            if key not in self.session.doses and day >= self._eligible_date(item):
                due.append(item)
        return due

    def _eligible_date(self, item: dict[str, Any]) -> date:
        """Return the later of the schedule age and required interval dates."""
        assert self.session.birth_date is not None
        dates = [self.session.birth_date + timedelta(days=item["due_age_days"])]
        dose_number = int(item["dose"])
        if dose_number > 1:
            previous = self.session.doses.get((item["name"], str(dose_number - 1)))
            if previous:
                interval = item.get("min_interval_from_previous_days", 0)
                dates.append(previous + timedelta(days=interval))
        return max(dates)

    def _history_problem(self) -> str | None:
        """Find a recorded dose that violates the current birth date or dose order."""
        for item in self.schedule["vaccines"]:
            key = (item["name"], item["dose"])
            recorded = self.session.doses.get(key)
            if recorded is None:
                continue
            if int(item["dose"]) > 1 and (item["name"], str(int(item["dose"]) - 1)) not in self.session.doses:
                return f"{item['name']} dose {item['dose']} is missing its previous dose"
            eligible = self._eligible_date(item)
            if recorded < eligible:
                return f"{item['name']} dose {item['dose']} was recorded before {eligible.isoformat()}"
        return None

    def _apply(self, data: dict[str, Any]) -> str:
        if re.search(r"\b(yes|confirm)\b", data.get("text", ""), re.I) and self.session.pending:
            key, administered = self.session.pending["key"], self.session.pending["date"]
            try:
                self.service.save_dose(self.session.doses, key, administered)
            except MockServiceError:
                return "The mock history service is unavailable. No dose was saved. Reply yes to retry or no to cancel."
            self.session.pending = None
            return f"Recorded {key[0]} dose {key[1]} on {administered.isoformat()} for {self.session.child_name or 'the child'}."
        if re.search(r"\b(no|cancel)\b", data.get("text", ""), re.I) and self.session.pending:
            self.session.pending = None
            return "Cancelled. The vaccination history is unchanged."
        if re.search(r"\b(change|correct|make)\s+it\b", data.get("text", ""), re.I) and not self.session.focused_dose:
            return "Which vaccine and dose do you want to correct? Include its name, dose number, and new date."
        if data.get("child_name"):
            self.session.child_name = data["child_name"]
        if "birth_date" in data:
            if data["birth_date"] is None:
                return f"I couldn't read birth date '{data.get('birth_raw')}'. Use YYYY-MM-DD."
            if data["birth_date"] > date.today():
                return "Birth date cannot be in the future. Please correct it using YYYY-MM-DD."
            previous_birth_date = self.session.birth_date
            self.session.birth_date = data["birth_date"]
            problem = self._history_problem()
            if problem:
                self.session.birth_date = previous_birth_date
                return f"That birth date conflicts with the recorded history: {problem}. The birth date is unchanged."
        if data.get("vaccine"):
            name, dose, administered = data["vaccine"], data["dose"], data["dose_date"]
            if administered is None:
                return f"I couldn't read that dose date. Use YYYY-MM-DD."
            matches = [x for x in self.schedule["vaccines"] if x["name"].lower() == name.lower() and x["dose"] == dose]
            if not matches:
                return f"{name} dose {dose} isn't in this sample schedule. I haven't changed the record."
            name = matches[0]["name"]
            if not self.session.birth_date:
                return "Please provide the child's birth date before recording a dose."
            if int(dose) > 1 and (name, str(int(dose) - 1)) not in self.session.doses:
                return f"Please record {name} dose {int(dose) - 1} before dose {dose}."
            if administered < self.session.birth_date or administered > date.today():
                return "Dose date must be on or after birth and not in the future. Please correct it."
            eligible = self._eligible_date(matches[0])
            if administered < eligible:
                return f"{name} dose {dose} cannot be recorded before {eligible.isoformat()} under this sample schedule."
            old = self.session.doses.get((name, dose))
            self.session.doses[(name, dose)] = administered
            problem = self._history_problem()
            if old is None:
                del self.session.doses[(name, dose)]
            else:
                self.session.doses[(name, dose)] = old
            if problem:
                return f"That date conflicts with the recorded history: {problem}. The history is unchanged."
            self.session.pending = {"key": (name, dose), "date": administered}
            self.session.focused_dose = (name, dose)
            prefix = f"This will correct {name} dose {dose} from {old.isoformat()} to {administered.isoformat()}. " if old else ""
            return prefix + f"Please confirm recording {name} dose {dose} on {administered.isoformat()} by replying yes."
        if not self.session.birth_date:
            return "I can help check the sample schedule. Please provide the child's birth date, for example 'born 2025-01-15'."
        if re.search(r"\b(due|next|schedule|check|status)\b", data.get("text", ""), re.I):
            due = self.due()
            if not due:
                return "No unrecorded doses are due yet according to this synthetic sample schedule."
            details = []
            for item in due:
                eligible = self._eligible_date(item).isoformat()
                details.append(f"{item['name']} dose {item['dose']} (due from {eligible})")
            return "According to the synthetic sample schedule, currently due: " + "; ".join(details) + "."
        return "Tell me a dose to record, such as 'DTaP dose 1 on 2025-03-16', or ask which doses are due."

    def reply(self, text: str) -> str:
        parsed = self._extract(text)
        parsed["text"] = text
        answer = self._apply(parsed)
        self.session.transcript.append({"user": text, "assistant": answer})
        return answer

    def summary(self) -> dict[str, Any]:
        return {"child": self.session.child_name, "birth_date": self.session.birth_date.isoformat() if self.session.birth_date else None,
                "recorded_doses": [{"vaccine": n, "dose": d, "date": dt.isoformat()} for (n, d), dt in sorted(self.session.doses.items())],
                "currently_due": [f"{x['name']} dose {x['dose']}" for x in self.due()], "schedule": self.schedule["schedule_name"]}


def chat() -> None:
    assistant = VaccineAssistant()
    print(assistant.schedule["notice"])
    print("Assistant ready. Type 'quit' to end.")
    while True:
        message = input("You: ").strip()
        if message.lower() in {"quit", "exit"}:
            print("Session summary:", json.dumps(assistant.summary(), indent=2))
            break
        print("Assistant:", assistant.reply(message))


if __name__ == "__main__":
    chat()

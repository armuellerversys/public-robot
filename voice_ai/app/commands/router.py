from dataclasses import dataclass, field
import re
from typing import Any

from clients.camera_client import CameraClient
from clients.tts_client import TTSClient
from clients.vehicle_client import VehicleClient
from config import Config

logger = Config.getLogger(__name__)

DEFAULT_FILLER_WORDS: tuple[str, ...] = (
    "please",
    "kindly",
    "can",
    "could",
    "would",
    "you",
    "the",
    "a",
    "an",
    "uh",
    "um",
    "er",
    "ah",
    "now",
    "hey",
)


@dataclass(frozen=True)
class CommandResult:
    intent: str
    parameters: dict[str, Any] = field(default_factory=dict)
    response: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "intent": self.intent,
            "parameters": self.parameters,
            "response": self.response,
        }


@dataclass(frozen=True)
class RouteRule:
    phrases: tuple[str, ...]
    intent: str
    parameters: dict[str, Any]
    response: str
    patterns: tuple[re.Pattern[str], ...] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        compiled = tuple(
            re.compile(rf"\b{re.escape(phrase.strip().lower())}\b")
            for phrase in self.phrases
            if phrase.strip()
        )
        object.__setattr__(self, "patterns", compiled)

    def matches(self, normalized_text: str) -> bool:
        return any(pattern.search(normalized_text) for pattern in self.patterns)


ROUTE_RULES: tuple[RouteRule, ...] = (
    # Vehicle commands
    RouteRule(
        phrases=("stop", "halt"),
        intent="vehicle.drive",
        parameters={"direction": "stop"},
        response="Stop Fahrzeug",
    ),
    RouteRule(
        phrases=("drive forward", "go forward", "move forward"),
        intent="vehicle.drive",
        parameters={"direction": "forward"},
        response="Fahre vorwärts",
    ),
    RouteRule(
        phrases=("drive backward", "go backward", "move backward", "reverse"),
        intent="vehicle.drive",
        parameters={"direction": "backward"},
        response="Fahre rückwärts",
    ),
    RouteRule(
        phrases=("drive right", "go right", "turn right"),
        intent="vehicle.drive",
        parameters={"direction": "right"},
        response="Fahre rechts",
    ),
    RouteRule(
        phrases=("turn left", "go left", "drive left"),
        intent="vehicle.drive",
        parameters={"direction": "left"},
        response="Fahre links",
    ),
    # Camera commands
    RouteRule(
        phrases=("take a picture", "take photo", "snap picture", "capture image"),
        intent="camera.capture",
        parameters={},
        response="Bild aufnehmen",
    ),
    RouteRule(
        phrases=("what do you see", "inspect surroundings", "analyze view"),
        intent="camera.analyze",
        parameters={},
        response="Was siehst du",
    ),
)

UNKNOWN_COMMAND = CommandResult(
    intent="unknown",
    parameters={},
    response="Kommando nicht verstanden",
)


class CommandRouter:
    def __init__(
        self,
        vehicle: VehicleClient | None = None,
        camera: CameraClient | None = None,
        tts: TTSClient | None = None,
        filler_words: tuple[str, ...] = DEFAULT_FILLER_WORDS,
        rules: tuple[RouteRule, ...] = ROUTE_RULES,
    ) -> None:
        self.vehicle = vehicle or VehicleClient()
        self.camera = camera or CameraClient()
        self.tts = tts or TTSClient()
        self.rules = rules
        self._clients: dict[str, Any] = {
            "vehicle": self.vehicle,
            "camera": self.camera,
        }
        cleaned_fillers = [
            re.escape(word.strip().lower())
            for word in filler_words
            if word.strip()
        ]
        self._filler_pattern: re.Pattern[str] | None = (
            re.compile(rf"\b(?:{'|'.join(cleaned_fillers)})\b")
            if cleaned_fillers
            else None
        )

    def normalize_text(self, text: str) -> str:
        cleaned = re.sub(r"[^\w\s]", " ", (text or "").lower())
        if self._filler_pattern is not None:
            cleaned = self._filler_pattern.sub(" ", cleaned)
        return re.sub(r"\s+", " ", cleaned).strip()

    def process(self, text: str) -> dict[str, Any]:
        normalized = self.normalize_text(text)
        logger.info(f"Processing normalized text: '{normalized}' (raw: '{text}')")

        if not normalized:
            return UNKNOWN_COMMAND.to_dict()

        for rule in self.rules:
            if rule.matches(normalized):
                command = CommandResult(
                    intent=rule.intent,
                    parameters=dict(rule.parameters),
                    response=rule.response,
                ).to_dict()
                logger.info(f"Command extracted: {command}")
                return command

        return UNKNOWN_COMMAND.to_dict()

    def execute_command(self, command: dict[str, Any]) -> None:
        intent = command.get("intent", "unknown")
        parameters = command.get("parameters") or {}
        response = command.get("response")

        logger.info(f"Executing intent: {intent}")

        if "." in intent:
            domain, action = intent.split(".", 1)
            client = self._clients.get(domain)
            if client is not None:
                logger.info(f"Executing command: {intent} and parms {parameters}")
                client.execute(intent, parameters)
            else:
                logger.warning(f"No client registered for domain: {domain}")

        if response:
            self.tts.speak(response)
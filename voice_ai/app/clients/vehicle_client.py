import logging
import os
import random
import sys
import time
from typing import Any

import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    stream=sys.stdout,
    force=True,
)
logger = logging.getLogger(__name__)

DIRECTION_TO_COMMAND = {
    "forward": "set_forward",
    "backward": "set_backward",
    "stop": "set_stop",
    "right": "set_right",
    "left": "set_left",
}

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class VehicleClient:
    def __init__(
        self,
        base_url: str | None = None,
        timeout: float = 5.0,
        default_speed: int = 200,
        default_distance: int = 3000,
        max_retries: int = 3,
        backoff_factor: float = 0.5,
    ) -> None:
        self.base_url = (base_url or os.getenv("VEHICLE_URL", "http://192.168.4.8:5001")).rstrip("/")
        self.timeout = timeout
        self.default_speed = default_speed
        self.default_distance = default_distance
        self.max_retries = max(0, max_retries)
        self.backoff_factor = max(0.0, backoff_factor)
        self.session = requests.Session()

    def _resolve_command(self, vehicle_command: str, parameters: dict[str, Any] | None) -> str | None:
        params = parameters or {}
        if vehicle_command != "vehicle.drive":
            logger.warning("Unsupported vehicle command: %s", vehicle_command)
            return None

        direction = params.get("direction")
        command = DIRECTION_TO_COMMAND.get(direction)
        if command is None:
            logger.warning("Unsupported or missing direction: %s", direction)
            return None

        return command

    def _compute_backoff(self, attempt: int) -> float:
        base_delay = self.backoff_factor * (2**attempt)
        jitter = random.uniform(0.0, base_delay * 0.25)
        return base_delay + jitter

    def execute(self, vehicle_command: str, parameters: dict[str, Any] | None = None) -> bool:
        url = f"{self.base_url}/control"
        params = parameters or {}
        logger.info("Executing command=%s params=%s url=%s", vehicle_command, params, url)

        command = self._resolve_command(vehicle_command, params)
        if command is None:
            return False

        payload = {
            "command": command,
            "speed": params.get("speed", self.default_speed),
            "distance": params.get("distance", self.default_distance),
        }

        for attempt in range(self.max_retries + 1):
            try:
                logger.info(
                    "Posting payload=%s to %s (attempt %d/%d)",
                    payload,
                    url,
                    attempt + 1,
                    self.max_retries + 1,
                )
                response = self.session.post(url, data=payload, timeout=self.timeout)

                if response.status_code in RETRYABLE_STATUS_CODES:
                    raise requests.HTTPError(
                        f"Retryable status {response.status_code}: {response.text}",
                        response=response,
                    )

                response.raise_for_status()
                logger.info(
                    "Command '%s' succeeded (status=%s): %s",
                    command,
                    response.status_code,
                    response.text,
                )
                return True

            except (requests.Timeout, requests.ConnectionError, requests.HTTPError) as exc:
                is_retryable_http = (
                    isinstance(exc, requests.HTTPError)
                    and exc.response is not None
                    and exc.response.status_code not in RETRYABLE_STATUS_CODES
                )
                if is_retryable_http or attempt >= self.max_retries:
                    logger.error(
                        "Command '%s' failed after %d attempt(s) at %s: %s",
                        command,
                        attempt + 1,
                        url,
                        exc,
                    )
                    return False

                sleep_seconds = self._compute_backoff(attempt)
                logger.warning(
                    "Transient error on attempt %d/%d (%s). Retrying in %.2fs...",
                    attempt + 1,
                    self.max_retries + 1,
                    exc,
                    sleep_seconds,
                )
                time.sleep(sleep_seconds)

            except requests.RequestException as exc:
                logger.error("Non-retryable request error at %s: %s", url, exc)
                return False

        return False

    def close(self) -> None:
        self.session.close()
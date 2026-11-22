from clients.vehicle_client import VehicleClient
from clients.camera_client import CameraClient
from clients.tts_client import TTSClient
from config import Config

logger = Config.getLogger(__name__)

class CommandRouter:

    def __init__(self):
        self.vehicle = VehicleClient()
        self.camera = CameraClient()
        self.tts = TTSClient()

    def process(self, text):

        text = text.lower().strip()

        logger.info(f"Processing: {text}")

        # ==================================
        # EMERGENCY / STOP
        # ==================================

        if text in [
            "stop",
            "emergency stop",
            "halt"
        ]:
            return {
                "intent": "vehicle.stop",
                "parameters": {},
                "response": "Stopping immediately"
            }

        # ==================================
        # VEHICLE
        # ==================================

        if "drive forward" in text:
            return {
                "intent": "vehicle.drive",
                "parameters": {
                    "direction": "forward"
                },
                "response": "Driving forward"
            }

        if "drive backward" in text:
            return {
                "intent": "vehicle.drive",
                "parameters": {
                    "direction": "backward"
                },
                "response": "Driving backward"
            }

        # ==================================
        # CAMERA
        # ==================================
        if "take a picture" in text:
            return {
                "intent": "camera.capture",
                "parameters": {},
                "response": "Taking a picture"
            }

        if "what do you see" in text:
            return {
                "intent": "camera.analyze",
                "parameters": {},
                "response": "Let me look"
            }

        # ==================================
        # UNKNOWN
        # ==================================
        return {
            "intent": "unknown",
            "parameters": {},
            "response": "I did not understand that command"
        }

    def execute_command(self, command):

        intent = command["intent"]

        parameters = command["parameters"]

        logger.info(
            f"Executing intent: {intent}"
        )

        # =============================
        # VEHICLE COMMANDS
        # =============================
        if intent.startswith("vehicle."):
            vehicle_command = (
                intent.split(".")[1]
            )

            self.vehicle.execute(
                vehicle_command,
                parameters
            )

        # =============================
        # CAMERA COMMANDS
        # =============================
        elif intent.startswith("camera."):
            camera_command = (
                intent.split(".")[1]
            )

            self.camera.execute(
                camera_command,
                parameters
            )

        # =============================
        # TTS RESPONSE
        # =============================
        response = command.get(
            "response"
        )

        if response:
            self.tts.speak(
                response
            )
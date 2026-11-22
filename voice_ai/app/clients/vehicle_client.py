import requests

from config import Config


class VehicleClient:

    def execute(
        self,
        command,
        parameters=None
    ):

        if parameters is None:
            parameters = {}

        try:

            response = requests.post(

                f"{Config.VEHICLE_URL}/command",

                json={
                    "command": command,
                    "parameters": parameters
                },

                timeout=2
            )

            response.raise_for_status()

            return response.json()

        except Exception as error:

            print(
                f"Vehicle communication error: "
                f"{error}"
            )

            return None
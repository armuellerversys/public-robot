import requests

from config import Config


class CameraClient:

    def execute(
        self,
        command,
        parameters=None
    ):

        if parameters is None:
            parameters = {}

        try:

            response = requests.post(

                f"{Config.CAMERA_URL}/command",

                json={
                    "command": command,
                    "parameters": parameters
                },

                timeout=10
            )

            response.raise_for_status()

            return response.json()

        except Exception as error:

            print(
                f"Camera communication error: "
                f"{error}"
            )

            return None
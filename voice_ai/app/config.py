import logging
import os
import sys
import openwakeword.utils

class Config:


    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        stream=sys.stdout,
        force=True
    )

    @staticmethod
    def getLogger(name):
        return logging.getLogger(name)

    @staticmethod
    def load_wakeword_model():
        """
        Load the wake word model.
        """
        openwakeword.utils.download_models(
            model_names=["alexa_v0.1"],
            target_directory="/models"
    ) 
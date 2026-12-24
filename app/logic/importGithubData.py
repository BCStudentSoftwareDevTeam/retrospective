import yaml
import requests


class GitHub:
    def __init__(self):
        with open("app/config/secret_config.yaml", "r") as f:
            config = yaml.safe_load(f)
        
        self.token = config["github"]["token"]

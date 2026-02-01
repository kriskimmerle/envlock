"""Good project with properly declared dependencies."""
import requests
import yaml
from utils import helper_function


def fetch_config(url):
    """Fetch YAML config from URL."""
    response = requests.get(url)
    return yaml.safe_load(response.text)


if __name__ == "__main__":
    config = fetch_config("https://example.com/config.yaml")
    helper_function(config)

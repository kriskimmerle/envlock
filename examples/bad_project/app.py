"""Bad project with mismatched dependencies."""
import requests
import yaml  # Not in requirements! (Should be PyYAML)
from PIL import Image  # Not in requirements! (Should be Pillow)
from utils import process_data


def fetch_and_process(url):
    """Fetch data and process it."""
    response = requests.get(url)
    config = yaml.safe_load(response.text)
    
    # PIL/Pillow not declared
    img = Image.new("RGB", (100, 100))
    
    return process_data(config)


if __name__ == "__main__":
    result = fetch_and_process("https://example.com/data.yaml")
    print(result)

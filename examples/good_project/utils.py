"""Utility functions."""
import json
import os


def helper_function(data):
    """Process data and write to file."""
    output_path = os.path.join("output", "data.json")
    with open(output_path, "w") as f:
        json.dump(data, f)

# envlock

**Requirements completeness auditor for Python projects.**

Zero dependencies. Stdlib only. One file.

## What it does

`envlock` audits whether your `requirements.txt` (or `pyproject.toml`) actually matches what your code imports. It finds:

1. **Undeclared dependencies** — Your code imports `requests` but it's not in requirements.txt. These are "it works on my machine" bugs waiting to happen.
2. **Unused dependencies** — `numpy` is in requirements.txt but no file imports it. Bloat that slows installs and increases attack surface.
3. **Import-to-package mismatches** — You `import PIL` but the package is called `Pillow`. `envlock` knows about 50+ common mismatches.
4. **Stdlib confusion** — Won't flag `os`, `sys`, `json`, etc. as missing dependencies.
5. **Local module detection** — Won't flag imports of your own project's modules.

## Installation

### Direct download (recommended)
```bash
curl -o envlock.py https://raw.githubusercontent.com/kriskimmerle/envlock/main/envlock.py
chmod +x envlock.py
./envlock.py
```

### Or clone the repo
```bash
git clone https://github.com/kriskimmerle/envlock.git
cd envlock
python3 envlock.py
```

### Or add to your PATH
```bash
curl -o ~/.local/bin/envlock https://raw.githubusercontent.com/kriskimmerle/envlock/main/envlock.py
chmod +x ~/.local/bin/envlock
envlock
```

## Usage

### Basic audit
```bash
# Audit current directory
python3 envlock.py

# Audit specific project
python3 envlock.py /path/to/project

# Specify requirements file
python3 envlock.py -r requirements-dev.txt
```

### CI/CD mode
```bash
# Exit with code 1 if errors found (perfect for CI)
python3 envlock.py --check
```

### Output formats
```bash
# Human-readable text (default)
python3 envlock.py

# JSON output (for tooling)
python3 envlock.py --format json
```

### Filtering
```bash
# Only show errors and warnings (hide info)
python3 envlock.py --severity warning

# Only show errors
python3 envlock.py -q

# Ignore specific rules
python3 envlock.py --ignore EL002 --ignore EL004

# Ignore specific packages
python3 envlock.py --ignore-package pytest --ignore-package black
```

### List all rules
```bash
python3 envlock.py --list-rules
```

## Rules

| Rule | Severity | Description |
|------|----------|-------------|
| **EL001** | ERROR | Undeclared dependency — import found in code but not in requirements |
| **EL002** | WARNING | Unused dependency — package in requirements but never imported |
| **EL003** | INFO | Import name mismatch possible — import might map to differently-named package |
| **EL004** | INFO | Conditional import without fallback — try/except ImportError without fallback |
| **EL005** | WARNING | requirements.txt and pyproject.toml disagree on dependencies |

## Examples

### Good project ✓
```
✓ No issues found
```

### Bad project ✗
```
✗ [EL001] Import 'yaml' (package: 'pyyaml') not found in requirements
✗ [EL001] Import 'PIL' (package: 'pillow') not found in requirements
⚠ [EL002] Package 'numpy' in requirements but never imported
⚠ [EL002] Package 'beautifulsoup4' in requirements but never imported

2 errors, 2 warnings
```

## Import-to-Package Mappings

`envlock` knows about these common mismatches (and more):

| Import | Package Name |
|--------|--------------|
| `cv2` | `opencv-python` |
| `PIL` | `Pillow` |
| `yaml` | `PyYAML` |
| `bs4` | `beautifulsoup4` |
| `sklearn` | `scikit-learn` |
| `dateutil` | `python-dateutil` |
| `dotenv` | `python-dotenv` |
| `jwt` | `PyJWT` |

See the full list in `envlock.py` (search for `IMPORT_TO_PACKAGE`).

## How it works

1. **AST-based import extraction** — Parses your Python files using the `ast` module to find all imports
2. **Requirements parsing** — Handles both `requirements.txt` and `pyproject.toml`
3. **Stdlib detection** — Uses `sys.stdlib_module_names` (Python 3.10+) with fallback for older versions
4. **Local module detection** — Identifies your project's own modules to avoid false positives
5. **.gitignore support** — Respects your `.gitignore` patterns when scanning files

## Why envlock?

**"It works on my machine"** is usually a dependency problem. You have the package installed globally, or in a conda environment, or left over from another project. Your CI fails. Your teammate can't run it. Production breaks.

`envlock` catches this **before** you push.

**Bloated requirements** slow down installs, increase your attack surface (more deps = more CVEs), and confuse new contributors. If you're not using it, why is it there?

`envlock` finds the cruft.

## Requirements

- Python 3.7+
- No dependencies (stdlib only)

## License

MIT License - see LICENSE file.

## Contributing

Issues and PRs welcome at https://github.com/kriskimmerle/envlock

## Author

Built by [@kriskimmerle](https://github.com/kriskimmerle)

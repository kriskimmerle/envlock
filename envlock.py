#!/usr/bin/env python3
"""
envlock - Requirements completeness auditor for Python projects.
Zero dependencies, stdlib only.
"""
import argparse
import ast
import json
import os
import re
import sys
from pathlib import Path
from typing import Set, Dict, List, Tuple, Optional

__version__ = "1.0.0"

# Import name → package name mapping for common mismatches
IMPORT_TO_PACKAGE = {
    "cv2": "opencv-python",
    "PIL": "Pillow",
    "yaml": "PyYAML",
    "bs4": "beautifulsoup4",
    "sklearn": "scikit-learn",
    "attr": "attrs",
    "dateutil": "python-dateutil",
    "gi": "PyGObject",
    "wx": "wxPython",
    "Crypto": "pycryptodome",
    "serial": "pyserial",
    "usb": "pyusb",
    "dotenv": "python-dotenv",
    "jwt": "PyJWT",
    "magic": "python-magic",
    "lxml": "lxml",
    "git": "GitPython",
    "github": "PyGithub",
    "redis": "redis",
    "celery": "celery",
    "flask": "Flask",
    "django": "Django",
    "fastapi": "fastapi",
    "sqlalchemy": "SQLAlchemy",
    "alembic": "alembic",
    "boto3": "boto3",
    "botocore": "botocore",
    "google": "google-cloud",
    "azure": "azure",
    "pydantic": "pydantic",
    "httpx": "httpx",
    "aiohttp": "aiohttp",
    "starlette": "starlette",
    "uvicorn": "uvicorn",
    "gunicorn": "gunicorn",
    "pytest": "pytest",
    "numpy": "numpy",
    "pandas": "pandas",
    "matplotlib": "matplotlib",
    "scipy": "scipy",
    "torch": "torch",
    "tensorflow": "tensorflow",
    "tf": "tensorflow",
    "keras": "keras",
    "requests": "requests",
    "urllib3": "urllib3",
    "click": "click",
    "jinja2": "Jinja2",
    "markupsafe": "MarkupSafe",
    "werkzeug": "Werkzeug",
    "itsdangerous": "ItsDangerous",
    "cryptography": "cryptography",
    "cffi": "cffi",
    "greenlet": "greenlet",
    "psycopg2": "psycopg2-binary",
    "MySQLdb": "mysqlclient",
    "pymongo": "pymongo",
}

# Fallback stdlib list for Python < 3.10
STDLIB_FALLBACK = {
    "abc", "aifc", "argparse", "array", "ast", "asynchat", "asyncio", "asyncore",
    "atexit", "audioop", "base64", "bdb", "binascii", "binhex", "bisect", "builtins",
    "bz2", "calendar", "cgi", "cgitb", "chunk", "cmath", "cmd", "code", "codecs",
    "codeop", "collections", "colorsys", "compileall", "concurrent", "configparser",
    "contextlib", "contextvars", "copy", "copyreg", "cprofile", "crypt", "csv", "ctypes",
    "curses", "dataclasses", "datetime", "dbm", "decimal", "difflib", "dis", "distutils",
    "doctest", "email", "encodings", "enum", "errno", "faulthandler", "fcntl", "filecmp",
    "fileinput", "fnmatch", "formatter", "fractions", "ftplib", "functools", "gc",
    "getopt", "getpass", "gettext", "glob", "graphlib", "grp", "gzip", "hashlib",
    "heapq", "hmac", "html", "http", "imaplib", "imghdr", "imp", "importlib", "inspect",
    "io", "ipaddress", "itertools", "json", "keyword", "lib2to3", "linecache", "locale",
    "logging", "lzma", "mailbox", "mailcap", "marshal", "math", "mimetypes", "mmap",
    "modulefinder", "multiprocessing", "netrc", "nis", "nntplib", "numbers", "operator",
    "optparse", "os", "ossaudiodev", "parser", "pathlib", "pdb", "pickle", "pickletools",
    "pipes", "pkgutil", "platform", "plistlib", "poplib", "posix", "posixpath", "pprint",
    "profile", "pstats", "pty", "pwd", "py_compile", "pyclbr", "pydoc", "queue", "quopri",
    "random", "re", "readline", "reprlib", "resource", "rlcompleter", "runpy", "sched",
    "secrets", "select", "selectors", "shelve", "shlex", "shutil", "signal", "site",
    "smtpd", "smtplib", "sndhdr", "socket", "socketserver", "spwd", "sqlite3", "ssl",
    "stat", "statistics", "string", "stringprep", "struct", "subprocess", "sunau",
    "symbol", "symtable", "sys", "sysconfig", "syslog", "tabnanny", "tarfile", "telnetlib",
    "tempfile", "termios", "test", "textwrap", "threading", "time", "timeit", "tkinter",
    "token", "tokenize", "tomllib", "trace", "traceback", "tracemalloc", "tty", "turtle",
    "turtledemo", "types", "typing", "unicodedata", "unittest", "urllib", "uu", "uuid",
    "venv", "warnings", "wave", "weakref", "webbrowser", "winreg", "winsound", "wsgiref",
    "xdrlib", "xml", "xmlrpc", "zipapp", "zipfile", "zipimport", "zlib", "_thread",
}

# Rule definitions
RULES = {
    "EL001": {
        "severity": "ERROR",
        "description": "Undeclared dependency - import found in code but not in requirements"
    },
    "EL002": {
        "severity": "WARNING",
        "description": "Unused dependency - package in requirements but never imported"
    },
    "EL003": {
        "severity": "INFO",
        "description": "Import name mismatch possible - import might map to differently-named package"
    },
    "EL004": {
        "severity": "INFO",
        "description": "Conditional import without fallback - try/except ImportError without fallback"
    },
    "EL005": {
        "severity": "WARNING",
        "description": "requirements.txt and pyproject.toml disagree on dependencies"
    },
}


class Issue:
    """Represents a single audit issue."""
    def __init__(self, rule_id: str, message: str, file: Optional[str] = None, line: Optional[int] = None):
        self.rule_id = rule_id
        self.severity = RULES[rule_id]["severity"]
        self.message = message
        self.file = file
        self.line = line

    def to_dict(self):
        return {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "message": self.message,
            "file": self.file,
            "line": self.line,
        }


class GitignorePattern:
    """Handle .gitignore pattern matching."""
    @staticmethod
    def parse_gitignore(gitignore_path: Path) -> List[str]:
        """Parse .gitignore file and return list of patterns."""
        if not gitignore_path.exists():
            return []
        patterns = []
        with open(gitignore_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    patterns.append(line)
        return patterns

    @staticmethod
    def match(path: Path, patterns: List[str], root: Path) -> bool:
        """Check if path matches any .gitignore pattern."""
        rel_path = path.relative_to(root)
        path_str = str(rel_path)
        
        for pattern in patterns:
            # Simple pattern matching (simplified, not full gitignore spec)
            if pattern.endswith('/'):
                # Directory pattern
                if path.is_dir() and (path_str.startswith(pattern[:-1]) or path_str == pattern[:-1]):
                    return True
            elif '*' in pattern:
                # Glob pattern
                regex = pattern.replace('.', r'\.').replace('*', '.*')
                if re.match(regex, path_str):
                    return True
            else:
                # Exact match
                if path_str == pattern or path_str.startswith(pattern + '/'):
                    return True
        return False


class ImportExtractor(ast.NodeVisitor):
    """Extract imports from Python AST."""
    def __init__(self):
        self.imports: Set[str] = set()
        self.conditional_imports: Dict[str, bool] = {}  # import -> has_fallback
        self.in_try = False
        self.current_try_imports = []

    def visit_Import(self, node):
        for alias in node.names:
            module = alias.name.split('.')[0]
            if self.in_try:
                self.current_try_imports.append(module)
            self.imports.add(module)
        self.generic_visit(node)

    def visit_ImportFrom(self, node):
        if node.module:
            module = node.module.split('.')[0]
            if self.in_try:
                self.current_try_imports.append(module)
            self.imports.add(module)
        self.generic_visit(node)

    def visit_Try(self, node):
        old_in_try = self.in_try
        old_try_imports = self.current_try_imports.copy()
        
        self.in_try = True
        self.current_try_imports = []
        
        # Visit try block
        for child in node.body:
            self.visit(child)
        
        # Check handlers for ImportError
        has_import_error_handler = any(
            handler.type and (
                (isinstance(handler.type, ast.Name) and handler.type.id == 'ImportError') or
                (isinstance(handler.type, ast.Tuple) and any(
                    isinstance(exc, ast.Name) and exc.id == 'ImportError' 
                    for exc in handler.type.elts
                ))
            )
            for handler in node.handlers
        )
        
        # Mark conditional imports
        if has_import_error_handler:
            for imp in self.current_try_imports:
                self.conditional_imports[imp] = len(node.orelse) > 0 or len(node.handlers) > 0
        
        # Visit handlers and else
        for handler in node.handlers:
            for child in handler.body:
                self.visit(child)
        for child in node.orelse:
            self.visit(child)
        for child in node.finalbody:
            self.visit(child)
        
        self.in_try = old_in_try
        self.current_try_imports = old_try_imports


def get_stdlib_modules() -> Set[str]:
    """Get set of stdlib module names."""
    if sys.version_info >= (3, 10):
        return set(sys.stdlib_module_names)
    return STDLIB_FALLBACK


def normalize_package_name(name: str) -> str:
    """Normalize package name for comparison."""
    # Remove version specifiers
    name = re.split(r'[<>=!]', name)[0].strip()
    # Remove extras
    name = re.sub(r'\[.*?\]', '', name)
    # Lowercase and convert hyphens to underscores
    return name.lower().replace('-', '_')


def parse_requirements_txt(path: Path) -> Set[str]:
    """Parse requirements.txt and return set of package names."""
    packages = set()
    if not path.exists():
        return packages
    
    with open(path) as f:
        for line in f:
            line = line.strip()
            # Skip comments and empty lines
            if not line or line.startswith('#'):
                continue
            # Skip -e and other options
            if line.startswith('-'):
                continue
            # Extract package name
            pkg = re.split(r'[<>=!;#]', line)[0].strip()
            if pkg:
                packages.add(normalize_package_name(pkg))
    
    return packages


def parse_pyproject_toml(path: Path) -> Set[str]:
    """Parse pyproject.toml and return set of package names."""
    packages = set()
    if not path.exists():
        return packages
    
    with open(path) as f:
        content = f.read()
    
    # Simple TOML parsing for [project.dependencies]
    in_dependencies = False
    for line in content.split('\n'):
        line = line.strip()
        
        if line == '[project.dependencies]':
            in_dependencies = True
            continue
        elif line.startswith('[') and in_dependencies:
            break
        
        if in_dependencies and line and not line.startswith('#'):
            # Extract package name from dependency string
            match = re.match(r'^["\']?([a-zA-Z0-9_-]+)', line)
            if match:
                packages.add(normalize_package_name(match.group(1)))
    
    return packages


def find_python_files(root: Path, gitignore_patterns: List[str]) -> List[Path]:
    """Find all Python files in directory, respecting .gitignore."""
    python_files = []
    
    for path in root.rglob('*.py'):
        if GitignorePattern.match(path, gitignore_patterns, root):
            continue
        python_files.append(path)
    
    return python_files


def find_local_modules(root: Path) -> Set[str]:
    """Find local module names in the project."""
    local_modules = set()
    
    # Add directories with __init__.py as packages
    for path in root.rglob('__init__.py'):
        if path.parent != root:
            local_modules.add(path.parent.name)
    
    # Add top-level Python files (without .py)
    for path in root.glob('*.py'):
        if path.stem != '__init__':
            local_modules.add(path.stem)
    
    return local_modules


def extract_imports(file_path: Path) -> Tuple[Set[str], Dict[str, bool]]:
    """Extract imports from a Python file."""
    try:
        with open(file_path) as f:
            tree = ast.parse(f.read(), filename=str(file_path))
        
        extractor = ImportExtractor()
        extractor.visit(tree)
        return extractor.imports, extractor.conditional_imports
    except SyntaxError:
        return set(), {}
    except Exception:
        return set(), {}


def audit_project(
    project_dir: Path,
    requirements_file: Optional[Path] = None,
    ignore_rules: Set[str] = None,
    ignore_packages: Set[str] = None,
) -> List[Issue]:
    """Audit project for dependency issues."""
    issues = []
    ignore_rules = ignore_rules or set()
    ignore_packages = ignore_packages or set()
    
    # Parse .gitignore
    gitignore_path = project_dir / '.gitignore'
    gitignore_patterns = GitignorePattern.parse_gitignore(gitignore_path)
    # Add common excludes
    gitignore_patterns.extend(['.git/', '__pycache__/', '*.pyc', '.venv/', 'venv/', '.env/'])
    
    # Find requirements files
    req_txt_path = requirements_file or project_dir / 'requirements.txt'
    pyproject_path = project_dir / 'pyproject.toml'
    
    req_txt_packages = parse_requirements_txt(req_txt_path)
    pyproject_packages = parse_pyproject_toml(pyproject_path)
    
    # EL005: Check for disagreement
    if "EL005" not in ignore_rules and req_txt_packages and pyproject_packages:
        if req_txt_packages != pyproject_packages:
            missing_in_pyproject = req_txt_packages - pyproject_packages
            missing_in_req = pyproject_packages - req_txt_packages
            msg = "requirements.txt and pyproject.toml have different dependencies"
            if missing_in_pyproject:
                msg += f" (in requirements.txt but not pyproject.toml: {', '.join(sorted(missing_in_pyproject))})"
            if missing_in_req:
                msg += f" (in pyproject.toml but not requirements.txt: {', '.join(sorted(missing_in_req))})"
            issues.append(Issue("EL005", msg))
    
    # Use whichever requirements file exists, prefer requirements.txt
    declared_packages = req_txt_packages or pyproject_packages
    
    # Get stdlib and local modules
    stdlib_modules = get_stdlib_modules()
    local_modules = find_local_modules(project_dir)
    
    # Find all Python files
    python_files = find_python_files(project_dir, gitignore_patterns)
    
    # Extract all imports
    all_imports = set()
    all_conditional_imports = {}
    
    for py_file in python_files:
        imports, conditional = extract_imports(py_file)
        all_imports.update(imports)
        all_conditional_imports.update(conditional)
    
    # Filter out stdlib and local modules
    third_party_imports = all_imports - stdlib_modules - local_modules
    
    # Apply import-to-package mapping
    mapped_imports = {}
    for imp in third_party_imports:
        # Check if this import has a known mapping
        package_name = IMPORT_TO_PACKAGE.get(imp, imp)
        mapped_imports[imp] = normalize_package_name(package_name)
    
    # EL001: Undeclared dependencies
    if "EL001" not in ignore_rules:
        for imp, pkg in mapped_imports.items():
            if pkg not in ignore_packages and pkg not in declared_packages:
                issues.append(Issue(
                    "EL001",
                    f"Import '{imp}' (package: '{pkg}') not found in requirements"
                ))
    
    # EL002: Unused dependencies
    if "EL002" not in ignore_rules:
        for pkg in declared_packages:
            if pkg not in ignore_packages:
                # Check if this package is imported (considering mappings)
                is_used = pkg in mapped_imports.values()
                # Also check if package name matches import name directly
                if not is_used and pkg in third_party_imports:
                    is_used = True
                
                if not is_used:
                    issues.append(Issue(
                        "EL002",
                        f"Package '{pkg}' in requirements but never imported"
                    ))
    
    # EL004: Conditional imports without fallback
    if "EL004" not in ignore_rules:
        for imp, has_fallback in all_conditional_imports.items():
            if not has_fallback and imp in third_party_imports:
                pkg = mapped_imports.get(imp, imp)
                if pkg not in ignore_packages:
                    issues.append(Issue(
                        "EL004",
                        f"Conditional import '{imp}' has no fallback (consider marking as optional in requirements)"
                    ))
    
    return issues


def filter_issues(issues: List[Issue], min_severity: str) -> List[Issue]:
    """Filter issues by minimum severity."""
    severity_order = {"INFO": 0, "WARNING": 1, "ERROR": 2}
    min_level = severity_order.get(min_severity.upper(), 0)
    
    return [
        issue for issue in issues
        if severity_order.get(issue.severity, 0) >= min_level
    ]


def format_text(issues: List[Issue], quiet: bool = False) -> str:
    """Format issues as text output."""
    if not issues:
        return "✓ No issues found"
    
    lines = []
    error_count = sum(1 for i in issues if i.severity == "ERROR")
    warning_count = sum(1 for i in issues if i.severity == "WARNING")
    info_count = sum(1 for i in issues if i.severity == "INFO")
    
    if not quiet:
        for issue in issues:
            symbol = "✗" if issue.severity == "ERROR" else "⚠" if issue.severity == "WARNING" else "ℹ"
            lines.append(f"{symbol} [{issue.rule_id}] {issue.message}")
    else:
        # Quiet mode: only errors
        for issue in issues:
            if issue.severity == "ERROR":
                lines.append(f"✗ [{issue.rule_id}] {issue.message}")
    
    if not quiet or error_count > 0:
        lines.append("")
        summary_parts = []
        if error_count:
            summary_parts.append(f"{error_count} error{'s' if error_count != 1 else ''}")
        if warning_count and not quiet:
            summary_parts.append(f"{warning_count} warning{'s' if warning_count != 1 else ''}")
        if info_count and not quiet:
            summary_parts.append(f"{info_count} info")
        lines.append(", ".join(summary_parts))
    
    return "\n".join(lines)


def format_json(issues: List[Issue]) -> str:
    """Format issues as JSON output."""
    return json.dumps([issue.to_dict() for issue in issues], indent=2)


def list_rules():
    """Print all available rules."""
    print("envlock rules:\n")
    for rule_id, info in sorted(RULES.items()):
        print(f"{rule_id} ({info['severity']}): {info['description']}")


def main():
    parser = argparse.ArgumentParser(
        description="envlock - Requirements completeness auditor for Python projects",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "project_dir",
        nargs="?",
        default=".",
        help="Project directory to audit (default: current directory)"
    )
    parser.add_argument(
        "-r", "--requirements",
        type=Path,
        help="Requirements file path (auto-detect by default)"
    )
    parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text)"
    )
    parser.add_argument(
        "--severity",
        choices=["info", "warning", "error"],
        default="info",
        help="Minimum severity level to report (default: info)"
    )
    parser.add_argument(
        "--ignore",
        action="append",
        dest="ignore_rules",
        metavar="RULE_ID",
        help="Ignore specific rule (can be repeated)"
    )
    parser.add_argument(
        "--ignore-package",
        action="append",
        dest="ignore_packages",
        metavar="PKG",
        help="Ignore specific package (can be repeated)"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit with code 1 if errors found (CI mode)"
    )
    parser.add_argument(
        "--list-rules",
        action="store_true",
        help="List all available rules and exit"
    )
    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="Only show errors"
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"envlock {__version__}"
    )
    
    args = parser.parse_args()
    
    if args.list_rules:
        list_rules()
        return 0
    
    project_dir = Path(args.project_dir).resolve()
    
    if not project_dir.exists():
        print(f"Error: Directory '{project_dir}' does not exist", file=sys.stderr)
        return 1
    
    if not project_dir.is_dir():
        print(f"Error: '{project_dir}' is not a directory", file=sys.stderr)
        return 1
    
    ignore_rules = set(args.ignore_rules or [])
    ignore_packages = set(normalize_package_name(pkg) for pkg in (args.ignore_packages or []))
    
    # Run audit
    issues = audit_project(
        project_dir,
        requirements_file=args.requirements,
        ignore_rules=ignore_rules,
        ignore_packages=ignore_packages,
    )
    
    # Filter by severity
    issues = filter_issues(issues, args.severity)
    
    # Output
    if args.format == "json":
        print(format_json(issues))
    else:
        print(format_text(issues, quiet=args.quiet))
    
    # Exit code
    if args.check:
        has_errors = any(issue.severity == "ERROR" for issue in issues)
        return 1 if has_errors else 0
    
    return 0


if __name__ == "__main__":
    sys.exit(main())

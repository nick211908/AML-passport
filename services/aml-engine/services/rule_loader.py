"""Rule loading service."""
import os
import yaml
from typing import List, Dict, Any


class RuleLoader:
    """Service for loading rules from YAML files."""

    def __init__(self, rules_file_path: str):
        """Initialize with rules file path."""
        self._rules_file_path = rules_file_path
        self._file_mtime = 0.0

    def load_rules(self) -> List[Dict[str, Any]]:
        """Load rules from YAML file if modified."""
        try:
            current_mtime = os.path.getmtime(self._rules_file_path)
            if current_mtime <= self._file_mtime:
                return []  # No changes

            with open(self._rules_file_path, 'r') as f:
                content = self._strip_docstrings(f.read())

            config = yaml.safe_load(content)
            self._file_mtime = current_mtime

            return config.get('rules', []) if config else []

        except Exception as e:
            print(f"Warning: Failed to load rules from {self._rules_file_path}: {e}")
            return []

    def _strip_docstrings(self, content: str) -> str:
        """Remove module-level docstrings from YAML content."""
        lines = content.split('\n')
        yaml_lines = []
        in_docstring = False

        for line in lines:
            stripped = line.strip()
            if stripped.startswith('"""') or stripped.startswith("'''"):
                in_docstring = not in_docstring
                continue
            if not in_docstring:
                yaml_lines.append(line)

        return '\n'.join(yaml_lines)

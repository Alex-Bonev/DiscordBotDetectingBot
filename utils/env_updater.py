"""
Utility functions for updating .env file at runtime.
"""

import os
from pathlib import Path
from typing import Optional


def update_env_variable(key: str, value: str, env_path: Optional[str] = None) -> bool:
    """
    Update or add a variable in the .env file.

    Args:
        key: The environment variable key
        value: The value to set
        env_path: Path to .env file (defaults to .env in project root)

    Returns:
        True if successful, False otherwise
    """
    if env_path is None:
        # Default to .env in project root
        project_root = Path(__file__).parent.parent
        env_path = project_root / ".env"
    else:
        env_path = Path(env_path)

    if not env_path.exists():
        # Create .env file if it doesn't exist
        env_path.touch()
        env_path.write_text(f"{key}={value}\n")
        return True

    # Read existing content
    lines = env_path.read_text().splitlines()

    # Check if key already exists
    key_found = False
    updated_lines = []

    for line in lines:
        # Skip empty lines and comments
        if not line.strip() or line.strip().startswith('#'):
            updated_lines.append(line)
            continue

        # Check if this line contains our key
        if '=' in line:
            existing_key = line.split('=', 1)[0].strip()
            if existing_key == key:
                # Update existing key
                updated_lines.append(f"{key}={value}")
                key_found = True
            else:
                updated_lines.append(line)
        else:
            updated_lines.append(line)

    # If key wasn't found, add it
    if not key_found:
        updated_lines.append(f"{key}={value}")

    # Write back to file
    env_path.write_text('\n'.join(updated_lines) + '\n')

    # Update the environment variable in the current process
    os.environ[key] = value

    return True

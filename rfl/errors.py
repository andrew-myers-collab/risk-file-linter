"""Error type for problems that stop the run (exit code 2)."""


class UsageError(Exception):
    """Bad arguments, a missing file or column, or a bad policy."""

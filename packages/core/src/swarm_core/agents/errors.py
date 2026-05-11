"""Exception types for the agent loader."""

from __future__ import annotations


class AgentError(Exception):
    """Base class for all agent loading / validation errors."""


class AgentLoadError(AgentError):
    """Raised when an agent YAML file fails to parse or validate.

    The message should always include the source path and a human-readable
    explanation so that startup logs point operators at the offending file.
    """


class DuplicateAgentError(AgentError):
    """Raised when two YAML files declare the same agent `id`."""

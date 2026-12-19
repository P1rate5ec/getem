"""getem: pluggable research-and-workflow tools derived from a critical
review of 29 methods taught in a creator's short videos.

Every tool shares one pipeline: typed input -> compliance checks -> steps
(gather / analyze / llm) -> structured result + Markdown report.
"""

__version__ = "0.3.0"

from .core.spec import InputField, Step, ToolSpec, Source, ComplianceRule  # noqa: E402
from .core.base import Tool  # noqa: E402
from .core.registry import registry, discover  # noqa: E402
from .core.pipeline import run_tool, PipelineResult, RunOptions  # noqa: E402
from .core.llm import (  # noqa: E402
    LLMProvider,
    LLMResponse,
    MockProvider,
    OpenAICompatibleProvider,
    AnthropicProvider,
    get_provider,
)

__all__ = [
    "InputField", "Step", "ToolSpec", "Source", "ComplianceRule", "Tool", "registry",
    "discover", "run_tool", "PipelineResult", "RunOptions", "LLMProvider", "LLMResponse",
    "MockProvider", "OpenAICompatibleProvider", "AnthropicProvider", "get_provider",
    "__version__",
]

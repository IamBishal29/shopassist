from app.tools.base import Tool, ToolContext, ToolRegistry, ToolResult
from app.tools.orders import GetOrderStatusTool


def default_registry() -> ToolRegistry:
    """The tools the support agent may use (hand-off joins in #12)."""
    return ToolRegistry([GetOrderStatusTool()])


__all__ = ["Tool", "ToolContext", "ToolRegistry", "ToolResult", "default_registry"]

from app.tools.base import Tool, ToolContext, ToolRegistry, ToolResult
from app.tools.handoff import CreateHandoffTool
from app.tools.orders import GetOrderStatusTool


def default_registry() -> ToolRegistry:
    """The tools the support agent may use."""
    return ToolRegistry([GetOrderStatusTool(), CreateHandoffTool()])


__all__ = ["Tool", "ToolContext", "ToolRegistry", "ToolResult", "default_registry"]

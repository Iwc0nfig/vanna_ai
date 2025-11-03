"""FastAPI app wiring for a Vanna Agent.

This module assembles:
- OpenAI LLM service
- SQL execution + schema tools
- Simple user resolver + in-memory question history
- Tool registry and Vanna agent
- FastAPI app for serving the agent

Environment / config notes:
- Reads OpenAI key from `OPENAI_API_KEY`.
- Reads schema DDL from `Config.schema_path` (tries utf-16 then utf-8).
"""

# Standard library
import logging
import os
from pathlib import Path

# Third-party
from fastapi import FastAPI
from vanna import Agent, AgentConfig
from vanna.core.registry import ToolRegistry
from vanna.core.user import RequestContext, User, UserResolver
from vanna.integrations.local.agent_memory import DemoAgentMemory
from vanna.integrations.openai import OpenAILlmService
from vanna.servers.fastapi import VannaFastAPIServer
from vanna.tools import VisualizeDataTool
from vanna.tools.agent_memory import (
    SaveQuestionToolArgsTool,
    SearchSavedCorrectToolUsesTool,
)
from dotenv import load_dotenv

# Local modules
from config import Config
from db import BuildEngine
from schema_tools import SchemaFromFileTool, SqlAlchemyRunSqlTool


load_dotenv()
logger = logging.getLogger(__name__)

DEFAULT_MEMORY_MAX_ITEMS = 1000


class SimpleUserResolver(UserResolver):
    """Static user resolver.

    If you later need per-request user identity, use RequestContext.
    """

    def __init__(self, cfg: Config) -> None:
        self._cfg = cfg

    async def resolve_user(self, request_context: RequestContext) -> User:  # noqa: ARG002
        return User(id=self._cfg.id, group_memberships=self._cfg.access_group)


def _read_schema_text(schema_path: Path) -> str:
    """Read schema text from file, preferring utf-16, with utf-8 fallback."""
    try:
        return schema_path.read_text(encoding="utf-16")
    except FileNotFoundError:
        logger.error("Schema file not found at %s", schema_path)
        return ""
    except UnicodeError:
        logger.warning("utf-16 decode failed for %s; trying utf-8", schema_path)
        try:
            return schema_path.read_text(encoding="utf-8")
        except Exception as exc:  # pragma: no cover
            logger.error("Failed to read schema file %s: %s", schema_path, exc)
            return ""


def build_agent(cfg: Config) -> Agent:
    """Construct and return a configured Vanna Agent."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        logger.warning("OPENAI_API_KEY is not set; LLM calls may fail.")

    llm = OpenAILlmService(model=cfg.model, api_key=api_key)

    # Database + tools
    engine = BuildEngine().engine
    db_tool = SqlAlchemyRunSqlTool(engine)

    agent_memory = DemoAgentMemory(max_items=DEFAULT_MEMORY_MAX_ITEMS)
    save_memory_tool = SaveQuestionToolArgsTool(agent_memory)
    search_memory_tool = SearchSavedCorrectToolUsesTool(agent_memory)

    schema_text = _read_schema_text(Path(cfg.schema_path))
    schema_tool = SchemaFromFileTool(ddl_text=schema_text)

    tools = ToolRegistry()
    tools.register_local_tool(schema_tool, access_groups=cfg.access_group)
    tools.register_local_tool(db_tool, access_groups=cfg.access_group)
    tools.register_local_tool(save_memory_tool, access_groups=cfg.access_group)
    tools.register_local_tool(search_memory_tool, access_groups=cfg.access_group)
    tools.register_local_tool(VisualizeDataTool(), access_groups=cfg.access_group)

    agent_config = AgentConfig(
        temperature=cfg.model_temperature,
        stream_responses=getattr(cfg, "model_streaming", False),
        max_tool_iterations=cfg.max_tool_iterations,
    )

    return Agent(
        llm_service=llm,
        tool_registry=tools,
        user_resolver=SimpleUserResolver(cfg),
        config=agent_config,
    )


def create_app(cfg: Config | None = None) -> FastAPI:
    """Create and return the FastAPI app wrapping the Vanna agent."""
    cfg = cfg or Config()
    agent = build_agent(cfg)
    server = VannaFastAPIServer(agent)
    return server.create_app()


# Export ASGI app for servers like uvicorn or gunicorn
app: FastAPI = create_app(Config())

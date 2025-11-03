
# Build in Libriries 
from sqlalchemy import text
import os 
import json
from pathlib import Path
from typing import Type
from pydantic import BaseModel , Field

# Vanna Imports
from vanna.core.tool import Tool , ToolContext , ToolResult

# My classes 
from config import Config


# Configuration
cfg = Config()





class SqlQueryArgs(BaseModel):
    sql: str = Field(
        description= f"A complete SELECT query to run on the {cfg.database} SQL Server database."
    )

class SqlAlchemyRunSqlTool(Tool[SqlQueryArgs]):
    def __init__(self, engine):
        self.engine = engine

    @property
    def name(self) -> str:
        # The LLM will see this name
        return "run_sql"

    @property
    def description(self) -> str:
        return (
            f"Execute a read-only SQL SELECT query against the {cfg.database} "
            "SQL Server database and return the results. "
            "Use this whenever you need actual numbers from the database."
        )

    @property
    def access_groups(self) -> list[str]:
        # Match whatever groups your user belongs to (see step 2)
        return cfg.access_group

    def get_args_schema(self) -> Type[SqlQueryArgs]:
        return SqlQueryArgs

    async def execute(self, context: ToolContext, args: SqlQueryArgs) -> ToolResult:
        query = args.sql.strip()

        # Safety: only allow SELECT
        if not query.lower().startswith("select"):
            return ToolResult(
                success=False,
                result_for_llm="run_sql only allows SELECT statements."
            )

        with self.engine.connect() as conn:
            result = conn.execute(text(query))
            rows = result.mappings().all()

        
        data = [dict(row) for row in rows]
        summary = f"Query returned {len(rows)} row(s){' (truncated to 200)'}."

        # Give the LLM enough to actually answer the question
        payload = {
            "summary": summary,
            "rows": data,
        }

        return ToolResult(
            success=True,
            # LLM sees this string and will compute the final answer for the user
            result_for_llm="SQL_RESULT_JSON::" + json.dumps(payload, default=str),
        )




class SchemaArgs(BaseModel):
    """No arguments needed – the LLM just calls this to read the schema."""
    pass



class SchemaFromFileTool(Tool[SchemaArgs]):
    def __init__(self, ddl_text: str):
        self._ddl_text = ddl_text

    @property
    def name(self) -> str:
        # This is the name the LLM will see
        return "get_schema_map"

    @property
    def description(self) -> str:
        # Be VERY explicit so the model knows to always use this
        return (
            "ALWAYS call this BEFORE generating SQL. "
            "Only write SQL using the views and columns defined in this DDL. "
            "Do NOT invent other table names."
        )


    @property
    def access_groups(self) -> list[str]:
        # Same groups you use for your SQL tool
        return cfg.access_group

    def get_args_schema(self) -> Type[SchemaArgs]:
        return SchemaArgs

    async def execute(self, context: ToolContext, args: SchemaArgs) -> ToolResult:
        # We just return the raw DDL; the LLM will read it as documentation
        return ToolResult(
            success=True,
            result_for_llm=self._ddl_text,
        )

import asyncio
import json

from fastmcp import Client
from medha_mcp.server import mcp


async def main():
    async with Client(mcp) as client:

        result = await client.call_tool(
            "generate_practice_questions",
            {
                "subtopic": "Python Functions",
                "difficulty": "medium",
                "count": 3
            }
        )

        if result.is_error:
            print("MCP tool failed:", result.content)
            return

        if result.structured_content:
            print(json.dumps(result.structured_content, indent=4))
        else:
            print(result.content)


asyncio.run(main())
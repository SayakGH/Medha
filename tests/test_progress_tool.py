import asyncio
import json
from fastmcp import Client


async def main():
    async with Client("http://127.0.0.1:8001/mcp") as client:
        result = await client.call_tool(
            "get_learner_progress",
            {
                "course_id": 1,
                "learner_id": 1
            }
        )

        print(json.dumps(result.structured_content, indent=4))


asyncio.run(main())
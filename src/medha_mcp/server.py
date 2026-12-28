from fastmcp import FastMCP

from medha_mcp.rag_tools.course_tools import get_course_subtopics
from medha_mcp.rag_tools.progress_tools import get_learner_progress
from medha_mcp.rag_tools.rag_tools import search_course_materials
from medha_mcp.rag_tools.practice_tools import generate_practice_questions
from medha_mcp.rag_tools.recommendation_tools import recommend_next_topic

mcp = FastMCP("MEDHA Learning Assistant")

mcp.tool(get_course_subtopics)
mcp.tool(get_learner_progress)
mcp.tool(search_course_materials)
mcp.tool(generate_practice_questions)
mcp.tool(recommend_next_topic)

if __name__ == "__main__":
    mcp.run(
        transport="http",
        host="127.0.0.1",
        port=8001
    )
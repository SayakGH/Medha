from langgraph.graph import START, END, StateGraph
from medha.workflow.practice_workflow.state import PracticeState
from medha.workflow.practice_workflow.nodes import generate_node

def build_graph():
    graph = StateGraph(PracticeState)
    graph.add_node("generate_question", generate_node)
    graph.add_edge(START, "generate_question")
    graph.add_edge("generate_question", END)
    return graph.compile()

practice_graph = build_graph()

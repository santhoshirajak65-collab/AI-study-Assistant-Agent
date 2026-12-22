"""
LangGraph workflow.

Flow:
    START -> router -> (conditional routing) -> one of the six agent nodes -> END
    If the task is unknown or the input is invalid: router -> error_handler -> END

All agents share one state dictionary (AgentState) and use the shared LLM.
Use run_task("study_planner", {...}) from the app to run a task.
"""
from typing import Any, Dict, TypedDict

from langgraph.graph import END, START, StateGraph

from agents import AGENTS
from agents.common import failure


class AgentState(TypedDict, total=False):
    task: str                 # which agent to run
    inputs: Dict[str, Any]    # data for the agent
    result: Dict[str, Any]    # the agent's answer
    error: str                # set by the router when something is wrong


# ------------------------------------------------------------------ nodes
def router_node(state: AgentState) -> dict:
    """Validate the request before sending it to an agent."""
    task = state.get("task")
    if task not in AGENTS:
        return {"error": f"Unknown task '{task}'. Valid tasks: {', '.join(AGENTS)}."}
    if not isinstance(state.get("inputs"), dict):
        return {"error": "The request data is invalid (expected a dictionary)."}
    return {"error": ""}


def _run_agent(name: str, state: AgentState) -> dict:
    try:
        result = AGENTS[name](state["inputs"])
    except Exception as exc:  # last safety net so the app never crashes
        result = failure(f"Unexpected error in the {name} agent: {exc}")
    return {"result": result}


def study_planner_node(state: AgentState) -> dict:
    return _run_agent("study_planner", state)


def notes_generator_node(state: AgentState) -> dict:
    return _run_agent("notes_generator", state)


def doubt_solver_node(state: AgentState) -> dict:
    return _run_agent("doubt_solver", state)


def quiz_generator_node(state: AgentState) -> dict:
    return _run_agent("quiz_generator", state)


def exam_preparation_node(state: AgentState) -> dict:
    return _run_agent("exam_preparation", state)


def progress_tracker_node(state: AgentState) -> dict:
    return _run_agent("progress_tracker", state)


def error_node(state: AgentState) -> dict:
    return {"result": failure(state.get("error") or "Something went wrong.")}


# ---------------------------------------------------------------- routing
def route_task(state: AgentState) -> str:
    """Conditional edge: pick the node to run next."""
    if state.get("error"):
        return "error_handler"
    return state["task"]


# ------------------------------------------------------------------ graph
def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("router", router_node)
    graph.add_node("study_planner", study_planner_node)
    graph.add_node("notes_generator", notes_generator_node)
    graph.add_node("doubt_solver", doubt_solver_node)
    graph.add_node("quiz_generator", quiz_generator_node)
    graph.add_node("exam_preparation", exam_preparation_node)
    graph.add_node("progress_tracker", progress_tracker_node)
    graph.add_node("error_handler", error_node)

    graph.add_edge(START, "router")
    graph.add_conditional_edges(
        "router",
        route_task,
        {name: name for name in AGENTS} | {"error_handler": "error_handler"},
    )
    for name in list(AGENTS) + ["error_handler"]:
        graph.add_edge(name, END)
    return graph.compile()


_compiled_graph = None


def get_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_graph()
    return _compiled_graph


def run_task(task: str, inputs: dict) -> dict:
    """Run one task through the LangGraph workflow and return the agent's result."""
    try:
        final_state = get_graph().invoke({"task": task, "inputs": inputs, "error": ""})
        return final_state.get("result") or failure("The workflow returned no result.")
    except Exception as exc:
        return failure(f"Workflow error: {exc}")

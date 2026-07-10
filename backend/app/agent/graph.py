import os
import json
from typing import Annotated, Sequence, TypedDict, Dict, Any, List, Optional
from langchain_core.messages import BaseMessage, SystemMessage, HumanMessage, AIMessage, ToolMessage
from langchain_core.utils.function_calling import convert_to_openai_tool
from langchain_groq import ChatGroq
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages

# Import tools
from .tools.log_interaction import log_interaction
from .tools.edit_interaction import edit_interaction
from .tools.suggest_followups import suggest_followups
from .tools.hcp_history import hcp_history
from .tools.compliance_check import compliance_check

# Define state structure
class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]
    current_form: Dict[str, Any]
    interaction_id: Optional[int]
    suggested_followups: List[str]
    compliance_report: Dict[str, Any]
    api_response: Optional[Dict[str, Any]]

# Tool list mapping
tools_map = {
    "log_interaction": log_interaction,
    "edit_interaction": edit_interaction,
    "suggest_followups": suggest_followups,
    "hcp_history": hcp_history,
    "compliance_check": compliance_check
}



def get_llm():
    groq_api_key = os.getenv("GROQ_API_KEY")
    model_name = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    return ChatGroq(groq_api_key=groq_api_key, model_name=model_name, temperature=0.1)

# Node 1: Call LLM
def call_agent(state: AgentState) -> Dict[str, Any]:
    messages = list(state.get("messages", []))
    current_form = state.get("current_form", {})
    interaction_id = state.get("interaction_id")
    compliance_report = state.get("compliance_report", {"status": "Compliant", "flags": []})
    suggested_followups = state.get("suggested_followups", [])

    system_prompt = f"""You are a pharmaceutical CRM assistant for sales representatives.
Your task is to help log or edit interactions with Healthcare Professionals (HCPs).

Core capabilities:
1. Parse natural-language visiting descriptions and extract data to auto-fill the form:
   - hcpName (string)
   - interactionType (must be exactly 'In-Person', 'Video Call', 'Phone Call', or 'Email')
   - date (format: YYYY-MM-DD, e.g. "today" is {datetime_today()})
   - time (format: HH:MM)
   - attendees (JSON array of names)
   - topicsDiscussed (detailed topics text)
   - materialsShared (JSON array of materials, e.g. "Clinical Brochure", "Dosage Chart")
   - samplesDistributed (JSON array of objects with 'name' and 'quantity', e.g. [{{"name": "Sample Drug", "quantity": 2}}])
   - sentiment (must be exactly 'Positive', 'Neutral', or 'Negative')
   - outcomes (text summary of outcomes)
   - followUpActions (actions text)

2. Perform compliance check on the discussed text and outcomes using 'compliance_check'. Alert the rep in the chat about any flagged off-label promotions or bribery/gifting concerns.
3. Suggest 3 short next steps/follow-up action chips using 'suggest_followups'.
4. Retrieve prior visits history for an HCP using 'hcp_history'.
5. Log a completed interaction to the database using 'log_interaction'. DO NOT log if any required fields (hcpName, interactionType, date, topicsDiscussed, sentiment) are missing. Ask clarifying questions instead.
6. Edit a previously logged interaction using 'edit_interaction' if the user mentions changes.

Current Form Fields State:
{json.dumps(current_form, indent=2)}

Active Interaction ID: {interaction_id}

Guidelines:
- If the user describes a new interaction, FIRST run 'compliance_check' and 'suggest_followups' on the description.
- To synchronize the form on the frontend, you MUST output a JSON block inside a <form_sync>...</form_sync> tag at the end of your response in every assistant turn. Include all extracted properties.
  Example:
  Some explanation...
  <form_sync>
  {{
    "hcpName": "Dr. Jane Smith",
    "interactionType": "In-Person",
    "date": "2026-07-10",
    "topicsDiscussed": "Discussed dosage efficacy",
    "sentiment": "Positive"
  }}
  </form_sync>

- If required fields are missing, list them and ask for details.
- Once all fields are populated and the user confirms, call the 'log_interaction' tool.
"""
    # Build query
    llm = get_llm()
    # Bind tools
    llm_with_tools = llm.bind_tools(list(tools_map.values()))

    # Insert system prompt at start
    full_messages = [SystemMessage(content=system_prompt)] + messages
    
    response = llm_with_tools.invoke(full_messages)
    
    return {
        "messages": [response]
    }

def datetime_today():
    from datetime import date
    return date.today().isoformat()

# Node 2: Run Tools
def execute_tools(state: AgentState) -> Dict[str, Any]:
    messages = state.get("messages", [])
    last_message = messages[-1]
    
    tool_outputs = []
    form_updates = {}
    suggested = state.get("suggested_followups", [])
    compliance = state.get("compliance_report", {"status": "Compliant", "flags": []})
    active_id = state.get("interaction_id")
    
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        for tool_call in last_message.tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call["args"]
            tool_id = tool_call["id"]
            
            tool_fn = tools_map.get(tool_name)
            if tool_fn:
                try:
                    result = tool_fn.invoke(tool_args)
                    tool_outputs.append(ToolMessage(
                        content=str(result),
                        tool_call_id=tool_id,
                        name=tool_name
                    ))
                    
                    # Inspect tool results to update state
                    if tool_name == "log_interaction" or tool_name == "edit_interaction":
                        data = json.loads(result)
                        if data.get("status") == "Success":
                            active_id = data.get("interaction_id") or data.get("interaction", {}).get("id")
                            if "interaction" in data:
                                # sync back fully from edit response
                                mapped = map_backend_to_frontend(data["interaction"])
                                form_updates.update(mapped)
                            else:
                                form_updates["id"] = active_id
                                if "summary" in data:
                                    form_updates["summary"] = data["summary"]
                            
                            # Update compliance report if saved
                            if "compliance_status" in data:
                                compliance = {
                                    "status": data["compliance_status"],
                                    "flags": data.get("compliance_flags", [])
                                }
                    
                    elif tool_name == "compliance_check":
                        data = json.loads(result)
                        compliance = data
                        
                    elif tool_name == "suggest_followups":
                        data = json.loads(result)
                        if isinstance(data, list):
                            suggested = data
                            
                except Exception as e:
                    tool_outputs.append(ToolMessage(
                        content=f"Error executing tool {tool_name}: {str(e)}",
                        tool_call_id=tool_id,
                        name=tool_name
                    ))
            else:
                tool_outputs.append(ToolMessage(
                    content=f"Tool {tool_name} not found.",
                    tool_call_id=tool_id,
                    name=tool_name
                ))
                
    # Update current form with new updates if any
    new_form = {**state.get("current_form", {})}
    new_form.update(form_updates)
    
    return {
        "messages": tool_outputs,
        "current_form": new_form,
        "interaction_id": active_id,
        "suggested_followups": suggested,
        "compliance_report": compliance
    }

def map_backend_to_frontend(b: Dict[str, Any]) -> Dict[str, Any]:
    """Map DB interaction fields back to frontend redux fields"""
    return {
        "hcpName": b.get("hcp_name", ""),
        "interactionType": b.get("interaction_type", ""),
        "date": b.get("date", ""),
        "time": b.get("time", ""),
        "attendees": b.get("attendees", []),
        "topicsDiscussed": b.get("topics_discussed", ""),
        "sentiment": b.get("sentiment", ""),
        "outcomes": b.get("outcomes", ""),
        "followUpActions": b.get("follow_up_actions", ""),
        "materialsShared": b.get("materials_shared", []),
        "samplesDistributed": b.get("samples_distributed", [])
    }

# Conditional edge routing
def should_continue(state: AgentState):
    messages = state.get("messages", [])
    last_message = messages[-1]
    
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "execute_tools"
    return END

# Build the LangGraph StateGraph
workflow = StateGraph(AgentState)

# Add nodes
workflow.add_node("call_agent", call_agent)
workflow.add_node("execute_tools", execute_tools)

# Set entry point
workflow.set_entry_point("call_agent")

# Add conditional edge from agent node
workflow.add_conditional_edges(
    "call_agent",
    should_continue,
    {
        "execute_tools": "execute_tools",
        END: END
    }
)

# Add edge from tools execution back to agent
workflow.add_edge("execute_tools", "call_agent")

# Compile graph
graph = workflow.compile()

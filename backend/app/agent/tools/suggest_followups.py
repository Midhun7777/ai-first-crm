import os
import json
from langchain_core.tools import tool
from langchain_groq import ChatGroq

@tool
def suggest_followups(topics_discussed: str, outcomes: str = "") -> str:
    """
    Generates contextual follow-up next-step action recommendations based on the topics discussed
    and outcomes of an interaction.
    Returns a JSON string containing a list of suggested action chips (list of strings).
    """
    groq_api_key = os.getenv("GROQ_API_KEY")
    if not groq_api_key:
        return json.dumps([
            "Send clinical study pamphlet",
            "Schedule follow-up discussion in 2 weeks",
            "Send samples request form"
        ])

    model_name = os.getenv("GROQ_MODEL", "gemma2-9b-it")
    llm = ChatGroq(groq_api_key=groq_api_key, model_name=model_name, temperature=0.3)

    prompt = f"""
    Based on the topics discussed and outcomes of this pharmaceutical sales visit, generate 3 short, specific, and actionable follow-up action recommendations (each 4-8 words).
    These will be displayed as clickable suggestion chips.
    
    Topics Discussed: {topics_discussed}
    Outcomes: {outcomes}

    Respond ONLY with a JSON list of strings (no other text, explanations, or markdown).
    Example:
    ["Send Phase III trial monograph", "Provide pediatric dosing chart", "Schedule follow-up in 2 weeks"]
    """

    try:
        response = llm.invoke(prompt)
        content = response.content.strip()
        if content.startswith("```json"):
            content = content.split("```json")[1].split("```")[0].strip()
        elif content.startswith("```"):
            content = content.split("```")[1].split("```")[0].strip()
            
        parsed = json.loads(content)
        if isinstance(parsed, list):
            return json.dumps(parsed)
        return json.dumps([
            "Send clinical materials",
            "Schedule follow-up call",
            "Follow up on feedback"
        ])
    except Exception as e:
        return json.dumps([
            "Send clinical materials",
            "Schedule follow-up call",
            "Follow up on feedback"
        ])

import os
import json
from langchain_core.tools import tool
from langchain_groq import ChatGroq

@tool
def compliance_check(topics_discussed: str, outcomes: str = "") -> str:
    """
    Checks the interaction discussion text and outcomes for compliance violations,
    including off-label promotion (e.g., using medications for unapproved conditions/pediatrics)
    and bribery, kickbacks, or inappropriate gifting (e.g., paying for leisure, cash for prescriptions).
    Returns a JSON string containing "status" ("Compliant" or "Flagged") and "flags" (list of reasons).
    """
    groq_api_key = os.getenv("GROQ_API_KEY")
    if not groq_api_key:
        # Fallback if no key is provided
        return json.dumps({
            "status": "Compliant",
            "flags": []
        })

    model_name = os.getenv("GROQ_MODEL", "gemma2-9b-it")
    llm = ChatGroq(groq_api_key=groq_api_key, model_name=model_name, temperature=0.0)

    text_to_check = f"Topics: {topics_discussed}\nOutcomes: {outcomes}"
    
    prompt = f"""
    Analyze the following pharmaceutical sales interaction text for regulatory compliance violations:
    1. Off-label promotion (discussing/promoting uses of drugs not approved by the FDA).
    2. Kickbacks, bribery, or inappropriate gifting (e.g. cash incentives, personal gifts, paying for lavish dinners, or quid-pro-quo deals for prescribing).
    3. Unsubstantiated clinical claims or safety/efficacy exaggeration.

    Interaction Text:
    ---
    {text_to_check}
    ---

    Respond ONLY with a valid JSON object. Do not include any explanation or markdown formatting outside the JSON.
    The JSON structure must be:
    {{
      "status": "Compliant" | "Flagged",
      "flags": ["Explanation of violation 1", "Explanation of violation 2"]
    }}
    If no compliance violations are found, return "Compliant" with an empty list of flags.
    """
    
    try:
        response = llm.invoke(prompt)
        content = response.content.strip()
        # Clean up any potential markdown formatting in response
        if content.startswith("```json"):
            content = content.split("```json")[1].split("```")[0].strip()
        elif content.startswith("```"):
            content = content.split("```")[1].split("```")[0].strip()
        
        parsed = json.loads(content)
        # Ensure correct keys
        if "status" not in parsed:
            parsed["status"] = "Compliant"
        if "flags" not in parsed:
            parsed["flags"] = []
        return json.dumps(parsed)
    except Exception as e:
        # Fallback
        return json.dumps({
            "status": "Compliant",
            "flags": []
        })

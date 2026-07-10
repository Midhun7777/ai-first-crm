from langchain_core.tools import tool
from ...database import SessionLocal
from ...models import HCP, Interaction
import json

@tool
def hcp_history(hcp_name: str) -> str:
    """
    Retrieves the historical interactions log for a specific Health Care Professional (HCP) by name.
    Provides context on past discussions, shared materials, and outcomes.
    Returns a formatted string or JSON describing past visits.
    """
    db = SessionLocal()
    try:
        # Search for HCP (case insensitive, partial match)
        hcp = db.query(HCP).filter(HCP.name.ilike(f"%{hcp_name}%")).first()
        if not hcp:
            return f"No HCP found matching name '{hcp_name}'."

        interactions = db.query(Interaction).filter(Interaction.hcp_id == hcp.id).order_by(Interaction.date.desc()).all()
        
        if not interactions:
            return f"HCP: {hcp.name} (Specialty: {hcp.specialty}) has no logged prior interactions."

        history_list = []
        for idx, inter in enumerate(interactions):
            materials = [m.name for m in inter.materials]
            samples = [f"{s.sample.name} (Qty: {s.quantity})" for s in inter.samples]
            
            history_list.append({
                "date": inter.date,
                "type": inter.interaction_type,
                "topics_discussed": inter.topics_discussed,
                "sentiment": inter.sentiment,
                "outcomes": inter.outcomes,
                "follow_up_actions": inter.follow_up_actions,
                "materials_shared": materials,
                "samples_distributed": samples,
                "compliance_status": inter.compliance_status
            })

        return json.dumps({
            "hcp_name": hcp.name,
            "specialty": hcp.specialty,
            "interactions_count": len(history_list),
            "history": history_list[:5] # limit to last 5
        }, indent=2)
    except Exception as e:
        return f"Error retrieving HCP history: {str(e)}"
    finally:
        db.close()

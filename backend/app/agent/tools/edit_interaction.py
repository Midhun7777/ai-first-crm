import os
import json
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from ...database import SessionLocal
from ...models import HCP, Interaction, Material, Sample, InteractionSample
from .compliance_check import compliance_check

@tool
def edit_interaction(
    interaction_id: int,
    hcp_name: str = "",
    interaction_type: str = "",
    date: str = "",
    topics_discussed: str = "",
    sentiment: str = "",
    time: str = "",
    attendees: str = "", # JSON string of list if provided
    materials_shared: str = "", # JSON string of list of names if provided
    samples_distributed: str = "", # JSON string of list of {"name": name, "quantity": qty} if provided
    outcomes: str = "",
    follow_up_actions: str = ""
) -> str:
    """
    Retrieves a logged interaction by ID and applies partial updates.
    Re-runs compliance checks and regenerates the summary if key textual fields change.
    Returns a JSON string indicating success or error and lists the updated properties.
    """
    db = SessionLocal()
    try:
        # 1. Retrieve the interaction
        interaction = db.query(Interaction).filter(Interaction.id == int(interaction_id)).first()
        if not interaction:
            return json.dumps({
                "status": "Error",
                "message": f"Interaction with ID {interaction_id} not found."
            })

        updates_applied = []

        # 2. Update basic fields if provided
        if hcp_name:
            hcp = db.query(HCP).filter(HCP.name.ilike(f"%{hcp_name}%")).first()
            if not hcp:
                hcp = HCP(name=hcp_name, specialty="General Practitioner")
                db.add(hcp)
                db.commit()
                db.refresh(hcp)
            interaction.hcp_id = hcp.id
            updates_applied.append("hcp_name")

        if interaction_type:
            interaction.interaction_type = interaction_type
            updates_applied.append("interaction_type")

        if date:
            interaction.date = date
            updates_applied.append("date")

        if time:
            interaction.time = time
            updates_applied.append("time")

        if sentiment:
            interaction.sentiment = sentiment
            updates_applied.append("sentiment")

        # Flag to track if text changed, so we re-run compliance and summary
        text_changed = False

        if topics_discussed:
            interaction.topics_discussed = topics_discussed
            text_changed = True
            updates_applied.append("topics_discussed")

        if outcomes:
            interaction.outcomes = outcomes
            text_changed = True
            updates_applied.append("outcomes")

        if follow_up_actions:
            interaction.follow_up_actions = follow_up_actions
            updates_applied.append("follow_up_actions")

        # Update JSON structures if provided (not empty string)
        if attendees:
            try:
                att_list = json.loads(attendees)
                if isinstance(att_list, list):
                    interaction.attendees = json.dumps(att_list)
                    updates_applied.append("attendees")
            except:
                pass

        if materials_shared:
            try:
                mat_list = json.loads(materials_shared)
                if isinstance(mat_list, list):
                    # Clear old materials
                    interaction.materials = []
                    for mat_name in mat_list:
                        mat = db.query(Material).filter(Material.name.ilike(f"%{mat_name}%")).first()
                        if not mat:
                            mat = Material(name=mat_name)
                            db.add(mat)
                            db.commit()
                            db.refresh(mat)
                        interaction.materials.append(mat)
                    updates_applied.append("materials_shared")
            except:
                pass

        if samples_distributed:
            try:
                samp_list = json.loads(samples_distributed)
                if isinstance(samp_list, list):
                    # Delete existing samples
                    db.query(InteractionSample).filter(InteractionSample.interaction_id == interaction.id).delete()
                    
                    for s_info in samp_list:
                        s_name = s_info.get("name")
                        s_qty = s_info.get("quantity", 1)
                        sample = db.query(Sample).filter(Sample.name.ilike(f"%{s_name}%")).first()
                        if not sample:
                            sample = Sample(name=s_name)
                            db.add(sample)
                            db.commit()
                            db.refresh(sample)
                        
                        inter_sample = InteractionSample(
                            interaction_id=interaction.id,
                            sample_id=sample.id,
                            quantity=int(s_qty)
                        )
                        db.add(inter_sample)
                    updates_applied.append("samples_distributed")
            except:
                pass

        # 3. Re-run compliance & summary if text changed
        if text_changed:
            # Compliance Check
            comp_res_str = compliance_check.invoke({
                "topics_discussed": interaction.topics_discussed,
                "outcomes": interaction.outcomes
            })
            comp_res = json.loads(comp_res_str)
            interaction.compliance_status = comp_res.get("status", "Compliant")
            interaction.compliance_flags = json.dumps(comp_res.get("flags", []))
            updates_applied.append("compliance_status")

            # Generate summary
            groq_api_key = os.getenv("GROQ_API_KEY")
            if groq_api_key:
                try:
                    model_name = os.getenv("GROQ_MODEL", "gemma2-9b-it")
                    llm = ChatGroq(groq_api_key=groq_api_key, model_name=model_name, temperature=0.3)
                    sum_prompt = f"""
                    Summarize this pharmaceutical interaction with doctor {hcp_name or interaction.hcp.name} in 1 or 2 sentences:
                    Topics: {interaction.topics_discussed}
                    Outcomes: {interaction.outcomes}
                    """
                    response = llm.invoke(sum_prompt)
                    interaction.summary = response.content.strip()
                    updates_applied.append("summary")
                except Exception as e:
                    pass

        # Commit updates
        db.commit()

        # Load fresh attributes
        hcp_resolved_name = interaction.hcp.name if interaction.hcp else ""
        materials_resolved = [m.name for m in interaction.materials]
        samples_resolved = [{"name": s.sample.name, "quantity": s.quantity} for s in interaction.samples]
        
        return json.dumps({
            "status": "Success",
            "message": f"Interaction {interaction_id} updated successfully.",
            "updated_fields": updates_applied,
            "interaction": {
                "id": interaction.id,
                "hcp_name": hcp_resolved_name,
                "interaction_type": interaction.interaction_type,
                "date": interaction.date,
                "time": interaction.time,
                "attendees": json.loads(interaction.attendees or "[]"),
                "topics_discussed": interaction.topics_discussed,
                "sentiment": interaction.sentiment,
                "outcomes": interaction.outcomes,
                "follow_up_actions": interaction.follow_up_actions,
                "compliance_status": interaction.compliance_status,
                "compliance_flags": json.loads(interaction.compliance_flags or "[]"),
                "summary": interaction.summary,
                "materials_shared": materials_resolved,
                "samples_distributed": samples_resolved
            }
        })

    except Exception as e:
        db.rollback()
        return json.dumps({
            "status": "Error",
            "message": f"Database update error: {str(e)}"
        })
    finally:
        db.close()

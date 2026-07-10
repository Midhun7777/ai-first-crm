import os
import json
from datetime import datetime
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from ...database import SessionLocal
from ...models import HCP, Interaction, Material, Sample, InteractionSample, FollowUp
from .compliance_check import compliance_check

@tool
def log_interaction(
    hcp_name: str,
    interaction_type: str,
    date: str,
    topics_discussed: str,
    sentiment: str,
    time: str = "",
    attendees: str = "[]", # JSON string of list
    materials_shared: str = "[]", # JSON string of list of names
    samples_distributed: str = "[]", # JSON string of list of {"name": name, "quantity": qty}
    outcomes: str = "",
    follow_up_actions: str = ""
) -> str:
    """
    Validates, summarizes, and logs a new HCP interaction to the database.
    Requires: hcp_name, interaction_type, date, topics_discussed, and sentiment.
    Parses optional inputs, executes compliance checks, auto-generates a summary,
    and creates DB records.
    Returns a JSON string containing the status ("Success" or "Error"), the interaction ID,
    the generated summary, and any validation or compliance flags.
    """
    # 1. Validation of required fields
    missing_fields = []
    if not hcp_name:
        missing_fields.append("HCP Name")
    if not interaction_type:
        missing_fields.append("Interaction Type")
    if not date:
        missing_fields.append("Date")
    if not topics_discussed:
        missing_fields.append("Topics Discussed")
    if not sentiment:
        missing_fields.append("Sentiment")

    if missing_fields:
        return json.dumps({
            "status": "Error",
            "message": f"Missing required fields: {', '.join(missing_fields)}",
            "missing_fields": missing_fields
        })

    # Validate lists
    try:
        attendees_list = json.loads(attendees)
        if not isinstance(attendees_list, list):
            attendees_list = []
    except:
        attendees_list = []

    try:
        materials_list = json.loads(materials_shared)
        if not isinstance(materials_list, list):
            materials_list = []
    except:
        materials_list = []

    try:
        samples_list = json.loads(samples_distributed)
        if not isinstance(samples_list, list):
            samples_list = []
    except:
        samples_list = []

    db = SessionLocal()
    try:
        # 2. Resolve or create HCP
        hcp = db.query(HCP).filter(HCP.name.ilike(f"%{hcp_name}%")).first()
        if not hcp:
            hcp = HCP(name=hcp_name, specialty="General Practitioner")
            db.add(hcp)
            db.commit()
            db.refresh(hcp)

        # 3. Compliance check
        comp_res_str = compliance_check.invoke({
            "topics_discussed": topics_discussed,
            "outcomes": outcomes
        })
        comp_res = json.loads(comp_res_str)
        compliance_status = comp_res.get("status", "Compliant")
        compliance_flags = json.dumps(comp_res.get("flags", []))

        # 4. Generate summary using LLM
        summary_text = "No summary generated."
        groq_api_key = os.getenv("GROQ_API_KEY")
        if groq_api_key:
            try:
                model_name = os.getenv("GROQ_MODEL", "gemma2-9b-it")
                llm = ChatGroq(groq_api_key=groq_api_key, model_name=model_name, temperature=0.3)
                sum_prompt = f"""
                Summarize this pharmaceutical interaction with doctor {hcp_name} in 1 or 2 sentences:
                Topics: {topics_discussed}
                Outcomes: {outcomes}
                """
                response = llm.invoke(sum_prompt)
                summary_text = response.content.strip()
            except Exception as e:
                summary_text = f"Interaction with {hcp_name} on {topics_discussed[:30]}..."
        else:
            summary_text = f"Interaction with {hcp_name} on {topics_discussed[:30]}..."

        # 5. Create Interaction
        interaction = Interaction(
            hcp_id=hcp.id,
            interaction_type=interaction_type,
            date=date,
            time=time,
            attendees=json.dumps(attendees_list),
            topics_discussed=topics_discussed,
            sentiment=sentiment,
            outcomes=outcomes,
            follow_up_actions=follow_up_actions,
            compliance_status=compliance_status,
            compliance_flags=compliance_flags,
            summary=summary_text
        )
        db.add(interaction)
        db.commit()
        db.refresh(interaction)

        # 6. Bind materials
        for mat_name in materials_list:
            mat = db.query(Material).filter(Material.name.ilike(f"%{mat_name}%")).first()
            if not mat:
                # auto-create if missing
                mat = Material(name=mat_name)
                db.add(mat)
                db.commit()
                db.refresh(mat)
            interaction.materials.append(mat)

        # 7. Bind samples
        for s_info in samples_list:
            s_name = s_info.get("name")
            s_qty = s_info.get("quantity", 1)
            sample = db.query(Sample).filter(Sample.name.ilike(f"%{s_name}%")).first()
            if not sample:
                # auto-create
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

        # 8. Create Follow Up if follow up action is present
        if follow_up_actions:
            follow_up = FollowUp(
                interaction_id=interaction.id,
                description=follow_up_actions,
                status="Pending"
            )
            db.add(follow_up)

        db.commit()

        return json.dumps({
            "status": "Success",
            "message": "Interaction logged successfully.",
            "interaction_id": interaction.id,
            "summary": summary_text,
            "compliance_status": compliance_status,
            "compliance_flags": comp_res.get("flags", [])
        })

    except Exception as e:
        db.rollback()
        return json.dumps({
            "status": "Error",
            "message": f"Database logging error: {str(e)}"
        })
    finally:
        db.close()

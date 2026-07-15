from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session
from typing import List, Dict, Any, Optional
import json
import re
import os
import tempfile

from .database import get_db
from . import models, schemas
from .agent.graph import graph
from .agent.tools.compliance_check import compliance_check
from .agent.tools.suggest_followups import suggest_followups
from langchain_core.messages import HumanMessage, AIMessage
from groq import Groq

router = APIRouter()

def resolve_hcp(db: Session, hcp_name: str) -> models.HCP:
    """Resolve an HCP by name or create a new default record."""
    hcp = db.query(models.HCP).filter(models.HCP.name.ilike(f"%{hcp_name}%")).first()
    if not hcp:
        hcp = models.HCP(name=hcp_name, specialty="General Practitioner")
        db.add(hcp)
        db.commit()
        db.refresh(hcp)
    return hcp

def map_db_interaction_to_schema(inter: models.Interaction) -> schemas.InteractionResponse:
    # Resolve materials
    materials = [m.name for m in inter.materials]
    
    # Resolve samples
    samples = []
    for isamp in inter.samples:
        samples.append(schemas.SampleDistribution(
            name=isamp.sample.name,
            quantity=isamp.quantity
        ))
        
    # Resolve attendees
    try:
        attendees = json.loads(inter.attendees) if inter.attendees else []
    except:
        attendees = []

    # Resolve compliance flags
    try:
        flags = json.loads(inter.compliance_flags) if inter.compliance_flags else []
    except:
        flags = []

    # Resolve follow_ups
    follow_ups = []
    for f in inter.follow_ups:
        follow_ups.append(schemas.FollowUpResponse(
            id=f.id,
            interaction_id=f.interaction_id,
            description=f.description,
            due_date=f.due_date,
            status=f.status
        ))

    return schemas.InteractionResponse(
        id=inter.id,
        hcp_id=inter.hcp_id,
        hcp_name=inter.hcp.name if inter.hcp else "",
        interaction_type=inter.interaction_type,
        date=inter.date,
        time=inter.time,
        attendees=attendees,
        topics_discussed=inter.topics_discussed,
        sentiment=inter.sentiment,
        outcomes=inter.outcomes,
        follow_up_actions=inter.follow_up_actions,
        compliance_status=inter.compliance_status,
        compliance_flags=flags,
        summary=inter.summary,
        materials_shared=materials,
        samples_distributed=samples,
        follow_ups=follow_ups
    )


@router.post("/interactions", response_model=schemas.InteractionResponse)
def create_interaction(payload: schemas.InteractionCreate, db: Session = Depends(get_db)):
    # 1. Resolve HCP
    hcp = resolve_hcp(db, payload.hcp_name)
    
    # 2. Check compliance
    comp_str = compliance_check.invoke({
        "topics_discussed": payload.topics_discussed,
        "outcomes": payload.outcomes or ""
    })
    comp_res = json.loads(comp_str)
    
    # 3. Create mock summary (or generate via simple fallback)
    summary_text = f"Logged visit with Dr. {hcp.name} discussing: {payload.topics_discussed[:60]}."

    # Create model
    inter = models.Interaction(
        hcp_id=hcp.id,
        interaction_type=payload.interaction_type,
        date=payload.date,
        time=payload.time,
        attendees=json.dumps(payload.attendees),
        topics_discussed=payload.topics_discussed,
        sentiment=payload.sentiment,
        outcomes=payload.outcomes,
        follow_up_actions=payload.follow_up_actions,
        compliance_status=comp_res.get("status", "Compliant"),
        compliance_flags=json.dumps(comp_res.get("flags", [])),
        summary=summary_text
    )
    db.add(inter)
    db.commit()
    db.refresh(inter)

    # 4. Materials
    for m_name in payload.materials_shared:
        mat = db.query(models.Material).filter(models.Material.name.ilike(f"%{m_name}%")).first()
        if not mat:
            mat = models.Material(name=m_name)
            db.add(mat)
            db.commit()
            db.refresh(mat)
        inter.materials.append(mat)

    # 5. Samples
    for s_dist in payload.samples_distributed:
        samp = db.query(models.Sample).filter(models.Sample.name.ilike(f"%{s_dist.name}%")).first()
        if not samp:
            samp = models.Sample(name=s_dist.name)
            db.add(samp)
            db.commit()
            db.refresh(samp)
        inter_samp = models.InteractionSample(
            interaction_id=inter.id,
            sample_id=samp.id,
            quantity=s_dist.quantity
        )
        db.add(inter_samp)

    # 6. Follow-up action
    if payload.follow_up_actions:
        f_up = models.FollowUp(
            interaction_id=inter.id,
            description=payload.follow_up_actions,
            status="Pending"
        )
        db.add(f_up)

    db.commit()
    db.refresh(inter)
    
    return map_db_interaction_to_schema(inter)


@router.patch("/interactions/{id}", response_model=schemas.InteractionResponse)
def update_interaction(id: int, payload: schemas.InteractionUpdate, db: Session = Depends(get_db)):
    inter = db.query(models.Interaction).filter(models.Interaction.id == id).first()
    if not inter:
        raise HTTPException(status_code=404, detail="Interaction not found.")

    text_changed = False

    if payload.hcp_name is not None:
        hcp = resolve_hcp(db, payload.hcp_name)
        inter.hcp_id = hcp.id
    if payload.interaction_type is not None:
        inter.interaction_type = payload.interaction_type
    if payload.date is not None:
        inter.date = payload.date
    if payload.time is not None:
        inter.time = payload.time
    if payload.attendees is not None:
        inter.attendees = json.dumps(payload.attendees)
    if payload.topics_discussed is not None:
        inter.topics_discussed = payload.topics_discussed
        text_changed = True
    if payload.sentiment is not None:
        inter.sentiment = payload.sentiment
    if payload.outcomes is not None:
        inter.outcomes = payload.outcomes
        text_changed = True
    if payload.follow_up_actions is not None:
        inter.follow_up_actions = payload.follow_up_actions

    if payload.materials_shared is not None:
        inter.materials = []
        for m_name in payload.materials_shared:
            mat = db.query(models.Material).filter(models.Material.name.ilike(f"%{m_name}%")).first()
            if not mat:
                mat = models.Material(name=m_name)
                db.add(mat)
                db.commit()
                db.refresh(mat)
            inter.materials.append(mat)

    if payload.samples_distributed is not None:
        db.query(models.InteractionSample).filter(models.InteractionSample.interaction_id == inter.id).delete()
        for s_dist in payload.samples_distributed:
            samp = db.query(models.Sample).filter(models.Sample.name.ilike(f"%{s_dist.name}%")).first()
            if not samp:
                samp = models.Sample(name=s_dist.name)
                db.add(samp)
                db.commit()
                db.refresh(samp)
            inter_samp = models.InteractionSample(
                interaction_id=inter.id,
                sample_id=samp.id,
                quantity=s_dist.quantity
            )
            db.add(inter_samp)

    if text_changed:
        comp_str = compliance_check.invoke({
            "topics_discussed": inter.topics_discussed or "",
            "outcomes": inter.outcomes or ""
        })
        comp_res = json.loads(comp_str)
        inter.compliance_status = comp_res.get("status", "Compliant")
        inter.compliance_flags = json.dumps(comp_res.get("flags", []))

    db.commit()
    db.refresh(inter)
    
    return map_db_interaction_to_schema(inter)


@router.get("/interactions/{id}", response_model=schemas.InteractionResponse)
def get_interaction(id: int, db: Session = Depends(get_db)):
    inter = db.query(models.Interaction).filter(models.Interaction.id == id).first()
    if not inter:
        raise HTTPException(status_code=404, detail="Interaction not found.")
    return map_db_interaction_to_schema(inter)


@router.get("/hcp/{id}/history", response_model=List[schemas.InteractionResponse])
def get_hcp_history(id: int, db: Session = Depends(get_db)):
    interactions = db.query(models.Interaction).filter(models.Interaction.hcp_id == id).order_by(models.Interaction.date.desc()).all()
    return [map_db_interaction_to_schema(inter) for inter in interactions]


@router.post("/agent/chat", response_model=schemas.AgentChatResponse)
def chat_with_agent(payload: schemas.AgentChatRequest):
    # 1. Format incoming history + new user message
    langchain_messages = []
    for msg in payload.history:
        if msg.role == "user":
            langchain_messages.append(HumanMessage(content=msg.content))
        else:
            langchain_messages.append(AIMessage(content=msg.content))
            
    langchain_messages.append(HumanMessage(content=payload.message))

    # 2. Invoke the LangGraph workflow
    inputs = {
        "messages": langchain_messages,
        "current_form": payload.current_form,
        "interaction_id": payload.interaction_id,
        "suggested_followups": [],
        "compliance_report": {"status": "Compliant", "flags": []}
    }
    
    try:
        final_state = graph.invoke(inputs)
        
        # 3. Read final agent message
        output_messages = final_state.get("messages", [])
        if not output_messages:
            raise HTTPException(status_code=500, detail="No agent response generated.")
            
        last_ai_msg = output_messages[-1]
        reply_text = last_ai_msg.content if last_ai_msg else ""
        
        # 4. Extract form sync data from message text
        form_updates = {}
        sync_match = re.search(r'<form_sync>(.*?)</form_sync>', reply_text, re.DOTALL)
        if sync_match:
            try:
                form_updates = json.loads(sync_match.group(1).strip())
                # Clean tag from text so user doesn't see XML
                reply_text = re.sub(r'<form_sync>.*?</form_sync>', '', reply_text, flags=re.DOTALL).strip()
            except Exception as e:
                # Fallback if parsing fails
                pass
                
        # Merge updates with what the agent node returned in current_form state
        extracted_form = final_state.get("current_form", {})
        # Keep keys that aren't empty in extracted form
        for k, v in extracted_form.items():
            if v is not None and v != "" and v != []:
                if k not in form_updates or form_updates[k] in ("", [], None):
                    form_updates[k] = v

        # Read other metadata fields
        interaction_id = final_state.get("interaction_id")
        suggested = final_state.get("suggested_followups", [])
        compliance = final_state.get("compliance_report", {"status": "Compliant", "flags": []})

        # Ensure active interaction_id is passed in form_updates
        if interaction_id:
            form_updates["id"] = interaction_id

        # If suggestion list is empty, invoke suggestion tool directly for fallback
        if not suggested and form_updates.get("topicsDiscussed"):
            try:
                sug_res = suggest_followups.invoke({
                    "topics_discussed": form_updates["topicsDiscussed"],
                    "outcomes": form_updates.get("outcomes", "")
                })
                suggested = json.loads(sug_res)
            except:
                pass

        # If compliance is Compliant but we have textual edits, double-check compliance status
        if compliance.get("status") == "Compliant" and form_updates.get("topicsDiscussed"):
            try:
                comp_res = json.loads(compliance_check.invoke({
                    "topics_discussed": form_updates["topicsDiscussed"],
                    "outcomes": form_updates.get("outcomes", "")
                }))
                compliance = comp_res
            except:
                pass

        return schemas.AgentChatResponse(
            reply=reply_text,
            form_updates=form_updates,
            suggested_followups=suggested,
            compliance_report=compliance,
            interaction_id=interaction_id
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Agent workflow runtime error: {str(e)}")

@router.get("/hcps", response_model=List[schemas.HCPResponse])
def get_all_hcps(db: Session = Depends(get_db)):
    return db.query(models.HCP).all()

@router.get("/materials", response_model=List[schemas.MaterialResponse])
def get_all_materials(db: Session = Depends(get_db)):
    return db.query(models.Material).all()

@router.get("/samples", response_model=List[schemas.SampleResponse])
def get_all_samples(db: Session = Depends(get_db)):
    return db.query(models.Sample).all()

@router.post("/agent/transcribe")
async def transcribe_audio(file: UploadFile = File(...)):
    client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    
    with tempfile.NamedTemporaryFile(delete=False, suffix=".webm") as temp_file:
        temp_file.write(await file.read())
        temp_file_path = temp_file.name

    try:
        with open(temp_file_path, "rb") as audio_file:
            transcription = client.audio.transcriptions.create(
                file=(file.filename, audio_file.read()),
                model="whisper-large-v3-turbo",
                response_format="json"
            )
        return {"transcript": transcription.text}
    finally:
        os.remove(temp_file_path)

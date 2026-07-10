from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

# HCP Schemas
class HCPBase(BaseModel):
    name: str
    specialty: Optional[str] = None
    email: Optional[str] = None

class HCPCreate(HCPBase):
    pass

class HCPResponse(HCPBase):
    id: int

    class Config:
        from_attributes = True


# Material Schemas
class MaterialBase(BaseModel):
    name: str
    description: Optional[str] = None

class MaterialResponse(MaterialBase):
    id: int

    class Config:
        from_attributes = True


# Sample Schemas
class SampleBase(BaseModel):
    name: str
    description: Optional[str] = None

class SampleResponse(SampleBase):
    id: int

    class Config:
        from_attributes = True


class SampleDistribution(BaseModel):
    name: str
    quantity: int = Field(gt=0)


# Follow Up Schemas
class FollowUpBase(BaseModel):
    description: str
    due_date: Optional[str] = None
    status: str = "Pending"

class FollowUpResponse(FollowUpBase):
    id: int
    interaction_id: int

    class Config:
        from_attributes = True


# Interaction Schemas
class InteractionBase(BaseModel):
    hcp_name: str # The frontend passes name directly, we resolve it to hcp_id in the DB
    interaction_type: str
    date: str
    time: Optional[str] = None
    attendees: List[str] = []
    topics_discussed: str
    sentiment: Optional[str] = None
    outcomes: Optional[str] = None
    follow_up_actions: Optional[str] = None
    materials_shared: List[str] = [] # list of material names
    samples_distributed: List[SampleDistribution] = []

class InteractionCreate(InteractionBase):
    pass

class InteractionUpdate(BaseModel):
    hcp_name: Optional[str] = None
    interaction_type: Optional[str] = None
    date: Optional[str] = None
    time: Optional[str] = None
    attendees: Optional[List[str]] = None
    topics_discussed: Optional[str] = None
    sentiment: Optional[str] = None
    outcomes: Optional[str] = None
    follow_up_actions: Optional[str] = None
    materials_shared: Optional[List[str]] = None
    samples_distributed: Optional[List[SampleDistribution]] = None

class InteractionResponse(BaseModel):
    id: int
    hcp_id: int
    hcp_name: str
    interaction_type: str
    date: str
    time: Optional[str] = None
    attendees: List[str] = []
    topics_discussed: Optional[str] = None
    sentiment: Optional[str] = None
    outcomes: Optional[str] = None
    follow_up_actions: Optional[str] = None
    compliance_status: str
    compliance_flags: List[str] = []
    summary: Optional[str] = None
    materials_shared: List[str] = []
    samples_distributed: List[SampleDistribution] = []
    follow_ups: List[FollowUpResponse] = []

    class Config:
        from_attributes = True


# Agent Chat Schemas
class MessageSchema(BaseModel):
    role: str # 'user' | 'assistant'
    content: str

class AgentChatRequest(BaseModel):
    message: str
    history: List[MessageSchema] = []
    current_form: Dict[str, Any] = {}
    interaction_id: Optional[int] = None

class AgentChatResponse(BaseModel):
    reply: str
    form_updates: Dict[str, Any] # Syncs fields to Redux
    suggested_followups: List[str] = []
    compliance_report: Dict[str, Any] = {"status": "Compliant", "flags": []}
    interaction_id: Optional[int] = None

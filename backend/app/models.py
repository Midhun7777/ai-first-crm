from sqlalchemy import Column, Integer, String, Text, Date, ForeignKey, Table
from sqlalchemy.orm import relationship
from .database import Base

# Association table for interactions and materials (many-to-many)
interaction_materials = Table(
    'interaction_materials',
    Base.metadata,
    Column('interaction_id', Integer, ForeignKey('interactions.id', ondelete='CASCADE'), primary_key=True),
    Column('material_id', Integer, ForeignKey('materials.id', ondelete='CASCADE'), primary_key=True)
)

class HCP(Base):
    __tablename__ = 'hcps'

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    specialty = Column(String(255), nullable=True)
    email = Column(String(255), nullable=True)

    interactions = relationship("Interaction", back_populates="hcp", cascade="all, delete-orphan")


class Interaction(Base):
    __tablename__ = 'interactions'

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    hcp_id = Column(Integer, ForeignKey('hcps.id', ondelete='CASCADE'), nullable=False)
    interaction_type = Column(String(100), nullable=False) # e.g. In-Person, Video Call, Phone Call, Email
    date = Column(String(50), nullable=False) # Store YYYY-MM-DD
    time = Column(String(50), nullable=True) # Store HH:MM
    attendees = Column(Text, nullable=True) # JSON serialized list of names
    topics_discussed = Column(Text, nullable=True)
    sentiment = Column(String(50), nullable=True) # Positive, Neutral, Negative
    outcomes = Column(Text, nullable=True)
    follow_up_actions = Column(Text, nullable=True)
    
    # Compliance checks & summary fields
    compliance_status = Column(String(100), default='Compliant') # Compliant, Flagged
    compliance_flags = Column(Text, nullable=True) # JSON serialized list of flag explanations
    summary = Column(Text, nullable=True) # Auto-generated summary of conversation

    # Relationships
    hcp = relationship("HCP", back_populates="interactions")
    materials = relationship("Material", secondary=interaction_materials, back_populates="interactions")
    samples = relationship("InteractionSample", back_populates="interaction", cascade="all, delete-orphan")
    follow_ups = relationship("FollowUp", back_populates="interaction", cascade="all, delete-orphan")


class Material(Base):
    __tablename__ = 'materials'

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(255), unique=True, nullable=False)
    description = Column(Text, nullable=True)

    interactions = relationship("Interaction", secondary=interaction_materials, back_populates="materials")


class Sample(Base):
    __tablename__ = 'samples'

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(255), unique=True, nullable=False)
    description = Column(Text, nullable=True)

    interaction_samples = relationship("InteractionSample", back_populates="sample", cascade="all, delete-orphan")


class InteractionSample(Base):
    __tablename__ = 'interaction_samples'

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    interaction_id = Column(Integer, ForeignKey('interactions.id', ondelete='CASCADE'), nullable=False)
    sample_id = Column(Integer, ForeignKey('samples.id', ondelete='CASCADE'), nullable=False)
    quantity = Column(Integer, default=1)

    interaction = relationship("Interaction", back_populates="samples")
    sample = relationship("Sample", back_populates="interaction_samples")


class FollowUp(Base):
    __tablename__ = 'follow_ups'

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    interaction_id = Column(Integer, ForeignKey('interactions.id', ondelete='CASCADE'), nullable=False)
    description = Column(Text, nullable=False)
    due_date = Column(String(50), nullable=True) # Store YYYY-MM-DD
    status = Column(String(50), default='Pending') # Pending, Completed

    interaction = relationship("Interaction", back_populates="follow_ups")

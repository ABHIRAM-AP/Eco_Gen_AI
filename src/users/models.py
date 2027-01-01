from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, func
from sqlalchemy.orm import relationship

from ..ingestion_layer.models.model import Base, InferenceEvent


class Company(Base):
    __tablename__ = "companies"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    users = relationship("User", back_populates="company")


class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True, nullable=False)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    email = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False)
    first_name = Column(String, nullable=True)
    last_name = Column(String, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    company = relationship("Company", back_populates="users")
    role = relationship("Role")

# Extend InferenceEvent with company/user relationships (avoids editing protected model.py)
InferenceEvent.company_id = Column(Integer, ForeignKey("companies.id"))
InferenceEvent.user_id = Column(Integer, ForeignKey("users.id"))
InferenceEvent.company = relationship("Company")
InferenceEvent.user = relationship("User")
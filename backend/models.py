
from sqlalchemy import Column, Integer, String
from backend.database import Base

class Registration(Base):
    __tablename__ = "registrations"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    phone = Column(String(20), nullable=False)
    userType = Column(String(50), nullable=False)
    building = Column(String(100), nullable=False)
    room = Column(String(50), nullable=False)
    stayStart = Column(String(20), nullable=False)
    stayEnd = Column(String(20), nullable=False)

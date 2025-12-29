from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Boolean, UniqueConstraint
from sqlalchemy.orm import declarative_base, relationship
from datetime import datetime

Base = declarative_base()

class RawMeasurement(Base):
    __tablename__ = 'raw_measurements'
    
    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=datetime.now, index=True)
    
    # Packet Fields
    air_gauge_id = Column(Integer, index=True)
    channel_no = Column(Integer)
    offset = Column(Integer)
    drawing_val = Column(Float)
    measured_val = Column(Float)
    status = Column(String(10)) 
    
    component_id_str = Column(String(20)) 
    operator_id_str = Column(String(10)) 
    machine_id_str = Column(String(10)) 
    
    raw_packet = Column(String(100))

    def __repr__(self):
        return f"<Meas {self.measured_val} ({self.status})>"

class Customer(Base):
    __tablename__ = 'customers'
    id = Column(Integer, primary_key=True)
    code = Column(String(50), unique=True)
    name = Column(String(100))
    email = Column(String(100))
    phone = Column(String(50))
    description = Column(String(200))

class Part(Base): # Item Master
    __tablename__ = 'parts'
    id = Column(Integer, primary_key=True)
    item_code = Column(String(50), unique=True, nullable=False)
    item_name = Column(String(100))
    drawing_no = Column(String(50))
    revision_no = Column(String(20))
    
    customer_id = Column(Integer, ForeignKey('customers.id'))
    customer = relationship("Customer")
    
    configs = relationship("PartConfig", back_populates="part")

    @property
    def full_name(self):
        return f"{self.item_code} - {self.item_name}"


class PartConfig(Base): # Component Setup
    __tablename__ = 'part_configs'
    
    id = Column(Integer, primary_key=True)
    air_gauge_id = Column(Integer, nullable=False) # Not FK to setup, just int. BUT we map it in UI.
    channel_no = Column(Integer, default=0)
    
    part_id = Column(Integer, ForeignKey('parts.id'))
    
    # Drawing Value & Tolerances
    drawing_ref_val = Column(Float, default=0.0) 
    ltl = Column(Float, default=0.0)
    utl = Column(Float, default=0.0)
    
    offset = Column(Float, default=0.0) 
    
    part = relationship("Part", back_populates="configs")

    __table_args__ = (
        UniqueConstraint('air_gauge_id', 'channel_no', name='unique_gauge_channel'),
    )

    @property
    def item_display(self):
        return self.part.full_name if self.part else str(self.part_id)

    @property
    def customer_display(self):
        return self.part.customer.name if (self.part and self.part.customer) else "-"

class Employee(Base):
    __tablename__ = 'employees'
    id = Column(Integer, primary_key=True)
    operator_id = Column(String(10), unique=True)
    name = Column(String(100))
    phone = Column(String(20))
    description = Column(String(200))
    role = Column(String(50), default="Operator")

class Machine(Base): # Machine Master (CNC ID 52-53)
    __tablename__ = 'machines'
    id = Column(Integer, primary_key=True)
    machine_code = Column(String(10), unique=True) 
    name = Column(String(100))
    description = Column(String(200))

class Process(Base): # Process Master
    __tablename__ = 'processes'
    id = Column(Integer, primary_key=True)
    code = Column(String(50), unique=True)
    name = Column(String(100))
    description = Column(String(200))

class MachineSetup(Base): # Map MAC -> Air Gauge
    __tablename__ = 'machine_setups'
    id = Column(Integer, primary_key=True)
    mac_address = Column(String(100), unique=True)
    air_gauge_id = Column(Integer)


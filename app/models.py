from datetime import datetime
from app import db
class Region(db.Model):
    __tablename__ = "regions"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(30), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    geojson = db.Column(db.JSON)
class Warehouse(db.Model):
    __tablename__ = "warehouses"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(40), unique=True, nullable=False)
    name = db.Column(db.String(150), nullable=False)
    region_code = db.Column(db.String(30), nullable=False, index=True)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    stock_ton = db.Column(db.Float, default=0, nullable=False)
class Kiosk(db.Model):
    __tablename__ = "kiosks"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(40), unique=True, nullable=False)
    name = db.Column(db.String(150), nullable=False)
    region_code = db.Column(db.String(30), nullable=False, index=True)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
class Distribution(db.Model):
    __tablename__ = "distributions"
    id = db.Column(db.Integer, primary_key=True)
    region_code = db.Column(db.String(30), nullable=False, index=True)
    period = db.Column(db.String(7), nullable=False, index=True)
    fertilizer_type = db.Column(db.String(80), nullable=False)
    allocation_ton = db.Column(db.Float, default=0, nullable=False)
    demand_ton = db.Column(db.Float, default=0, nullable=False)
    distributed_ton = db.Column(db.Float, default=0, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

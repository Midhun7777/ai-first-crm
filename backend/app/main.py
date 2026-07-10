from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .database import engine, Base, SessionLocal
from .routes import router
from . import models

app = FastAPI(title="AI-First CRM - HCP Module API")

# Setup CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In development, allow all origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount the router
app.include_router(router)

@app.on_event("startup")
def startup_event():
    # 1. Create database tables if they do not exist
    Base.metadata.create_all(bind=engine)
    
    # 2. Seed database with initial data if empty
    db = SessionLocal()
    try:
        # Check and seed HCPs
        if db.query(models.HCP).count() == 0:
            default_hcps = [
                models.HCP(name="Dr. Jane Smith", specialty="Cardiology", email="jane.smith@hospital.org"),
                models.HCP(name="Dr. Robert Chen", specialty="Pediatrics", email="robert.chen@clinic.com"),
                models.HCP(name="Dr. Emily Taylor", specialty="Oncology", email="emily.taylor@medicalcenter.net"),
                models.HCP(name="Dr. Alan Walker", specialty="General Practice", email="alan.walker@gp.org")
            ]
            db.add_all(default_hcps)
            db.commit()
            print("Seeded default HCPs.")

        # Check and seed Materials
        if db.query(models.Material).count() == 0:
            default_materials = [
                models.Material(name="Clinical Study Brochure", description="Cardiovascular clinical outcomes study details."),
                models.Material(name="Product Monograph", description="Prescribing guidelines and chemical details."),
                models.Material(name="Dosage Card", description="Quick reference dosing card for adult patients."),
                models.Material(name="Pediatric Safety Booklet", description="Safety guidelines for younger patients.")
            ]
            db.add_all(default_materials)
            db.commit()
            print("Seeded default Materials.")

        # Check and seed Samples
        if db.query(models.Sample).count() == 0:
            default_samples = [
                models.Sample(name="CardioMax Sample Pack", description="Sample pack for testing efficacy of CardioMax."),
                models.Sample(name="VaxDose Vials (0.5mL)", description="Sample vaccine vials for clinical trials."),
                models.Sample(name="RespiraRelief Inhalers", description="Beta inhaler samples for respiratory symptoms.")
            ]
            db.add_all(default_samples)
            db.commit()
            print("Seeded default Samples.")

    except Exception as e:
        print(f"Error seeding database: {str(e)}")
        db.rollback()
    finally:
        db.close()

@app.get("/")
def read_root():
    return {"message": "AI-First CRM - HCP Module API is running."}

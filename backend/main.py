from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
import shutil
import os
from datetime import datetime
from typing import Optional

from database import (
    init_db, create_patient, get_patient_by_uid, update_patient_age,
    save_analysis_result, get_patient_history,
    get_study_by_id, get_patient
)
from report import generate_pdf_report

app = FastAPI(title="Radiology AI Workstation", description="Local Lung CT Analysis System")

# CORS Setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure directories exist
os.makedirs("outputs", exist_ok=True)
os.makedirs("outputs/images", exist_ok=True)
os.makedirs("models", exist_ok=True)

# Serve static files
app.mount("/outputs", StaticFiles(directory="outputs"), name="outputs")

@app.on_event("startup")
def startup_event():
    init_db()

@app.get("/")
def read_root():
    return {"status": "Radiology AI System Online"}


# ────────────────────────────────────────────────────────────────
# Patient History — looked up by patient_uid (UUID string)
# ────────────────────────────────────────────────────────────────
@app.get("/history/{patient_uid}")
def history(patient_uid: str):
    return get_patient_history(patient_uid)


# ────────────────────────────────────────────────────────────────
# Main Analysis Endpoint
# ────────────────────────────────────────────────────────────────
@app.post("/analyze")
async def analyze_scan(
    name: str = Form(...),
    age: int = Form(...),
    file: UploadFile = File(...),
    patient_uid: Optional[str] = Form(None)   # Provided only for returning patients
):
    try:
        # 1. Save uploaded file temporarily
        file_location = f"outputs/images/temp_{file.filename}"
        with open(file_location, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # 2. Resolve Patient (returning vs new)
        if patient_uid:
            patient = get_patient_by_uid(patient_uid)
            if not patient:
                raise HTTPException(
                    status_code=404,
                    detail=f"No patient found with ID: {patient_uid}. "
                           "Leave the Patient ID blank to register as a new patient."
                )
            # Update age in case it changed
            update_patient_age(patient_uid, age)
            patient_id = patient["id"]
            is_new_patient = False
        else:
            # Create brand-new patient
            patient_data = create_patient(name, age)
            patient_id = patient_data["id"]
            patient_uid = patient_data["patient_uid"]
            is_new_patient = True

        # 3. Run ML Pipeline (no prior study needed)
        from pipeline import pipeline
        result, result_img, gradcam_img = pipeline.analyze(file_location)

        # 5. Save processed images
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        base_name = os.path.splitext(os.path.basename(file_location))[0]

        det_img_path = f"outputs/images/det_{timestamp}_{base_name}.png"
        grad_img_path = f"outputs/images/grad_{timestamp}_{base_name}.png"

        import cv2
        cv2.imwrite(det_img_path, result_img)
        cv2.imwrite(grad_img_path, gradcam_img)

        result['image_path'] = det_img_path
        result['gradcam_path'] = grad_img_path

        # 7. Save Result to DB
        study_id = save_analysis_result(patient_id, result)

        return {
            "status": "success",
            "patient_id": patient_id,
            "patient_uid": patient_uid,
            "is_new_patient": is_new_patient,
            "study_id": study_id,
            "analysis": result
        }

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


# ────────────────────────────────────────────────────────────────
# PDF Report Generation
# ────────────────────────────────────────────────────────────────
@app.get("/report/{study_id}")
async def get_report(study_id: int):
    try:
        study = get_study_by_id(study_id)
        if not study:
            raise HTTPException(status_code=404, detail="Study not found")

        patient = get_patient(study['patient_id'])
        if not patient:
            raise HTTPException(status_code=404, detail="Patient not found")

        os.makedirs("outputs/reports", exist_ok=True)
        report_path = f"outputs/reports/report_{study_id}.pdf"

        generate_pdf_report(
            patient['name'],
            patient['age'],
            study,
            report_path,
            patient_uid=patient.get('patient_uid')
        )

        safe_name = patient['name'].replace(' ', '_')
        return FileResponse(
            report_path,
            media_type='application/pdf',
            filename=f"Report_{patient['patient_uid']}_{study['study_date']}.pdf"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

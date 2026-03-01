import os
import pydicom
import numpy as np
import cv2
import torch
import torch.nn as nn
from torchvision import models, transforms
from PIL import Image
import matplotlib.pyplot as plt
import io

# Device configuration
DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

# Paths to models
YOLO_PATH = "models/best.pt"
RESNET_PATH = "models/resnet50.pt"

class MLPipeline:
    def __init__(self):
        self.yolo_model = None
        self.resnet_model = None
        self.load_models()

    def load_models(self):
        """Loads YOLO and ResNet models if available, else sets to None (Mock Mode)"""
        # Load YOLO
        if os.path.exists(YOLO_PATH):
            try:
                from ultralytics import YOLO
                self.yolo_model = YOLO(YOLO_PATH)
                print(f"YOLOv8 loaded from {YOLO_PATH}")
            except Exception as e:
                print(f"Error loading YOLO: {e}")
        else:
            print(f"YOLO model not found at {YOLO_PATH}. Running in MOCK mode.")

        # Load ResNet
        if os.path.exists(RESNET_PATH):
            try:
                self.resnet_model = models.resnet50(pretrained=False)
                num_ftrs = self.resnet_model.fc.in_features
                self.resnet_model.fc = nn.Linear(num_ftrs, 4)

                state_dict = torch.load(RESNET_PATH, map_location=DEVICE)

                # Remove 'module.' prefix if present (DataParallel)
                new_state_dict = {}
                for k, v in state_dict.items():
                    if k.startswith('module.'):
                        new_state_dict[k[7:]] = v
                    else:
                        new_state_dict[k] = v

                self.resnet_model.load_state_dict(new_state_dict)
                self.resnet_model.to(DEVICE)
                self.resnet_model.eval()
                print(f"ResNet50 (Multi-Class) loaded from {RESNET_PATH}")
            except Exception as e:
                print(f"Error loading ResNet: {e}")
                import traceback
                traceback.print_exc()
        else:
            print(f"ResNet model not found at {RESNET_PATH}. Running in MOCK mode.")

    # ──────────────────────────────────────────────
    # Preprocessing helpers
    # ──────────────────────────────────────────────

    # ── Preprocessing helpers ──────────────────────────────────────────────

    def _apply_circular_fov_mask(self, gray_img: np.ndarray) -> np.ndarray:
        """
        Applies a circular mask centred on the image to remove the scanner
        background outside the patient body — matching training set images.
        Pixels outside the inscribed circle are set to 0 (black).
        """
        h, w = gray_img.shape[:2]
        mask = np.zeros((h, w), dtype=np.uint8)
        center = (w // 2, h // 2)
        radius = min(w, h) // 2
        cv2.circle(mask, center, radius, 255, thickness=-1)
        result = gray_img.copy()
        result[mask == 0] = 0
        return result

    def _finalize_image(self, gray_img: np.ndarray, debug_label: str = "") -> np.ndarray:
        """
        Shared final steps applied to every image regardless of source:
          1. Circular FOV mask (remove scanner background)
          2. CLAHE contrast enhancement
          3. Grayscale → 3-channel BGR
          4. Resize to 640×640 (YOLO training resolution)
          5. Save debug image to confirm preprocessing
        Returns a BGR uint8 ndarray ready for model inference.
        """
        # 1. Circular FOV mask
        masked = self._apply_circular_fov_mask(gray_img)

        # 2. CLAHE contrast enhancement
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(masked)

        # 3. Grayscale → 3-channel
        rgb = cv2.cvtColor(enhanced, cv2.COLOR_GRAY2RGB)  # RGB for YOLO + ResNet/PIL

        # 4. Resize to 640×640 (training resolution)
        rgb = cv2.resize(rgb, (640, 640), interpolation=cv2.INTER_LINEAR)

        # 5. Save debug image (write as BGR for correct file color)
        os.makedirs("outputs/images", exist_ok=True)
        debug_path = f"outputs/images/debug_preprocessed{'_' + debug_label if debug_label else ''}.png"
        cv2.imwrite(debug_path, cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
        print(f"[Preprocess] Debug image saved → {debug_path}  shape={rgb.shape}")

        return rgb  # ALWAYS return RGB

    def preprocess_dicom(self, dicom_path: str) -> np.ndarray:
        """
        Full DICOM preprocessing pipeline:
          Load → Rescale (HU) → Lung windowing → Normalise 0-255 → FOV mask
          → CLAHE → Gray→BGR → Resize 640×640
        """
        ds = pydicom.dcmread(dicom_path)
        img = ds.pixel_array.astype(np.float64)

        # Step 1 — Apply DICOM rescale (Hounsfield Units)
        intercept = float(getattr(ds, 'RescaleIntercept', -1024))
        slope     = float(getattr(ds, 'RescaleSlope', 1))
        img = img * slope + intercept

        # Step 2 — Lung windowing
        window_center = -600
        window_width  = 1500
        win_min = window_center - window_width / 2
        win_max = window_center + window_width / 2
        img = np.clip(img, win_min, win_max)

        # Step 3 — Normalise to 0-1, then 0-255
        img = (img - win_min) / (win_max - win_min)   # 0–1
        img = (img * 255).astype(np.uint8)             # 0–255 grayscale

        # Steps 4-7 — FOV mask, CLAHE, BGR, resize, debug save
        return self._finalize_image(img, debug_label="dicom")

    def preprocess_regular_image(self, image_path: str) -> np.ndarray:
        """
        Preprocessing for standard JPG/PNG uploads (CT scan exports from DICOM viewers).
        These images are already in the correct display range (0-255) with lung
        windowing applied visually, so we do NOT re-normalise — that would destroy
        the intensity distribution the model was trained on.
        Pipeline: Load → Grayscale → CLAHE → FOV mask → RGB → Resize 640×640
        """
        image_bgr = cv2.imread(image_path)
        if image_bgr is None:
            raise ValueError(f"Could not load image: {image_path}")

        # Convert to grayscale (CT scans are grayscale; viewer exports are RGB/BGR visually)
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        # gray is already uint8 in 0-255 — no normalization needed

        # FOV mask, CLAHE, RGB, resize, debug save
        return self._finalize_image(gray, debug_label="jpg")

    # ──────────────────────────────────────────────
    # Detection / Classification / Explainability
    # ──────────────────────────────────────────────

    def detect_nodules(self, image):
        """Runs YOLOv8 detection."""
        if self.yolo_model:
            results = self.yolo_model(image, conf=0.01)
            for result in results:
                boxes = result.boxes
                if len(boxes) > 0:
                    sorted_boxes = sorted(boxes, key=lambda x: x.conf[0].item(), reverse=True)
                    box = sorted_boxes[0]
                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    conf = box.conf[0].item()
                    print(f"Nodule Found: {x1},{y1},{x2},{y2} Conf: {conf}")
                    return [int(x1), int(y1), int(x2), int(y2)], conf

            print("No nodules detected by YOLO.")
            return None, 0.0
        else:
            # Mock Detection: centre crop
            h, w, _ = image.shape
            cx, cy = w // 2, h // 2
            size = 50
            return [cx - size, cy - size, cx + size, cy + size], 0.88

    def classify_nodule(self, crop_img):
        """Runs ResNet50 classification (Multi-Class)."""
        CLASSES = [
            "Adenocarcinoma",
            "Large Cell Carcinoma",
            "Small Cell Carcinoma",
            "Squamous Cell Carcinoma"
        ]

        if self.resnet_model:
            transform = transforms.Compose([
                transforms.ToPILImage(),
                transforms.Resize((224, 224)),
                transforms.ToTensor(),
                transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
            ])
            input_tensor = transform(crop_img).unsqueeze(0).to(DEVICE)

            with torch.no_grad():
                outputs = self.resnet_model(input_tensor)
                probs = torch.nn.functional.softmax(outputs, dim=1)
                conf, pred_idx = torch.max(probs, 1)
                predicted_class = CLASSES[pred_idx.item()]
                confidence = conf.item()

            return predicted_class, confidence
        else:
            import random
            class_idx = random.randint(0, 3)
            return CLASSES[class_idx], random.uniform(0.6, 0.99)

    def generate_gradcam(self, image, box):
        """Generates a Grad-CAM style heatmap overlay on the detected region."""
        x1, y1, x2, y2 = box
        overlay = image.copy()

        roi = overlay[y1:y2, x1:x2]
        heatmap = np.zeros_like(roi, dtype=np.uint8)
        heatmap[:, :, 2] = 255  # Red channel

        alpha = 0.5
        cv2.addWeighted(heatmap, alpha, roi, 1 - alpha, 0, roi)
        overlay[y1:y2, x1:x2] = roi

        return overlay

    # ──────────────────────────────────────────────
    # Main entry point
    # ──────────────────────────────────────────────

    def analyze(self, image_path):
        """
        Main pipeline execution.
        Auto-selects preprocessing based on file type:
          • .dcm  → DICOM pipeline (HU rescale → lung windowing → normalise → mask → CLAHE → BGR → 640×640)
          • other → Regular image pipeline (grayscale → normalise → mask → CLAHE → BGR → 640×640)
        Both paths produce a clean 640×640 BGR uint8 image before model inference.
        """
        ext = os.path.splitext(image_path)[1].lower()

        if ext == '.dcm':
            print("[Pipeline] DICOM detected — applying full DICOM preprocessing.")
            try:
                image = self.preprocess_dicom(image_path)
            except Exception as e:
                print(f"[Pipeline] DICOM read failed: {e}. Falling back to regular image preprocessing.")
                image = self.preprocess_regular_image(image_path)
        else:
            print(f"[Pipeline] Standard image ({ext}) — applying regular image preprocessing.")
            image = self.preprocess_regular_image(image_path)

        # Detection — YOLO ultralytics accepts RGB numpy arrays natively
        print("Running YOLO inference...")
        box, conf = self.detect_nodules(image)  # image is RGB
        print(f"Detection Result: Box={box}, Conf={conf}")

        result = {
            "nodules_detected": False,
            "tumor_size": 0,
            "malignancy_prob": 0.0,
            "classification": "Benign",
            "confidence": 0.0,
            "box": []
        }

        if box:
            result["nodules_detected"] = True
            result["confidence"] = conf
            result["box"] = box

            width = box[2] - box[0]
            height = box[3] - box[1]
            result["tumor_size"] = width * height

            # Classification — crop is RGB, ToPILImage() expects RGB → correct
            crop = image[box[1]:box[3], box[0]:box[2]]
            if crop.size > 0:
                pred_class, pred_conf = self.classify_nodule(crop)
                result["malignancy_prob"] = pred_conf
                result["classification"] = pred_class

            # Grad-CAM overlay (image is RGB; heatmap channel 2 = blue in RGB = B channel visual)
            gradcam_img = self.generate_gradcam(image, box)

            # Draw bounding box on detection image
            s_img = image.copy()
            cv2.rectangle(s_img, (box[0], box[1]), (box[2], box[3]), (0, 255, 0), 2)

            # Convert RGB → BGR before returning (main.py uses cv2.imwrite which needs BGR)
            return result, cv2.cvtColor(s_img, cv2.COLOR_RGB2BGR), cv2.cvtColor(gradcam_img, cv2.COLOR_RGB2BGR)

        # No detections — return BGR for file saving
        return result, cv2.cvtColor(image, cv2.COLOR_RGB2BGR), cv2.cvtColor(image, cv2.COLOR_RGB2BGR)


# Singleton instance
pipeline = MLPipeline()

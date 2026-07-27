import os
import fitz
import cv2
import numpy as np
from PIL import Image
from app.pipeline.quality_check import check_quality


def measure_image(img):
    laplacian = cv2.Laplacian(img, cv2.CV_64F)
    blur_score = round(laplacian.var(), 2)
    contrast_score = round(float(np.std(img)), 2)
    return {"blur_score": blur_score, "contrast_score": contrast_score}


def preprocess(pdf_path, issues):
    doc = fitz.open(pdf_path)
    page = doc[0]

    zoom = 200 / 72
    mat = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    doc.close()

    if len(img.shape) == 3:
        gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    else:
        gray = img.copy()

    processed = gray.copy()

    before_quality = check_quality(pdf_path)
    

    if "blurry" in issues:
        scores_before = measure_image(processed)
        blurred = cv2.GaussianBlur(processed, (0, 0), 3)
        processed = cv2.addWeighted(processed, 1.5, blurred, -0.5, 0)
        scores_after = measure_image(processed)

    if "low_contrast" in issues:
        processed = np.uint8(processed)
        scores_before = measure_image(processed)
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
        processed = clahe.apply(processed)
        scores_clahe = measure_image(processed)
        processed = cv2.normalize(processed, None, alpha=0, beta=255, norm_type=cv2.NORM_MINMAX)
        scores_norm = measure_image(processed)
        gamma = 1.5
        inv_gamma = 1.0 / gamma
        table = np.array([((i / 255.0) ** inv_gamma) * 255 for i in range(256)]).astype("uint8")
        processed = cv2.LUT(processed, table)


    if "skewed" in issues:
        scores_before = measure_image(processed)
        edges = cv2.Canny(processed, 50, 150)
        lines = cv2.HoughLinesP(edges, 1, np.pi / 180, 100, minLineLength=100, maxLineGap=10)
        if lines is not None:
            angles = []
            for line in lines:
                coords = line.flatten()
                x1, y1, x2, y2 = coords[0], coords[1], coords[2], coords[3]
                angle = np.degrees(np.arctan2(y2 - y1, x2 - x1))
                angles.append(angle)
            median_angle = np.median(angles)
            if abs(median_angle) > 45:
                median_angle = 90 - abs(median_angle) if median_angle > 0 else -(90 - abs(median_angle))
            h, w = processed.shape[:2]
            center = (w // 2, h // 2)
            rotation_matrix = cv2.getRotationMatrix2D(center, median_angle, 1.0)
            processed = cv2.warpAffine(processed, rotation_matrix, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        scores_after = measure_image(processed)
        blurred_up = cv2.GaussianBlur(processed, (0, 0), 2)
        processed = cv2.addWeighted(processed, 1.3, blurred_up, -0.3, 0)


    if "low_dpi" in issues:
        scores_before = measure_image(processed)
        h, w = processed.shape[:2]
        processed = cv2.resize(processed, (w * 2, h * 2), interpolation=cv2.INTER_CUBIC)
        scores_after = measure_image(processed)

    base, ext = os.path.splitext(pdf_path)
    output_path = base + "_processed.pdf"

    pil_img = Image.fromarray(processed)
    pil_img.save(output_path, "PDF", resolution=200)

    after_quality = check_quality(output_path)

    return output_path, before_quality, after_quality
